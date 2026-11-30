"""A ficha da empresa que vai no campo de notas da oportunidade.

So' HTML que o Odoo guarda como esta' (classes do Bootstrap do proprio Odoo,
que tambem funcionam no tema escuro). Ordem pensada para o vendedor: por que
ligar, com quem falar, o que dizer, como achar, e o cadastro oficial no fim.
"""

import html
from datetime import date
from urllib.parse import quote

from . import receita

e = html.escape

AVISO_CONTADOR = "cadastro na Receita: pode ser do escritório de contabilidade"


def data_br(dia):
    try:
        return date.fromisoformat(str(dia)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return e(str(dia or ""))


def _dinheiro(valor):
    inteiro, _, centavos = f"{float(valor or 0):,.2f}".partition(".")
    return "R$ " + inteiro.replace(",", ".") + "," + centavos


def _link(url, texto=None):
    if not url:
        return ""
    alvo = url if "//" in url else "https://" + url
    return f'<a href="{e(alvo)}" target="_blank" rel="noopener">{e(texto or url)}</a>'


def _secao(titulo, corpo):
    return (f'<div class="mb-3"><h5 class="mb-2 pb-1 border-bottom">{titulo}</h5>{corpo}</div>'
            if corpo else "")


def _tabela(linhas):
    linhas = [(rotulo, valor) for rotulo, valor in linhas if valor]
    if not linhas:
        return ""
    corpo = "".join(f'<tr><td class="text-muted text-nowrap" style="width:32%">{rotulo}</td><td>{valor}</td></tr>'
                    for rotulo, valor in linhas)
    return f'<table class="table table-sm mb-0"><tbody>{corpo}</tbody></table>'


def _selo(texto, cor="secondary"):
    return f'<span class="badge rounded-pill text-bg-{cor} me-1">{e(texto)}</span>'


def whatsapp(telefone, mensagem):
    numero = "".join(c for c in str(telefone or "") if c.isdigit())
    numero = "55" + numero if len(numero) in (10, 11) else numero
    return f"https://wa.me/{numero}?text={quote(mensagem)}" if numero and mensagem else ""


def _texto(valor):
    return e(str(valor or "")).replace("\n", "<br/>")


def _cabecalho(empresa, cadastro, nota):
    selos = []
    if cadastro:
        selos.append(_selo("Ativa na Receita", "success") if cadastro.get("situacao") == "ATIVA"
                     else _selo(cadastro.get("situacao") or "?", "danger"))
        porte = {"MEI": "MEI", "ME": "Microempresa", "EPP": "Pequena empresa", "DEMAIS": "Média ou grande"}
        if cadastro.get("porte"):
            selos.append(_selo(porte.get(cadastro["porte"], cadastro["porte"]), "primary"))
        anos = receita.anos_desde(cadastro.get("abertura"))
        if anos is not None:
            selos.append(_selo("Aberta este ano" if anos < 1 else f"{anos} ano{'s' if anos != 1 else ''} de empresa", "info"))
        if cadastro.get("simples") and not cadastro.get("mei"):
            selos.append(_selo("Simples Nacional"))
        if not cadastro.get("matriz"):
            selos.append(_selo("Filial", "warning"))
    if empresa.get("rating"):
        avaliacoes = f" · {empresa['reviews']} avaliações" if empresa.get("reviews") else ""
        selos.append(_selo(f"★ {empresa['rating']} no Google{avaliacoes}", "warning"))
    estrelas = "★" * nota + "☆" * (3 - nota)
    oficial = ""
    if cadastro and cadastro.get("razao_social"):
        oficial = f'<div class="text-muted small">{e(cadastro["razao_social"])} · CNPJ {e(cadastro["cnpj"])}</div>'
    return (f'<div class="mb-3"><h4 class="mb-0">{e(empresa.get("company") or "")} '
            f'<span class="text-warning" title="Nota da prospecção">{estrelas}</span></h4>{oficial}'
            f'<div class="mt-2">{"".join(selos)}</div></div>')


def _motivo(empresa):
    partes = []
    if empresa.get("fit"):
        partes.append(f'<p class="mb-2"><b>Por que combina:</b> {_texto(empresa["fit"])}</p>')
    if empresa.get("pain"):
        partes.append(f'<p class="mb-2"><b>Dor provável:</b> {_texto(empresa["pain"])}</p>')
    evidencias = [ev for ev in empresa.get("evidence") or [] if isinstance(ev, dict) and (ev.get("detail") or ev.get("signal"))]
    if evidencias:
        itens = "".join(
            f'<li><b>{e(ev.get("signal") or "Sinal")}</b>: {e(ev.get("detail") or "")}'
            f'{" (" + _link(ev["url"], "ver") + ")" if ev.get("url") else ""}</li>' for ev in evidencias)
        partes.append(f'<ul class="mb-0">{itens}</ul>')
    return "".join(partes)


def _pessoas(empresa, cadastro):
    partes = []
    decisor = empresa.get("decision_maker") or {}
    if isinstance(decisor, dict) and decisor.get("name"):
        fonte = f' · {_link(decisor["source"], "fonte")}' if decisor.get("source") else ""
        cargo = f' <span class="text-muted">({e(decisor["role"])})</span>' if decisor.get("role") else ""
        partes.append(f'<p class="mb-2"><b>{e(decisor["name"])}</b>{cargo}{fonte}</p>')
    socios = (cadastro or {}).get("socios") or []
    if socios:
        linhas = "".join(
            f'<tr><td><b>{e(s["nome"])}</b></td><td class="text-muted">{e(s.get("qualificacao") or "")}</td>'
            f'<td class="text-muted text-nowrap">{"desde " + data_br(s["desde"]) if s.get("desde") else ""}</td></tr>'
            for s in socios[:5])
        mais = f'<div class="text-muted small">e mais {len(socios) - 5}</div>' if len(socios) > 5 else ""
        partes.append(f'<div class="small text-muted mb-1">Sócios e administradores (Receita Federal)</div>'
                      f'<table class="table table-sm mb-0"><tbody>{linhas}</tbody></table>{mais}')
    return "".join(partes)


def _abordagem(empresa, telefone_whatsapp):
    partes = []
    if empresa.get("positioning"):
        partes.append(f'<div class="alert alert-info py-2 mb-2"><b>Posicionamento:</b> {_texto(empresa["positioning"])}</div>')
    link = whatsapp(telefone_whatsapp, empresa.get("message_whatsapp"))
    if empresa.get("message_whatsapp"):
        botao = (f'<p class="mb-2"><a class="btn btn-success btn-sm" href="{e(link)}" target="_blank" rel="noopener">'
                 f'Abrir o WhatsApp com a mensagem pronta</a></p>') if link else ""
        partes.append(f'<div class="small text-muted mb-1">Mensagem de abertura (WhatsApp)</div>'
                      f'<blockquote class="border-start border-3 border-success ps-3 mb-2">{_texto(empresa["message_whatsapp"])}</blockquote>{botao}')
    if empresa.get("message_email"):
        partes.append(f'<div class="small text-muted mb-1">E-mail</div>'
                      f'<blockquote class="border-start border-3 border-primary ps-3 mb-0">{_texto(empresa["message_email"])}</blockquote>')
    return "".join(partes)


def roteiro(empresa):
    """Caminhos validos do 'se o cliente responder...' (cada um com situacao e resposta)."""
    return [p for p in empresa.get("playbook") or []
            if isinstance(p, dict) and (p.get("when") or "").strip() and (p.get("reply") or "").strip()]


def _roteiro(empresa):
    itens = []
    for numero, passo in enumerate(roteiro(empresa), 1):
        proximo = (f'<div class="small mt-1"><b>Próximo passo:</b> {_texto(passo["next"])}</div>'
                   if passo.get("next") else "")
        itens.append(
            f'<div class="border rounded p-2 mb-2"><div><b>{numero}. Se {_texto(passo["when"])}</b></div>'
            f'<blockquote class="border-start border-3 border-secondary ps-3 my-1">{_texto(passo["reply"])}</blockquote>'
            f'{proximo}</div>')
    return "".join(itens)


def _avaliacoes(empresa):
    g = empresa.get("_google") or {}
    melhores, piores = list(g.get("melhores") or []), list(g.get("piores") or [])
    for c in g.get("comentarios") or []:  # formato antigo: separa pela nota
        (piores if c.get("nota") and int(c["nota"]) <= 3 else melhores).append(c)

    def item(c):
        topo = ""
        if c.get("nota") or c.get("quando"):
            topo = (f'<span class="text-warning">{"★" * int(c.get("nota") or 0)}{"☆" * (5 - int(c.get("nota") or 0)) if c.get("nota") else ""}</span> '
                    f'<span class="text-muted small">{e(c.get("quando") or "")}</span><br/>')
        return f'<li class="mb-2">{topo}"{e(c.get("texto") or "")}"</li>'

    def lista(titulo, comentarios):
        itens = "".join(item(c) for c in comentarios[:5] if c.get("texto"))
        return (f'<div class="small fw-bold mb-1">{titulo}</div><ul class="mb-2 ps-3 small">{itens}</ul>' if itens else "")

    partes = []
    if empresa.get("weak_points"):
        partes.append(f'<div class="alert alert-warning py-2 mb-2"><b>Onde estão falhando:</b> {_texto(empresa["weak_points"])}</div>')
    colunas = [lista("👎 Piores avaliações", piores), lista("👍 Melhores avaliações", melhores)]
    colunas = [c for c in colunas if c]
    if colunas:
        largura = "col-md-6" if len(colunas) == 2 else "col-12"
        partes.append('<div class="row">' + "".join(f'<div class="{largura}">{c}</div>' for c in colunas) + "</div>")
    return "".join(partes)


def _contatos(empresa, cadastro):
    linhas = []
    if empresa.get("phone"):
        linhas.append(("Telefone", e(receita.telefone_formatado(empresa["phone"]))))
    if empresa.get("whatsapp"):
        linhas.append(("WhatsApp", e(receita.telefone_formatado(empresa["whatsapp"]))))
    if empresa.get("email"):
        linhas.append(("E-mail", f'<a href="mailto:{e(empresa["email"])}">{e(empresa["email"])}</a>'))
    if cadastro:
        conhecidos = {receita.telefone_formatado(empresa.get(c)) for c in ("phone", "whatsapp")}
        for numero in cadastro.get("telefones") or []:
            if numero not in conhecidos:
                linhas.append(("Telefone", f'{e(numero)} <span class="text-muted small">({AVISO_CONTADOR})</span>'))
        if cadastro.get("email") and cadastro["email"] != (empresa.get("email") or "").lower():
            linhas.append(("E-mail", f'{e(cadastro["email"])} <span class="text-muted small">({AVISO_CONTADOR})</span>'))
    for rotulo, chave in (("Site", "website"), ("Instagram", "instagram"), ("Facebook", "facebook"),
                          ("LinkedIn", "linkedin"), ("YouTube", "youtube"), ("TikTok", "tiktok"),
                          ("Google Maps", "google_maps")):
        if empresa.get(chave):
            linhas.append((rotulo, _link(empresa[chave], "abrir no mapa" if chave == "google_maps" else None)))
    if empresa.get("hours"):
        linhas.append(("Horário", e(empresa["hours"])))
    return _tabela(linhas)


def _sobre(empresa):
    lido = empresa.get("_site") or {}
    google = empresa.get("_google") or {}
    linhas = []
    if google.get("categoria"):
        linhas.append(("Categoria no Google", e(google["categoria"])))
    if google.get("resumo"):
        linhas.append(("Resumo do Google", e(google["resumo"])))
    if lido.get("descricao") or lido.get("titulo"):
        linhas.append(("Como se apresenta no site", e(lido.get("descricao") or lido.get("titulo"))))
    return _tabela(linhas)


def _google(empresa):
    g = empresa.get("_google") or {}
    if not g:
        return ""
    cor = "success" if g.get("funcionando") else "danger"
    selos = _selo(g.get("status") or "Sem status", cor)
    if g.get("nota"):
        selos += _selo(f"★ {g['nota']} · {g.get('avaliacoes', 0)} avaliações", "warning")
    if g.get("distancia_km") is not None:
        selos += _selo(f"{g['distancia_km']} km do centro da busca", "info")
    linhas = [
        ("Endereço no Google", e(g.get("endereco") or "")),
        ("Telefone no Google", e(g.get("telefone") or "")),
        ("Horário", "<br/>".join(e(h) for h in g.get("horario") or [])),
        ("Ficha", _link(g.get("maps"), "abrir no Google Maps") if g.get("maps") else ""),
    ]
    return f'<div class="mb-2">{selos}</div>{_tabela(linhas)}'


def _cadastro(cadastro):
    if not cadastro:
        return ""
    end = cadastro.get("endereco") or {}
    endereco = ", ".join(p for p in (end.get("logradouro"), end.get("numero"), end.get("complemento"),
                                     end.get("bairro")) if p)
    cep = end.get("cep") or ""
    cep = f"{cep[:5]}-{cep[5:]}" if len(cep) == 8 else cep
    local = f"{receita.nome_proprio(end.get('municipio'))} - {end.get('uf', '')}" + (f" · CEP {cep}" if cep else "")
    secundarias = cadastro.get("cnaes_secundarios") or []
    lista = "".join(f'<li>{e(c["codigo"])} · {e(c["descricao"])}</li>' for c in secundarias[:6])
    if len(secundarias) > 6:
        lista += f'<li class="text-muted">e mais {len(secundarias) - 6}</li>'
    regime = "MEI" if cadastro.get("mei") else "Simples Nacional" if cadastro.get("simples") else "Fora do Simples"
    situacao = e(cadastro.get("situacao") or "")
    if cadastro.get("situacao_desde"):
        situacao += f' <span class="text-muted">desde {data_br(cadastro["situacao_desde"])}</span>'
    return _tabela([
        ("CNPJ", f'<b>{e(cadastro.get("cnpj") or "")}</b> · {"Matriz" if cadastro.get("matriz") else "Filial"}'),
        ("Razão social", e(cadastro.get("razao_social") or "")),
        ("Nome fantasia", e(cadastro.get("nome_fantasia") or "")),
        ("Situação", situacao),
        ("Abertura", data_br(cadastro.get("abertura")) if cadastro.get("abertura") else ""),
        ("Natureza jurídica", e(cadastro.get("natureza") or "")),
        ("Capital social", _dinheiro(cadastro["capital_social"]) if cadastro.get("capital_social") else ""),
        ("Regime", regime),
        ("Atividade principal", f'{e(cadastro["cnae"]["codigo"])} · {e(cadastro["cnae"]["descricao"])}'
         if (cadastro.get("cnae") or {}).get("codigo") else ""),
        ("Outras atividades", f'<ul class="mb-0 ps-3">{lista}</ul>' if lista else ""),
        ("Endereço", f'{e(endereco)}<br/>{e(local)}' if endereco else e(local)),
    ])


def _conferencia(checagens):
    icone = {"ok": ("✓", "text-success"), "aviso": ("!", "text-warning"), "falha": ("✕", "text-danger"),
             "sem_resposta": ("?", "text-muted")}
    itens = "".join(f'<li><b class="{icone[estado][1]}">{icone[estado][0]}</b> {e(texto)}</li>'
                    for estado, texto in checagens)
    return f'<ul class="list-unstyled mb-0">{itens}</ul>' if itens else ""


def _fontes(empresa, cadastro):
    urls = []
    for url in [empresa.get("cnpj_source")] + list(empresa.get("sources") or []):
        if url and url not in urls:
            urls.append(url)
    itens = "".join(f"<li>{_link(u)}</li>" for u in urls)
    if cadastro:
        itens += (f'<li>Receita Federal, pela {e(cadastro.get("fonte") or "")}, consultada em '
                  f'{data_br(cadastro.get("consultado_em"))}</li>')
    return f'<ul class="mb-0 small">{itens}</ul>' if itens else ""


def montar(empresa, cadastro, checagens, nota, telefone_whatsapp):
    return "".join([
        _cabecalho(empresa, cadastro, nota),
        _secao("🎯 Por que ligar", _motivo(empresa)),
        _secao("👤 Com quem falar", _pessoas(empresa, cadastro)),
        _secao("⭐ O que os clientes dizem no Google", _avaliacoes(empresa)),
        _secao("💬 Abordagem", _abordagem(empresa, telefone_whatsapp)),
        _secao("🧭 Se o cliente responder", _roteiro(empresa)),
        _secao("🏪 Sobre a empresa", _sobre(empresa)),
        _secao("📍 Perfil no Google", _google(empresa)),
        _secao("📞 Contatos e presença online", _contatos(empresa, cadastro)),
        _secao("🏢 Cadastro na Receita Federal", _cadastro(cadastro)),
        _secao("✅ Conferência automática", _conferencia(checagens)),
        _secao("🔗 Fontes", _fontes(empresa, cadastro)),
        '<p class="text-muted small mb-0">Encontrada pela rotina de prospecção. '
        'Dados públicos; nenhuma mensagem foi enviada.</p>',
    ])
