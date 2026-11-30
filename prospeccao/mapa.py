"""Busca por localizacao: Perfil da Empresa no Google (o antigo Google Meu Negocio).

Usa a Places API (New) com a chave do Google do proprio usuario (opcional,
na tela Conexao). Cada busca devolve ate' 20 empresas com endereco, telefone,
site, nota, quantidade de avaliacoes, horario e se esta' funcionando. As
avaliacoes (textos) vem so' na ficha de cada empresa que entra no CRM.

Cota gratis do Google (por mes, por tipo de chamada): 1.000 buscas e 1.000
fichas com avaliacoes. Uma busca traz 20 empresas.

O centro da busca (cidade ou endereco de referencia) vem do OpenStreetMap
(Nominatim), gratis e sem chave.
"""

import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import receita

GOOGLE = "https://places.googleapis.com/v1"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
AGENTE = "odoo-prospeccao/1.0 (+https://github.com/gabrielgsbier/odoo-prospeccao)"
CAMPOS_BUSCA = ",".join("places." + c for c in (
    "id", "displayName", "formattedAddress", "addressComponents", "location", "nationalPhoneNumber",
    "websiteUri", "googleMapsUri", "rating", "userRatingCount", "businessStatus", "primaryTypeDisplayName",
    "regularOpeningHours.weekdayDescriptions")) + ",nextPageToken"
CAMPOS_FICHA = ",".join((
    "id", "displayName", "formattedAddress", "addressComponents", "location", "nationalPhoneNumber",
    "websiteUri", "googleMapsUri", "rating", "userRatingCount", "businessStatus", "primaryTypeDisplayName",
    "regularOpeningHours.weekdayDescriptions", "reviews", "editorialSummary"))
STATUS = {"OPERATIONAL": "Funcionando", "CLOSED_TEMPORARILY": "Fechada temporariamente",
          "CLOSED_PERMANENTLY": "Fechada de vez"}


class ErroMapa(Exception):
    pass


