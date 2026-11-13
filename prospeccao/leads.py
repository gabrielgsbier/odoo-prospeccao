"""Conferir duplicados e criar as oportunidades no Odoo, so' com o que o CRM ja' tem.

Quem decide se uma empresa e' repetida e' este codigo (mesmo site, telefone
ou nome na mesma cidade), nunca a IA. O que nao tem campo proprio no CRM
(por que combina, dor, mensagens, fontes) vai na descricao da oportunidade.
"""

import html
import re
from datetime import date
from urllib.parse import quote, urlparse

SINAIS = {
    "whatsapp": "Recebe pedido ou atendimento pelo WhatsApp",
    "sem_site": "Sem site ou sem loja online",
    "canais": "Vende por vários canais ao mesmo tempo",
    "avaliacoes": "Avaliações reclamam de atraso ou atendimento",
    "nova": "Empresa aberta há pouco tempo",
    "vagas": "Contratando na área comercial ou administrativa",
    "representantes": "Vende por representantes ou vendedores externos",
}
TRAZER = {
    "telefone": "Telefone", "whatsapp": "WhatsApp", "email": "E-mail", "site": "Site",
    "instagram": "Instagram", "responsavel": "Nome do responsável", "endereco": "Endereço",
}
PORTES = {"micro": "Micro (até 9 pessoas)", "pequena": "Pequena (10 a 49)", "media": "Média (50 a 99)",
          "grande": "Grande (100 ou mais)"}


def digitos(telefone):
    numero = re.sub(r"\D", "", telefone or "")
    return "55" + numero if len(numero) in (10, 11) else numero


