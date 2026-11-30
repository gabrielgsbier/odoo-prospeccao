"""Funil por localizacao, todo em codigo: Google -> site -> CNPJ -> Receita.

Devolve as candidatas ja' conferidas para a rotina so' qualificar e escrever
as mensagens. Nada aqui usa IA nem cria nada no Odoo.
"""

import re
from datetime import date

from . import dados, leads, mapa, receita
from . import site as leitor_site


def _cnpj_da_empresa(nome, lido):
    """O CNPJ do site que e' desta empresa (o site pode ter o de filiais ou de quem fez o site)."""
    primeiro = None
    for achado in lido.get("cnpjs") or []:
        try:
            cadastro = receita.consultar(achado["valor"])
        except receita.SemResposta:
            continue
        if not cadastro:
            continue
        primeiro = primeiro or (achado, cadastro)
        if receita.nome_confere(nome, cadastro):
            return achado, cadastro
    return primeiro or (None, None)


def candidatas(odoo, perfil, maximo=None):
    chave = dados.config().get("google_chave")
    if not chave:
        raise mapa.ErroMapa("Sem chave do Google: a busca por localização precisa dela (tela Conexão).")
    lugar = perfil.get("local") or perfil.get("cidade") or ""
    lugar = lugar.split(",")[0].strip() if not perfil.get("local") else lugar
    termos = [t.strip() for t in re.split(r"[,;]", perfil.get("termos") or "") if t.strip()] or [perfil.get("segmento")]
    maximo = maximo or int(perfil.get("quantidade") or 5) * 3
    conhecido = leads.conhecidas(odoo)
    vistos, saida, descartes = set(), [], []
    for termo in termos:
        for g in mapa.buscar(chave, termo, lugar, int(perfil.get("raio_km") or 15)):
            if g["place_id"] in vistos:
                continue
            vistos.add(g["place_id"])
            motivo = ("não está funcionando no Google" if not g["funcionando"] else
                      "já está no Odoo (nome)" if leads.chave_nome(g["nome"], g["cidade"]) in conhecido["nomes"] else
                      "já está no Odoo (site)" if leads.chave_site(g["site"]) in conhecido["sites"] - {""} else
                      "já está no Odoo (telefone)" if g["telefone"] and leads.digitos(g["telefone"])[-8:] in conhecido["telefones"] else "")
            if motivo:
                descartes.append({"empresa": g["nome"], "motivo": motivo})
                continue
            item = {"company": g["nome"], "place_id": g["place_id"], "city": g["cidade"], "state": g["uf"],
                    "phone": g["telefone"], "website": g["site"], "google_maps": g["maps"],
                    "rating": g["nota"], "reviews": g["avaliacoes"], "categoria": g["categoria"],
                    "distancia_km": g.get("distancia_km"), "cnpj": "", "cnpj_source": "", "receita": None,
                    "sinais_do_site": [], "contatos_do_site": {}}
            if g["site"]:
                lido = leitor_site.ler(g["site"])
                item["site_abriu"] = lido["abriu"]
                item["sinais_do_site"] = lido["sinais"]
                item["contatos_do_site"] = {"telefones": [t["valor"] for t in lido["telefones"][:3]],
                                            "whatsapp": [t["valor"] for t in lido["whatsapp"][:2]],
                                            "emails": [t["valor"] for t in lido["emails"][:3]], "redes": lido["redes"]}
                achado, cadastro = _cnpj_da_empresa(g["nome"], lido)
                if achado:
                    item["cnpj"], item["cnpj_source"] = achado["valor"], achado["pagina"]
                    item["receita"] = receita.resumo(cadastro, perfil)
            item["pronta"] = bool(item["receita"] and item["receita"]["aprovada"])
            if item["receita"] and not item["receita"]["aprovada"]:
                descartes.append({"empresa": g["nome"], "motivo": "; ".join(item["receita"]["motivos"])})
                continue
            saida.append(item)
            if sum(1 for i in saida if i["pronta"]) >= maximo:
                break
    saida.sort(key=lambda i: (not i["pronta"], -(i["reviews"] or 0)))
    return {"data": date.today().isoformat(), "lugar": lugar, "termos": termos,
            "candidatas": saida, "descartadas": descartes}
