"""Cadastro oficial do CNPJ (Receita Federal) por APIs abertas e gratuitas.

Quem consulta e' este codigo, nunca a IA: a IA so' diz qual CNPJ achou e
onde viu. Ordem das fontes: BrasilAPI, Minha Receita (mesmo formato) e CNPJa
aberto. Cada consulta tem tres resultados possiveis, e eles nao se misturam:

- achou: devolve o cadastro;
- a Receita nao tem esse CNPJ: devolve None;
- nenhuma fonte respondeu: levanta `SemResposta` (tente de novo depois).

O que vem da Receita guarda so' o que e' publico e util para vender: nome,
qualificacao e data de entrada dos socios. CPF mascarado e faixa etaria
nao entram.
"""

import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime

from . import dados

AGENTE = "odoo-prospeccao (+https://github.com/gabrielgsbier/odoo-prospeccao)"
CACHE_DIAS = 7
_ultima_consulta = [0.0]

DDDS = {11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 24, 27, 28, 31, 32, 33, 34, 35, 37, 38,
        41, 42, 43, 44, 45, 46, 47, 48, 49, 51, 53, 54, 55, 61, 62, 63, 64, 65, 66, 67, 68, 69,
        71, 73, 74, 75, 77, 79, 81, 82, 83, 84, 85, 86, 87, 88, 89, 91, 92, 93, 94, 95, 96, 97, 98, 99}
PORTE_RECEITA = {1: "ME", 3: "EPP", 5: "DEMAIS"}
# Porte escolhido no perfil -> porte no cadastro da Receita.
PORTE_DO_PERFIL = {"mei": "MEI", "micro": "ME", "pequena": "EPP", "media": "DEMAIS", "grande": "DEMAIS"}
SUFIXOS = {"ltda", "me", "epp", "eireli", "sa", "s", "a", "slu", "ss", "de", "da", "do", "das", "dos",
           "e", "em", "the", "cia", "companhia", "comercio", "comercial", "servicos", "industria"}


class SemResposta(Exception):
    """Nenhuma fonte do CNPJ respondeu agora. Nao quer dizer que o CNPJ nao existe."""


# ------------------------------------------------------------------ CNPJ

def limpo(cnpj):
    """So' letras e numeros, em maiusculas (o CNPJ alfanumerico vale desde 2026)."""
    return re.sub(r"[^0-9A-Za-z]", "", str(cnpj or "")).upper()


def valido(cnpj):
    """Confere os digitos verificadores. Pega CNPJ digitado errado ou inventado."""
    n = limpo(cnpj)
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", n) or len(set(n)) == 1:
        return False

    def digito(base):
        pesos = list(range(len(base) - 7, 1, -1)) + list(range(9, 1, -1))
        soma = sum((ord(c) - 48) * p for c, p in zip(base, pesos))
        resto = soma % 11
        return "0" if resto < 2 else str(11 - resto)

    return n[12] == digito(n[:12]) and n[13] == digito(n[:13])


def formatado(cnpj):
    n = limpo(cnpj)
    return f"{n[:2]}.{n[2:5]}.{n[5:8]}/{n[8:12]}-{n[12:]}" if len(n) == 14 else n


def raiz(cnpj):
    """Os 8 primeiros: a mesma empresa em todas as filiais."""
    return formatado(cnpj)[:10]


# ------------------------------------------------------------------ textos

def sem_acento(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in texto if not unicodedata.combining(c)).lower().strip()


def nome_proprio(texto):
    """MARIA DA SILVA -> Maria da Silva."""
    miudas = {"da", "de", "do", "das", "dos", "e"}
    palavras = str(texto or "").lower().split()
    return " ".join(p if p in miudas and i else p.capitalize() for i, p in enumerate(palavras))


def endereco_legivel(texto):
    """RUA DAS FLORES, SN, SALA 4 -> Rua das Flores, s/n, Sala 4 (siglas e numeros intactos)."""
    miudas = {"da", "de", "do", "das", "dos", "e", "a", "o"}
    saida = []
    for i, palavra in enumerate(re.split(r"(\s+|,)", str(texto or ""))):
        baixa = palavra.lower()
        if not palavra.strip() or palavra == ",":
            saida.append(palavra)
        elif baixa == "sn":
            saida.append("s/n")
        elif re.fullmatch(r"[IVXLC]+|\S*\d\S*|[A-Z]{1,2}", palavra) and baixa not in miudas:
            saida.append(palavra)
        elif baixa in miudas and i:
            saida.append(baixa)
        else:
            saida.append(palavra.capitalize())
    return "".join(saida)