def _pedir(url, corpo=None, cabecalhos=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(url, data=dados, method="POST" if dados else "GET",
                                    headers={"User-Agent": AGENTE, "Content-Type": "application/json", **(cabecalhos or {})})
    try:
        with urllib.request.urlopen(pedido, timeout=25) as resposta:
            return json.loads(resposta.read().decode())
    except urllib.error.HTTPError as erro:
        texto = erro.read().decode(errors="replace")
        try:
            mensagem = json.loads(texto)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            mensagem = texto[:200]
        if erro.code in (400, 403) and "API key" in mensagem:
            raise ErroMapa("Chave do Google recusada: confira a chave e se a Places API (New) está ativada.") from erro
        raise ErroMapa(f"Google respondeu {erro.code}: {mensagem}") from erro
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise ErroMapa(f"Sem resposta do Google: {erro}") from erro


def centro(lugar):
    """(latitude, longitude) de uma cidade ou endereco, pelo OpenStreetMap."""
    consulta = urllib.parse.urlencode({"q": f"{lugar}, Brasil", "format": "json", "limit": 1, "countrycodes": "br"})
    pedido = urllib.request.Request(f"{NOMINATIM}?{consulta}", headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            achados = json.loads(resposta.read().decode())
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as erro:
        raise ErroMapa(f"Não achei o lugar '{lugar}' no mapa agora: {erro}") from erro
    if not achados:
        raise ErroMapa(f"Não achei o lugar '{lugar}' no mapa.")
    return float(achados[0]["lat"]), float(achados[0]["lon"])


def distancia_km(a, b):
    (lat1, lon1), (lat2, lon2) = a, b
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    dp = p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(6371 * 2 * math.asin(math.sqrt(h)), 1)


def _componente(lugar, tipo, curto=False):
    for parte in lugar.get("addressComponents") or []:
        if tipo in parte.get("types", []):
            return parte.get("shortText" if curto else "longText") or ""
    return ""


def _normalizar(lugar, ponto=None):
    local = lugar.get("location") or {}
    coordenada = (local.get("latitude"), local.get("longitude")) if local else None
    empresa = {
        "place_id": lugar.get("id", ""),
        "nome": (lugar.get("displayName") or {}).get("text", ""),
        "endereco": lugar.get("formattedAddress", ""),
        "rua": _componente(lugar, "route"), "numero": _componente(lugar, "street_number"),
        "bairro": _componente(lugar, "sublocality_level_1") or _componente(lugar, "sublocality"),
        "cidade": _componente(lugar, "administrative_area_level_2"),
        "uf": _componente(lugar, "administrative_area_level_1", curto=True),
        "cep": re.sub(r"\D", "", _componente(lugar, "postal_code")),
        "telefone": receita.telefone_formatado(lugar.get("nationalPhoneNumber", "")),
        "site": lugar.get("websiteUri", ""),
        "maps": lugar.get("googleMapsUri", ""),
        "nota": lugar.get("rating"),
        "avaliacoes": lugar.get("userRatingCount") or 0,
        "status": STATUS.get(lugar.get("businessStatus"), lugar.get("businessStatus") or ""),
        "funcionando": lugar.get("businessStatus") == "OPERATIONAL",
        "categoria": (lugar.get("primaryTypeDisplayName") or {}).get("text", ""),
        "horario": (lugar.get("regularOpeningHours") or {}).get("weekdayDescriptions") or [],
        "resumo": (lugar.get("editorialSummary") or {}).get("text", ""),
    }
    if ponto and all(coordenada or ()):
        empresa["distancia_km"] = distancia_km(ponto, coordenada)
    if lugar.get("reviews"):
        # So' nota, quando e um trecho do texto: sem nome de quem avaliou.
        todos = [{
            "nota": r.get("rating"), "quando": r.get("relativePublishTimeDescription", ""),
            "texto": re.sub(r"\s+", " ", ((r.get("text") or r.get("originalText") or {}).get("text") or ""))[:280],
        } for r in lugar["reviews"]]
        empresa["melhores"] = [c for c in todos if (c["nota"] or 0) >= 4][:5]
        empresa["piores"] = [c for c in todos if c["nota"] and c["nota"] <= 3][:5]
    return empresa


def buscar(chave, termo, lugar, raio_km=15, maximo=60):
    """Empresas do Google por `termo` perto de `lugar` (ate' 60, em paginas de 20)."""
    if not chave:
        raise ErroMapa("Sem chave do Google: preencha na tela Conexão.")
    ponto = centro(lugar)
    corpo = {"textQuery": f"{termo} em {lugar}", "languageCode": "pt-BR", "regionCode": "BR", "pageSize": 20,
             "locationBias": {"circle": {"center": {"latitude": ponto[0], "longitude": ponto[1]},
                                         "radius": float(min(max(raio_km, 1), 50) * 1000)}}}
    cabecalhos = {"X-Goog-Api-Key": chave, "X-Goog-FieldMask": CAMPOS_BUSCA}
    achados = []
    while len(achados) < maximo:
        resposta = _pedir(f"{GOOGLE}/places:searchText", corpo, cabecalhos)
        achados += [_normalizar(l, ponto) for l in resposta.get("places") or []]
        if not resposta.get("nextPageToken"):
            break
        corpo["pageToken"] = resposta["nextPageToken"]
        time.sleep(1.5)  # o Google pede um intervalo antes da proxima pagina
    return [a for a in achados if a.get("distancia_km") is None or a["distancia_km"] <= raio_km * 1.3][:maximo]


def ficha(chave, place_id, ponto=None):
    """Perfil completo de uma empresa, com as avaliacoes mais relevantes."""
    resposta = _pedir(f"{GOOGLE}/places/{urllib.parse.quote(place_id)}?languageCode=pt-BR&regionCode=BR",
                      cabecalhos={"X-Goog-Api-Key": chave, "X-Goog-FieldMask": CAMPOS_FICHA})
    return _normalizar(resposta, ponto)