def chave_site(url):
    if not url:
        return ""
    host = urlparse(url if "//" in url else "//" + url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def chave_nome(nome, cidade):
    texto = re.sub(r"[^a-z0-9]+", " ", (nome or "").lower()).strip()
    return f"{texto}|{(cidade or '').split('-')[0].strip().lower()}"


def conhecidas(odoo):
    """Empresas que ja' estao no Odoo (oportunidades, inclusive arquivadas, e contatos)."""
    nomes, sites, telefones = set(), set(), set()
    oportunidades = odoo.chamar(
        "crm.lead", "search_read", domain=[], fields=["partner_name", "name", "city", "website", "phone"],
        context={"active_test": False, "lang": "pt_BR"})
    contatos = odoo.chamar(
        "res.partner", "search_read", domain=[["is_company", "=", True]],
        fields=["name", "city", "website", "phone"], context={"active_test": False, "lang": "pt_BR"})
    for registro in oportunidades:
        nomes.add(chave_nome(registro.get("partner_name") or registro.get("name"), registro.get("city")))
    for registro in contatos:
        nomes.add(chave_nome(registro.get("name"), registro.get("city")))
    for registro in oportunidades + contatos:
        if registro.get("website"):
            sites.add(chave_site(registro["website"]))
        if registro.get("phone"):
            telefones.add(digitos(registro["phone"])[-8:])
    sites.discard("")
    telefones.discard("")
    return {"nomes": nomes, "sites": sites, "telefones": telefones}


def _id_de(odoo, modelo, dominio):
    achados = odoo.chamar(modelo, "search_read", domain=dominio, fields=["id"], limit=1)
    return achados[0]["id"] if achados else False


def _marcador(odoo, nome):
    if not nome:
        return False
    existente = _id_de(odoo, "crm.tag", [["name", "=", nome]])
    return existente or odoo.chamar("crm.tag", "create", vals_list=[{"name": nome}])[0]


def _whatsapp(telefone, mensagem):
    numero = digitos(telefone)
    return f"https://wa.me/{numero}?text={quote(mensagem)}" if numero and mensagem else ""


def _descricao(empresa):
    e = html.escape
    partes = []
    for rotulo, chave in (("Por que combina", "fit"), ("Dor provável", "pain")):
        if empresa.get(chave):
            partes.append(f"<p><b>{rotulo}:</b> {e(empresa[chave])}</p>")
    link = _whatsapp(empresa.get("whatsapp") or empresa.get("phone"), empresa.get("message_whatsapp"))
    if empresa.get("message_whatsapp"):
        partes.append("<p><b>Mensagem de WhatsApp:</b><br/>%s</p>" % e(empresa["message_whatsapp"]).replace("\n", "<br/>"))
        if link:
            partes.append(f'<p><a href="{e(link)}" target="_blank">Abrir o WhatsApp com a mensagem pronta</a></p>')
    if empresa.get("message_email"):
        partes.append("<p><b>Mensagem de e-mail:</b><br/>%s</p>" % e(empresa["message_email"]).replace("\n", "<br/>"))
    extras = [f"{TRAZER.get(c, c)}: {e(str(empresa[c]))}" for c in ("instagram", "responsavel", "endereco") if empresa.get(c)]
    if extras:
        partes.append("<p>%s</p>" % "<br/>".join(extras))
    if empresa.get("sources"):
        partes.append("<p><b>Fontes:</b><br/>%s</p>" % "<br/>".join(e(s) for s in empresa["sources"]))
    partes.append("<p><i>Encontrada pela rotina de prospecção.</i></p>")
    return "".join(partes)


def enviar(odoo, perfil, empresas):
    """Cria ate' `quantidade` oportunidades novas. Devolve criados e pulados (com motivo)."""
    conhecido = conhecidas(odoo)
    marcador = _marcador(odoo, perfil.get("marcador"))
    brasil = _id_de(odoo, "res.country", [["code", "=", "BR"]])
    hoje = date.today().isoformat()
    criados, pulados = [], []
    for empresa in empresas or []:
        nome = (empresa.get("company") or "").strip()
        if not nome:
            pulados.append({"empresa": "", "motivo": "sem nome"})
            continue
        if len(criados) >= int(perfil.get("quantidade") or 5):
            pulados.append({"empresa": nome, "motivo": "passou da quantidade do dia"})
            continue
        site = chave_site(empresa.get("website"))
        fone = digitos(empresa.get("phone"))[-8:]
        chave = chave_nome(nome, empresa.get("city") or perfil.get("cidade"))
        motivo = ("mesmo nome na mesma cidade" if chave in conhecido["nomes"] else
                  "mesmo site" if site and site in conhecido["sites"] else
                  "mesmo telefone" if fone and fone in conhecido["telefones"] else "")
        if motivo:
            pulados.append({"empresa": nome, "motivo": motivo})
            continue
        uf = (empresa.get("state") or "").strip().upper()
        estado = _id_de(odoo, "res.country.state", [["code", "=", uf], ["country_id", "=", brasil]]) if uf and brasil else False
        nota = str(empresa.get("score") or "2")
        valores = {
            "type": perfil.get("tipo") or "opportunity",
            "name": nome,
            "partner_name": nome,
            "contact_name": empresa.get("responsavel") or empresa.get("contact") or False,
            "phone": empresa.get("phone") or empresa.get("whatsapp") or False,
            "email_from": empresa.get("email") or False,
            "website": empresa.get("website") or False,
            "city": empresa.get("city") or False,
            "state_id": estado,
            "country_id": brasil,
            "priority": nota if nota in ("0", "1", "2", "3") else "2",
            "user_id": perfil.get("vendedor_id") or False,
            "tag_ids": [[6, 0, [marcador]]] if marcador else [],
            "description": _descricao(empresa),
        }
        novo = odoo.chamar("crm.lead", "create", vals_list=[valores])[0]
        atividade = {"act_type_xmlid": "mail.mail_activity_data_call", "date_deadline": hoje,
                     "summary": "Primeiro contato", "note": html.escape(empresa.get("pain") or "")}
        if perfil.get("vendedor_id"):
            atividade["user_id"] = perfil["vendedor_id"]
        odoo.chamar("crm.lead", "activity_schedule", ids=[novo], **atividade)
        criados.append({"id": novo, "empresa": nome, "nota": valores["priority"], "link": odoo.link("crm.lead", novo)})
        conhecido["nomes"].add(chave)
        if site:
            conhecido["sites"].add(site)
        if fone:
            conhecido["telefones"].add(fone)
    return {"criados": criados, "pulados": pulados}


def recentes(odoo, marcadores, limite=30):
    if not marcadores:
        return []
    registros = odoo.chamar(
        "crm.lead", "search_read", domain=[["tag_ids.name", "in", list(marcadores)]],
        fields=["id", "name", "priority", "phone", "city", "create_date", "stage_id", "user_id"],
        order="create_date desc", limit=limite)
    for registro in registros:
        registro["link"] = odoo.link("crm.lead", registro["id"])
        registro["stage"] = (registro.get("stage_id") or [None, ""])[1]
        registro["vendedor"] = (registro.get("user_id") or [None, ""])[1]
    return registros