def palavras(nome):
    return {p for p in re.split(r"[^a-z0-9]+", sem_acento(nome)) if len(p) > 1 and p not in SUFIXOS}


def nome_confere(nome, cadastro):
    """O nome que a IA achou bate com a razao social ou o nome fantasia?"""
    achado = palavras(nome)
    oficial = palavras(cadastro.get("razao_social")) | palavras(cadastro.get("nome_fantasia"))
    return bool(achado and oficial and achado & oficial)


def _nacional(n):
    """0800/0300 e 4004/3003: numeros de empresa sem DDD."""
    return bool(re.fullmatch(r"0[358]00\d{6,7}|[34]00[0-9]\d{4}", n))


def telefone_formatado(numero):
    n = re.sub(r"\D", "", str(numero or ""))
    if _nacional(n):
        return f"{n[:4]} {n[4:7]} {n[7:]}" if n.startswith("0") else f"{n[:4]}-{n[4:]}"
    if n.startswith("55") and len(n) in (12, 13):
        n = n[2:]
    if len(n) == 11:
        return f"({n[:2]}) {n[2:7]}-{n[7:]}"
    if len(n) == 10:
        return f"({n[:2]}) {n[2:6]}-{n[6:]}"
    return str(numero or "").strip()


def telefone_valido(numero):
    n = re.sub(r"\D", "", str(numero or ""))
    if _nacional(n):
        return True
    if n.startswith("55") and len(n) in (12, 13):
        n = n[2:]
    if len(n) not in (10, 11) or int(n[:2]) not in DDDS:
        return False
    return n[2] == "9" if len(n) == 11 else n[2] in "2345"


def celular(numero):
    n = re.sub(r"\D", "", str(numero or ""))
    n = n[2:] if n.startswith("55") and len(n) == 13 else n
    return len(n) == 11 and n[2] == "9"


def cnae_formatado(codigo):
    n = re.sub(r"\D", "", str(codigo or "")).zfill(7)
    return f"{n[:4]}-{n[4]}/{n[5:]}" if len(n) == 7 else str(codigo or "")


def anos_desde(dia):
    try:
        inicio = date.fromisoformat(str(dia)[:10])
    except ValueError:
        return None
    hoje = date.today()
    return hoje.year - inicio.year - ((hoje.month, hoje.day) < (inicio.month, inicio.day))


# ------------------------------------------------------------------ fontes

def _baixar(url):
    """JSON da fonte. 404 = nao existe (None). Falha de rede/limite = SemResposta."""
    espera = 0.4 - (time.monotonic() - _ultima_consulta[0])
    if espera > 0:
        time.sleep(espera)  # gentil com as APIs gratuitas
    for tentativa in range(2):
        _ultima_consulta[0] = time.monotonic()
        pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(pedido, timeout=20) as resposta:
                return json.loads(resposta.read().decode())
        except urllib.error.HTTPError as erro:
            if erro.code in (400, 404):
                return None
            if erro.code == 429 or erro.code >= 500:
                time.sleep(2 + 3 * tentativa)
                continue
            raise SemResposta(f"{url}: HTTP {erro.code}") from erro
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as erro:
            if tentativa:
                raise SemResposta(f"{url}: {erro}") from erro
            time.sleep(2)
    raise SemResposta(f"{url}: sem resposta")


