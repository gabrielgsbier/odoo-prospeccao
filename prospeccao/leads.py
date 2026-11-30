"""Conferir cada empresa e criar as oportunidades no Odoo, so' com o que o CRM ja' tem.

Quem decide se uma empresa entra e' este codigo, nunca a IA:

1. o CNPJ tem digito certo e existe na Receita (`receita.py`);
2. esta' ATIVA, na cidade, no porte e na atividade (CNAE) do perfil;
3. o nome bate com o cadastro, ou outra prova liga a empresa ao CNPJ
   (telefone igual ao da Receita, e-mail no dominio do site, CNPJ visto no
   proprio site);
4. ainda nao esta' no Odoo (mesmo CNPJ ou outra filial, site, telefone ou
   nome na cidade);
5. tem ao menos um contato publico.

Telefone com formato errado, e-mail invalido e site que nao abre nao entram
nos campos do Odoo: aparecem na conferencia da ficha.
"""

import html
import re
import urllib.error
import urllib.request
from datetime import date
from urllib.parse import urlparse

from . import dados, ficha, mapa, receita
from . import site as leitor_site
from .odoo import ErroOdoo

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
    "instagram": "Instagram", "responsavel": "Nome de quem decide", "endereco": "Endereço",
    "avaliacoes": "Nota no Google",
}
PORTES = {"mei": "MEI", "micro": "Microempresa (ME)", "pequena": "Pequena empresa (EPP)",
          "media": "Média ou grande"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
ORIGEM = "Prospecção automática"
# O que o vendedor le' fica na ficha; o que vai para o cliente fala da solucao, nunca da reclamacao.
# Prometer o que existe, sem detalhe que vire cobranca ("um clique" vira reclamacao no segundo clique).
PROMESSA_ABSOLUTA = re.compile(r"um (?:s[oó] )?clique|sem redigitar|sem digitar|sem montar|nunca mais|zero (?:erro|falha)|"
                               r"100 ?%|garant(?:e|imos|ido)|em segundos|sozinh[oa]s?|na hora|sem erro", re.I)
CITA_PROBLEMA = re.compile(r"reclama|avalia[çc]|no google|estrelas?|clientes? (?:dizem|falam|comentam)", re.I)


class Pular(Exception):
    def __init__(self, motivo, tentar_de_novo=False):
        super().__init__(motivo)
        self.motivo = motivo
        self.tentar_de_novo = tentar_de_novo


def digitos(telefone):
    numero = re.sub(r"\D", "", telefone or "")
    return "55" + numero if len(numero) in (10, 11) else numero


def chave_site(url):
    if not url:
        return ""
    host = urlparse(url if "//" in url else "//" + url).netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def chave_nome(nome, cidade):
    texto = re.sub(r"[^a-z0-9]+", " ", receita.sem_acento(nome)).strip()
    return f"{texto}|{receita.sem_acento((cidade or '').split('-')[0])}"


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
        if registro.get("name") and registro.get("partner_name"):
            nomes.add(chave_nome(registro["name"], registro.get("city")))
    for registro in contatos:
        nomes.add(chave_nome(registro.get("name"), registro.get("city")))
    for registro in oportunidades + contatos:
        if registro.get("website"):
            sites.add(chave_site(registro["website"]))
        if registro.get("phone"):
            telefones.add(digitos(registro["phone"])[-8:])
    sites.discard("")
    telefones.discard("")
    return {"nomes": nomes, "sites": sites, "telefones": telefones, "cnpjs": set()}


def _cnpj_no_odoo(odoo, cnpj):
    """Motivo se o CNPJ (ou outra filial) ja' esta' no Odoo, senao ''."""
    contexto = {"active_test": False}
    inteiro, inicio = receita.formatado(cnpj), receita.raiz(cnpj)
    if odoo.chamar("crm.lead", "search_count", domain=[["description", "ilike", inteiro]], context=contexto):
        return "mesmo CNPJ já está no Odoo"
    if odoo.chamar("res.partner", "search_count", context=contexto,
                   domain=["|", ["vat", "ilike", inteiro], ["vat", "ilike", receita.limpo(cnpj)]]):
        return "mesmo CNPJ já é contato no Odoo"
    if odoo.chamar("crm.lead", "search_count", domain=[["description", "ilike", inicio + "/"]], context=contexto):
        return "outra filial da mesma empresa já está no Odoo"
    return ""


def _id_de(odoo, modelo, dominio):
    achados = odoo.chamar(modelo, "search_read", domain=dominio, fields=["id"], limit=1)
    return achados[0]["id"] if achados else False


def _criar_se_preciso(odoo, modelo, nome):
    if not nome:
        return False
    try:
        return _id_de(odoo, modelo, [["name", "=", nome]]) or odoo.chamar(modelo, "create", vals_list=[{"name": nome}])[0]
    except ErroOdoo:
        return False  # usuario sem permissao: segue sem


_sites = {}


def site_abre(url):
    """'ok', 'falha' (nao existe ou quebrado) ou 'sem_resposta' (lento ou fora agora)."""
    alvo = url if "//" in url else "https://" + url
    if alvo in _sites:
        return _sites[alvo]
    pedido = urllib.request.Request(alvo, headers={"User-Agent": "Mozilla/5.0 (odoo-prospeccao)"})
    try:
        with urllib.request.urlopen(pedido, timeout=10) as resposta:
            estado = "ok" if resposta.status < 400 else "falha"
    except urllib.error.HTTPError as erro:
        # 401/403/429: o site existe, so' barrou robo.
        estado = "falha" if erro.code in (404, 410) or erro.code >= 500 else "ok"
    except (TimeoutError, OSError) as erro:
        motivo = str(getattr(erro, "reason", erro)).lower()
        sem_dominio = any(p in motivo for p in ("getaddrinfo", "name or service", "nodename", "no address"))
        estado = "falha" if sem_dominio else "sem_resposta"
    _sites[alvo] = estado
    return estado


def _provas_do_cnpj(empresa, cadastro):
    """Outras provas, alem do nome, de que o CNPJ e' desta empresa."""
    provas = []
    meus = {digitos(empresa.get(c))[-8:] for c in ("phone", "whatsapp") if empresa.get(c)}
    if meus & {digitos(t)[-8:] for t in cadastro.get("telefones") or []}:
        provas.append("telefone igual ao da Receita")
    site = chave_site(empresa.get("website"))
    if site and (cadastro.get("email") or "").endswith("@" + site):
        provas.append("e-mail da Receita no domínio do site")
    no_site = [c["valor"] for c in (empresa.get("_site") or {}).get("cnpjs", [])]
    if cadastro.get("cnpj") in no_site or (site and chave_site(empresa.get("cnpj_source")) == site):
        provas.append("CNPJ publicado no próprio site")
    google = empresa.get("_google") or {}
    if google.get("cep") and google["cep"] == re.sub(r"\D", "", (cadastro.get("endereco") or {}).get("cep") or ""):
        provas.append("CEP do Google igual ao da Receita")
    if google.get("telefone") and digitos(google["telefone"])[-8:] in {digitos(t)[-8:] for t in cadastro.get("telefones") or []}:
        provas.append("telefone do Google igual ao da Receita")
    return provas


_lidos = {}
SINAL_DO_SITE = {"whatsapp": "whatsapp", "pedido_whatsapp": "whatsapp", "representantes": "representantes",
                 "vagas": "vagas", "loja": "canais"}


def _enriquecer(empresa, checagens):
    """Completa com o que o site e o Google publicam. So' preenche o que veio vazio."""
    empresa = dict(empresa)
    if empresa.get("place_id") and dados.config().get("google_chave"):
        try:
            google = mapa.ficha(dados.config()["google_chave"], empresa["place_id"])
        except mapa.ErroMapa as erro:
            checagens.append(("sem_resposta", f"Perfil no Google não respondeu agora: {erro}"))
            google = None
        if google:
            empresa["_google"] = google
            if google["status"] == "Fechada de vez":
                raise Pular("fechada de vez segundo o Google")
            for campo, valor in (("phone", google["telefone"]), ("website", google["site"]),
                                 ("google_maps", google["maps"]), ("rating", google["nota"]),
                                 ("reviews", google["avaliacoes"]), ("city", google["cidade"]), ("state", google["uf"])):
                if valor and not empresa.get(campo):
                    empresa[campo] = valor
            checagens.append(("ok" if google["funcionando"] else "aviso",
                              f"No Google: {google['status'] or 'sem status'}"
                              + (f", nota {google['nota']} em {google['avaliacoes']} avaliações" if google.get("nota") else "")))
    if not empresa.get("_google") and isinstance(empresa.get("google"), dict) and empresa["google"].get("nome"):
        # Perfil do Google lido pela rotina (sem chave): mesmo formato do mapa.py.
        google = {"status": "", "funcionando": True, "horario": [], "comentarios": [], "melhores": [], "piores": [],
                  "avaliacoes": 0} | empresa["google"]
        google["cep"] = re.sub(r"\D", "", str(google.get("cep") or ""))
        empresa["_google"] = google
        for campo, valor in (("phone", google.get("telefone")), ("google_maps", google.get("maps")),
                             ("rating", google.get("nota")), ("reviews", google.get("avaliacoes"))):
            if valor and not empresa.get(campo):
                empresa[campo] = valor
    if empresa.get("website"):
        url = empresa["website"]
        if url not in _lidos:
            _lidos[url] = leitor_site.ler(url)
        lido = _lidos[url]
        if lido["abriu"]:
            empresa["_site"] = lido
            if not empresa.get("cnpj") and lido["cnpjs"]:
                empresa["cnpj"] = lido["cnpjs"][0]["valor"]
                empresa["cnpj_source"] = lido["cnpjs"][0]["pagina"]
                checagens.append(("ok", f"CNPJ achado no próprio site ({lido['cnpjs'][0]['pagina']})"))
            for campo, lista in (("phone", "telefones"), ("whatsapp", "whatsapp"), ("email", "emails")):
                if not empresa.get(campo) and lido[lista]:
                    empresa[campo] = lido[lista][0]["valor"]
            for rede, link in lido["redes"].items():
                if not empresa.get(rede):
                    empresa[rede] = link
            ja = {(ev.get("signal") or "").lower() for ev in empresa.get("evidence") or [] if isinstance(ev, dict)}
            novas = []
            for sinal in lido["sinais"]:
                rotulo = SINAIS.get(SINAL_DO_SITE.get(sinal["sinal"], ""), "Loja online")
                if sinal["sinal"] == "loja":
                    rotulo = "Tem loja online"
                if rotulo.lower() not in ja:
                    ja.add(rotulo.lower())
                    detalhe = sinal["detalhe"] if sinal["sinal"] in ("loja", "whatsapp") else f"{sinal['detalhe']}: \"{sinal['trecho']}\""
                    novas.append({"signal": rotulo, "detail": detalhe,
                                  "url": sinal["pagina"]})
            empresa["evidence"] = list(empresa.get("evidence") or []) + novas
    return empresa


def preparar(odoo, perfil, empresa, conhecido):
    """Confere uma empresa. Devolve os dados prontos ou levanta Pular(motivo)."""
    nome = (empresa.get("company") or "").strip()
    if not nome:
        raise Pular("sem nome")
    checagens = []
    cadastro = None
    empresa = _enriquecer(empresa, checagens)
    numero = receita.limpo(empresa.get("cnpj"))
    if numero:
        if not receita.valido(numero):
            raise Pular(f"CNPJ {empresa.get('cnpj')} com dígito errado (digitado errado ou inventado)")
        try:
            cadastro = receita.consultar(numero)
        except receita.SemResposta as erro:
            raise Pular("a Receita não respondeu agora: rode de novo mais tarde", tentar_de_novo=True) from erro
        if cadastro is None:
            raise Pular(f"CNPJ {receita.formatado(numero)} não existe na Receita")
        motivos = receita.reprovacoes(cadastro, perfil)
        if motivos:
            raise Pular("; ".join(motivos))
        if cadastro["cnpj"] in conhecido["cnpjs"]:
            raise Pular("mesmo CNPJ repetido nesta lista")
        repetido = _cnpj_no_odoo(odoo, numero)
        if repetido:
            raise Pular(repetido)
        desde = cadastro.get("situacao_desde") or cadastro.get("abertura")
        checagens.append(("ok", f"CNPJ válido e ATIVO na Receita desde {ficha.data_br(desde)}"))
        endereco = cadastro.get("endereco") or {}
        checagens.append(("ok", f"Endereço oficial em {receita.nome_proprio(endereco.get('municipio'))} - {endereco.get('uf')}"))
        if receita.nome_confere(nome, cadastro):
            checagens.append(("ok", "Nome confere com o cadastro da Receita"))
        else:
            provas = _provas_do_cnpj(empresa, cadastro)
            if not provas:
                raise Pular(f"nome não bate com a Receita ({cadastro.get('razao_social')}) "
                            "e nada mais liga a empresa a esse CNPJ")
            checagens.append(("aviso", f"Nome diferente da razão social, confirmado por: {', '.join(provas)}"))
    elif perfil.get("exigir_cnpj", True):
        raise Pular("sem CNPJ (o perfil só aceita empresa conferida na Receita)")
    else:
        checagens.append(("aviso", "Sem CNPJ: dados oficiais não conferidos"))

    chave = chave_nome(nome, empresa.get("city") or perfil.get("cidade"))
    site = chave_site(empresa.get("website"))
    fone = digitos(empresa.get("phone"))[-8:]
    repetido = ("mesmo nome na mesma cidade" if chave in conhecido["nomes"] else
                "mesmo site" if site and site in conhecido["sites"] else
                "mesmo telefone" if fone and fone in conhecido["telefones"] else "")
    if repetido:
        raise Pular(repetido)

    # Contato errado nao vai para os campos do Odoo: so' aparece na conferencia.
    empresa = dict(empresa)
    for campo, rotulo in (("phone", "Telefone"), ("whatsapp", "WhatsApp")):
        if empresa.get(campo):
            if receita.telefone_valido(empresa[campo]):
                empresa[campo] = receita.telefone_formatado(empresa[campo])
                checagens.append(("ok", f"{rotulo} com DDD e formato válidos"))
            else:
                checagens.append(("falha", f"{rotulo} {empresa[campo]} com formato inválido: ficou fora"))
                empresa[campo] = ""
    if empresa.get("whatsapp") and not receita.celular(empresa["whatsapp"]):
        checagens.append(("aviso", "WhatsApp em número fixo (pode ser WhatsApp Business)"))
    if cadastro and "telefone igual ao da Receita" in _provas_do_cnpj(empresa, cadastro):
        checagens.append(("ok", "Telefone igual ao do cadastro na Receita"))
    if empresa.get("email"):
        email = empresa["email"].strip().lower()
        if EMAIL.match(email):
            empresa["email"] = email
            if site and email.endswith("@" + site):
                checagens.append(("ok", "E-mail no mesmo domínio do site"))
        else:
            checagens.append(("falha", f"E-mail {email} inválido: ficou fora"))
            empresa["email"] = ""
    if empresa.get("website"):
        estado = site_abre(empresa["website"])
        checagens.append((estado, {"ok": "Site abre", "falha": "Site não abre: ficou fora",
                                   "sem_resposta": "Site não respondeu a tempo: confira"}[estado]))
        if estado == "falha":
            empresa["website"] = ""
    if not empresa.get("message_whatsapp"):
        checagens.append(("aviso", "Sem mensagem de abertura"))
    para_o_cliente = " ".join([empresa.get("message_whatsapp") or "", empresa.get("message_email") or ""]
                              + [p.get("reply") or "" for p in ficha.roteiro(empresa)])
    if CITA_PROBLEMA.search(para_o_cliente):
        checagens.append(("aviso", "Mensagem ao cliente cita avaliação ou reclamação: reescreva pela solução"))
    exagero = PROMESSA_ABSOLUTA.search(para_o_cliente)
    if exagero:
        checagens.append(("aviso", f"Promessa absoluta na mensagem (\"{exagero.group(0)}\"): diga o que existe, sem garantir detalhe"))
    caminhos = len(ficha.roteiro(empresa))
    if caminhos < 3:
        checagens.append(("aviso", f"Roteiro com {caminhos} caminho(s): o padrão é 3 ou mais para quando o cliente responder"))
    if not any(empresa.get(c) for c in ("phone", "whatsapp", "email", "website")) and not (cadastro or {}).get("telefones"):
        raise Pular("nenhum contato público válido")

    if cadastro and "nova" in (perfil.get("sinais") or []):
        anos = receita.anos_desde(cadastro.get("abertura"))
        if anos is not None and anos <= 2:
            empresa["evidence"] = list(empresa.get("evidence") or []) + [{
                "signal": SINAIS["nova"], "detail": f"aberta em {ficha.data_br(cadastro['abertura'])} (Receita Federal)"}]

    texto_nota = str(empresa.get("score") or "2")
    nota = max(1, min(int(texto_nota) if texto_nota.isdigit() else 2, 3))
    if any(estado == "aviso" and texto.startswith("Nome diferente") for estado, texto in checagens):
        nota = min(nota, 2)
    return {"empresa": empresa, "cadastro": cadastro, "checagens": checagens, "nota": nota,
            "chave": chave, "site": site, "fone": fone}


def _decisor(empresa, cadastro):
    decisor = empresa.get("decision_maker") or {}
    if isinstance(decisor, dict) and decisor.get("name"):
        return decisor["name"], decisor.get("role") or ""
    if empresa.get("responsavel"):
        return empresa["responsavel"], ""
    # Quem administra ha' mais tempo costuma ser quem fundou e decide.
    socios = sorted((cadastro or {}).get("socios") or [], key=lambda s: s.get("desde") or "9999")
    for palavra in ("administrador", "titular", "presidente", "diretor", "sócio"):
        for socio in socios:
            if palavra in (socio.get("qualificacao") or "").lower():
                return socio["nome"], socio["qualificacao"]
    if socios:
        return socios[0]["nome"], socios[0].get("qualificacao") or ""
    # Empresario individual e MEI nao tem quadro de socios: o dono e' a propria razao social.
    if cadastro and ("individual" in (cadastro.get("natureza") or "").lower() or cadastro.get("mei")):
        nome = re.sub(r"^\d[\d.]*\s+", "", cadastro.get("razao_social") or "")  # MEI vem como "12.345.678 NOME"
        return receita.nome_proprio(nome), "Titular"
    return "", ""


def _valores(odoo, perfil, pronto, ids):
    empresa, cadastro = pronto["empresa"], pronto["cadastro"]
    end = (cadastro or {}).get("endereco") or {}
    cidade = empresa.get("city") or ""
    if end.get("municipio") and receita.sem_acento(cidade) != receita.sem_acento(end["municipio"]):
        cidade = receita.nome_proprio(end["municipio"])
    uf = (end.get("uf") or empresa.get("state") or "").strip().upper()
    estado = (_id_de(odoo, "res.country.state", [["code", "=", uf], ["country_id", "=", ids["brasil"]]])
              if uf and ids["brasil"] else False)
    rua = ", ".join(p for p in (end.get("logradouro"), end.get("numero"), end.get("complemento")) if p)
    cep = end.get("cep") or ""
    contato, cargo = _decisor(empresa, cadastro)
    telefone = empresa.get("phone") or empresa.get("whatsapp") or ""
    if not telefone and (cadastro or {}).get("telefones"):
        telefone = cadastro["telefones"][0]
    whatsapp_de = empresa.get("whatsapp") or (empresa.get("phone") if receita.celular(empresa.get("phone")) else "")
    valores = {
        "type": perfil.get("tipo") or "opportunity",
        "name": empresa["company"].strip(),
        "partner_name": (cadastro or {}).get("razao_social") or empresa["company"].strip(),
        "contact_name": contato or False,
        "function": cargo or False,
        "phone": telefone or False,
        "email_from": empresa.get("email") or False,
        "website": empresa.get("website") or False,
        "street": rua or empresa.get("endereco") or False,
        "street2": end.get("bairro") or False,
        "zip": f"{cep[:5]}-{cep[5:]}" if len(cep) == 8 else (cep or False),
        "city": cidade or False,
        "state_id": estado,
        "country_id": ids["brasil"],
        "priority": str(pronto["nota"]),
        "tag_ids": [[6, 0, [ids["marcador"]]]] if ids.get("marcador") else [],
        "source_id": ids.get("origem") or False,
        "description": ficha.montar(empresa, cadastro, pronto["checagens"], pronto["nota"], whatsapp_de),
    }
    if perfil.get("vendedor_id"):  # sem vendedor no perfil: o Odoo poe o dono da chave
        valores["user_id"] = perfil["vendedor_id"]
    return valores


def enviar(odoo, perfil, empresas, simular=False):
    """Confere e cria ate' `quantidade` oportunidades novas.

    `simular=True` so' confere, sem criar nada: a rotina usa para trocar as
    reprovadas antes de enviar. Devolve criados e pulados (com motivo).
    """
    conhecido = conhecidas(odoo)
    ids = {"brasil": _id_de(odoo, "res.country", [["code", "=", "BR"]])}
    if not simular:
        ids["marcador"] = _criar_se_preciso(odoo, "crm.tag", perfil.get("marcador"))
        ids["origem"] = _criar_se_preciso(odoo, "utm.source", ORIGEM)
    hoje = date.today().isoformat()
    limite = int(perfil.get("quantidade") or 5)
    criados, pulados = [], []
    for empresa in empresas or []:
        nome = (empresa.get("company") or "").strip()
        if len(criados) >= limite:
            pulados.append({"empresa": nome, "motivo": "passou da quantidade do dia"})
            continue
        try:
            pronto = preparar(odoo, perfil, empresa, conhecido)
        except Pular as pulo:
            pulados.append({"empresa": nome, "motivo": pulo.motivo, "tentar_de_novo": pulo.tentar_de_novo})
            continue
        cadastro = pronto["cadastro"]
        resumo = {"empresa": nome, "nota": str(pronto["nota"]), "cnpj": (cadastro or {}).get("cnpj", ""),
                  "avisos": [texto for estado, texto in pronto["checagens"] if estado != "ok"]}
        if simular:
            criados.append(resumo)
        else:
            valores = _valores(odoo, perfil, pronto, ids)
            novo = odoo.chamar("crm.lead", "create", vals_list=[valores])[0]
            quem = ""
            if valores["contact_name"]:
                quem = f"Falar com {valores['contact_name']}" + (f" ({valores['function']})" if valores["function"] else "") + ". "
            atividade = {"act_type_xmlid": "mail.mail_activity_data_call", "date_deadline": hoje,
                         "summary": "Primeiro contato",
                         "note": html.escape(quem + (pronto["empresa"].get("pain") or ""))}
            if perfil.get("vendedor_id"):
                atividade["user_id"] = perfil["vendedor_id"]
            odoo.chamar("crm.lead", "activity_schedule", ids=[novo], **atividade)
            criados.append(resumo | {"id": novo, "link": odoo.link("crm.lead", novo)})
        conhecido["nomes"].add(pronto["chave"])
        if cadastro:
            conhecido["cnpjs"].add(cadastro["cnpj"])
        if pronto["site"]:
            conhecido["sites"].add(pronto["site"])
        if pronto["fone"]:
            conhecido["telefones"].add(pronto["fone"])
    return {"criados": criados, "pulados": pulados, "simulado": simular}


def recentes(odoo, marcadores, limite=30):
    if not marcadores:
        return []
    registros = odoo.chamar(
        "crm.lead", "search_read", domain=[["tag_ids.name", "in", list(marcadores)]],
        fields=["id", "name", "priority", "phone", "city", "create_date", "stage_id", "user_id", "contact_name"],
        order="create_date desc", limit=limite)
    for registro in registros:
        registro["link"] = odoo.link("crm.lead", registro["id"])
        registro["stage"] = (registro.get("stage_id") or [None, ""])[1]
        registro["vendedor"] = (registro.get("user_id") or [None, ""])[1]
    return registros