def _de_brasilapi(d, fonte):
    endereco = d.get("logradouro") or ""
    tipo = d.get("descricao_tipo_de_logradouro") or ""
    if tipo and not sem_acento(endereco).startswith(sem_acento(tipo)):
        endereco = f"{tipo} {endereco}"
    telefones = [telefone_formatado(d.get(c)) for c in ("ddd_telefone_1", "ddd_telefone_2") if d.get(c)]
    return {
        "razao_social": d.get("razao_social") or "",
        "nome_fantasia": d.get("nome_fantasia") or "",
        "situacao": (d.get("descricao_situacao_cadastral") or "").upper(),
        "situacao_desde": d.get("data_situacao_cadastral") or "",
        "motivo_situacao": d.get("descricao_motivo_situacao_cadastral") or "",
        "abertura": d.get("data_inicio_atividade") or "",
        "matriz": d.get("identificador_matriz_filial") == 1,
        "natureza": d.get("natureza_juridica") or "",
        "porte": "MEI" if d.get("opcao_pelo_mei") else PORTE_RECEITA.get(d.get("codigo_porte"), ""),
        "simples": bool(d.get("opcao_pelo_simples")),
        "mei": bool(d.get("opcao_pelo_mei")),
        "capital_social": float(d.get("capital_social") or 0),
        "cnae": {"codigo": cnae_formatado(d.get("cnae_fiscal")), "descricao": d.get("cnae_fiscal_descricao") or ""},
        "cnaes_secundarios": [{"codigo": cnae_formatado(c.get("codigo")), "descricao": c.get("descricao") or ""}
                              for c in d.get("cnaes_secundarios") or [] if c.get("codigo")],
        "endereco": {"logradouro": endereco_legivel(endereco.strip()), "numero": endereco_legivel(d.get("numero")),
                     "complemento": endereco_legivel(d.get("complemento")), "bairro": endereco_legivel(d.get("bairro")),
                     "cep": d.get("cep") or "", "municipio": d.get("municipio") or "", "uf": d.get("uf") or ""},
        "telefones": telefones,
        "email": (d.get("email") or "").lower(),
        "socios": [{"nome": nome_proprio(s.get("nome_socio")), "qualificacao": s.get("qualificacao_socio") or "",
                    "desde": s.get("data_entrada_sociedade") or ""} for s in d.get("qsa") or [] if s.get("nome_socio")],
        "fonte": fonte,
    }


def _de_cnpja(d):
    empresa = d.get("company") or {}
    endereco = d.get("address") or {}
    return {
        "razao_social": empresa.get("name") or "",
        "nome_fantasia": d.get("alias") or "",
        "situacao": ((d.get("status") or {}).get("text") or "").upper(),
        "situacao_desde": d.get("statusDate") or "",
        "motivo_situacao": "",
        "abertura": d.get("founded") or "",
        "matriz": bool(d.get("head")),
        "natureza": (empresa.get("nature") or {}).get("text") or "",
        "porte": "MEI" if (empresa.get("simei") or {}).get("optant") else (empresa.get("size") or {}).get("acronym") or "",
        "simples": bool((empresa.get("simples") or {}).get("optant")),
        "mei": bool((empresa.get("simei") or {}).get("optant")),
        "capital_social": float(empresa.get("equity") or 0),
        "cnae": {"codigo": cnae_formatado((d.get("mainActivity") or {}).get("id")),
                 "descricao": (d.get("mainActivity") or {}).get("text") or ""},
        "cnaes_secundarios": [{"codigo": cnae_formatado(a.get("id")), "descricao": a.get("text") or ""}
                              for a in d.get("sideActivities") or []],
        "endereco": {"logradouro": endereco.get("street") or "", "numero": endereco.get("number") or "",
                     "complemento": endereco.get("details") or "", "bairro": endereco.get("district") or "",
                     "cep": endereco.get("zip") or "", "municipio": endereco.get("city") or "",
                     "uf": endereco.get("state") or ""},
        "telefones": [telefone_formatado(f"{t.get('area', '')}{t.get('number', '')}") for t in d.get("phones") or []],
        "email": next((e.get("address", "").lower() for e in d.get("emails") or [] if e.get("address")), ""),
        "socios": [{"nome": (m.get("person") or {}).get("name") or "", "qualificacao": (m.get("role") or {}).get("text") or "",
                    "desde": m.get("since") or ""} for m in empresa.get("members") or [] if (m.get("person") or {}).get("name")],
        "fonte": "CNPJá",
    }


FONTES = (
    ("https://brasilapi.com.br/api/cnpj/v1/{cnpj}", lambda d: _de_brasilapi(d, "BrasilAPI")),
    ("https://minhareceita.org/{cnpj}", lambda d: _de_brasilapi(d, "Minha Receita")),
    ("https://open.cnpja.com/office/{cnpj}", _de_cnpja),
)


def _cache():
    caminho = os.path.join(dados.PASTA, "cache_cnpj.json")
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            return caminho, json.load(arquivo)
    except (OSError, ValueError):
        return caminho, {}


def consultar(cnpj):
    """Cadastro do CNPJ, None se a Receita nao tem, SemResposta se ninguem respondeu."""
    numero = limpo(cnpj)
    caminho, cache = _cache()
    guardado = cache.get(numero)
    if guardado:
        idade = (datetime.now() - datetime.fromisoformat(guardado["consultado_em"])).days
        if idade < CACHE_DIAS:
            return guardado["cadastro"]
    falhas = []
    nao_achou = 0
    for modelo, traduzir in FONTES:
        try:
            bruto = _baixar(modelo.format(cnpj=numero))
        except SemResposta as erro:
            falhas.append(str(erro))
            continue
        if bruto is None:
            nao_achou += 1
            if nao_achou >= 2:  # duas fontes dizendo que nao existe: nao existe
                return None
            continue
        cadastro = traduzir(bruto) | {"cnpj": formatado(numero), "consultado_em": date.today().isoformat()}
        cache[numero] = {"consultado_em": datetime.now().isoformat(timespec="seconds"), "cadastro": cadastro}
        os.makedirs(dados.PASTA, exist_ok=True)
        with open(caminho + ".tmp", "w", encoding="utf-8") as arquivo:
            json.dump(cache, arquivo, ensure_ascii=False)
        os.replace(caminho + ".tmp", caminho)
        return cadastro
    if nao_achou and not falhas:
        return None
    raise SemResposta("; ".join(falhas) or "nenhuma fonte respondeu")


# ------------------------------------------------------------------ regras do perfil

def cidades_do_perfil(perfil):
    """'Campinas - SP, Valinhos' -> {'campinas', 'valinhos'}. Vazio = qualquer cidade."""
    texto = perfil.get("cidade") or ""
    return {sem_acento(parte.split(" - ")[0].split("/")[0]) for parte in re.split(r"[,;]", texto) if parte.strip()}


def cnaes_do_perfil(perfil):
    return [re.sub(r"\D", "", c) for c in re.split(r"[,;\s]+", perfil.get("cnaes") or "") if re.sub(r"\D", "", c)]


def reprovacoes(cadastro, perfil):
    """Motivos (texto) para a empresa NAO entrar. Lista vazia = aprovada."""
    motivos = []
    if cadastro.get("situacao") != "ATIVA":
        motivos.append(f"situação na Receita: {cadastro.get('situacao') or 'desconhecida'}")
    cidades = cidades_do_perfil(perfil)
    municipio = sem_acento((cadastro.get("endereco") or {}).get("municipio"))
    if cidades and municipio not in cidades:
        motivos.append(f"fica em {nome_proprio(municipio)}, fora das cidades do perfil")
    portes = {PORTE_DO_PERFIL[p] for p in perfil.get("portes") or [] if p in PORTE_DO_PERFIL}
    if portes and cadastro.get("porte") and cadastro["porte"] not in portes:
        motivos.append(f"porte na Receita: {cadastro['porte']}")
    cnaes = cnaes_do_perfil(perfil)
    if cnaes:
        da_empresa = [re.sub(r"\D", "", c["codigo"]) for c in [cadastro.get("cnae") or {}] + cadastro.get("cnaes_secundarios", [])
                      if c.get("codigo")]
        if not any(c.startswith(p) for c in da_empresa for p in cnaes):
            motivos.append(f"atividade (CNAE {cadastro.get('cnae', {}).get('codigo')}) fora das escolhidas")
    return motivos


def resumo(cadastro, perfil=None):
    """O que a rotina precisa para decidir rapido se vale pesquisar a empresa."""
    endereco = cadastro.get("endereco") or {}
    saida = {
        "cnpj": cadastro.get("cnpj"), "razao_social": cadastro.get("razao_social"),
        "nome_fantasia": cadastro.get("nome_fantasia"), "situacao": cadastro.get("situacao"),
        "abertura": cadastro.get("abertura"), "anos": anos_desde(cadastro.get("abertura")),
        "porte": cadastro.get("porte"), "cnae": cadastro.get("cnae"),
        "cidade": f"{nome_proprio(endereco.get('municipio'))} - {endereco.get('uf')}",
        "socios": cadastro.get("socios", [])[:5], "matriz": cadastro.get("matriz"), "fonte": cadastro.get("fonte"),
    }
    if perfil is not None:
        motivos = reprovacoes(cadastro, perfil)
        saida["aprovada"] = not motivos
        saida["motivos"] = motivos
    return saida
