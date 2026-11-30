"""Le o site da empresa e tira o que esta' publicado: CNPJ, contatos, redes e sinais.

Tudo aqui e' leitura direta do HTML, sem IA: se o CNPJ esta' no rodape, o
codigo acha e confere o digito. Le a pagina inicial e ate' 6 paginas internas
que costumam ter contato e dados legais (contato, sobre, politica, trocas,
trabalhe conosco, representantes).
"""

import html
import re
import urllib.error
import urllib.request
from urllib.parse import unquote, urljoin, urlparse

from . import receita

AGENTE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) odoo-prospeccao/1.0"
PAGINAS = re.compile(r"contat|fale|sobre|quem-somos|quemsomos|empresa|institucional|privacidade|politica|"
                     r"termos|trocas|devolu|trabalhe|carreira|vagas|representante|revend|atendimento", re.I)
CNPJ = re.compile(r"(?<![\dA-Z])([0-9A-Z]{2}\.?[0-9A-Z]{3}\.?[0-9A-Z]{3}/?[0-9A-Z]{4}-?\d{2})(?![\dA-Z])")
TELEFONE = re.compile(r"(?:\+?55[\s.-]?)?\(?\b([1-9]{2})\)?[\s.-]?(9?\d{4})[\s.-]?(\d{4})\b")
EMAIL = re.compile(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", re.I)
REDES = {
    "instagram": re.compile(r"https?://(?:www\.)?instagram\.com/[A-Za-z0-9_.]+/?", re.I),
    "facebook": re.compile(r"https?://(?:www\.|pt-br\.|m\.)?facebook\.com/[A-Za-z0-9_.\-/]+", re.I),
    "linkedin": re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/(?:company|in)/[A-Za-z0-9_\-%]+/?", re.I),
    "youtube": re.compile(r"https?://(?:www\.)?youtube\.com/(?:@|c/|channel/|user/)[A-Za-z0-9_\-]+", re.I),
    "tiktok": re.compile(r"https?://(?:www\.)?tiktok\.com/@[A-Za-z0-9_.]+", re.I),
}
WHATSAPP = re.compile(r"(?:wa\.me/|api\.whatsapp\.com/send\?phone=|whatsapp\.com/send\?phone=)\+?(\d{10,13})", re.I)
LOJA = re.compile(r"carrinho|add[-_]to[-_]cart|adicionar ao carrinho|checkout|finalizar compra|"
                  r"woocommerce|shopify|nuvemshop|lojaintegrada|vtex|tray\.com|wix-stores", re.I)
PEDIDO_WHATSAPP = re.compile(r"pe[cç]a (?:j[aá] )?(?:pelo|no|via) whats|pedido[s]? (?:pelo|no|via) whats|"
                             r"compre (?:pelo|no|via) whats|or[cç]amento (?:pelo|no|via) whats", re.I)
REPRESENTANTE = re.compile(r"seja (?:um )?representante|representantes? comerciais|vendedor(?:es)? externo|"
                           r"seja (?:um )?revendedor|nossos representantes", re.I)
VAGAS = re.compile(r"trabalhe conosco|vagas abertas|estamos contratando|vaga de (?:vendedor|representante|"
                   r"comercial|auxiliar administrativo|faturista)", re.I)
PROVEDORES = re.compile(r"@(gmail|hotmail|outlook|live|yahoo|uol|bol|terra|ig)\.", re.I)
IGNORAR_EMAIL = re.compile(r"\.(png|jpg|jpeg|gif|webp|svg)$|sentry|wixpress|example\.|domain\.com|email\.com", re.I)


def _baixar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with urllib.request.urlopen(pedido, timeout=12) as resposta:
            if "html" not in (resposta.headers.get("Content-Type") or "html"):
                return "", resposta.geturl()
            bruto = resposta.read(1_500_000)
            tipo = resposta.headers.get_content_charset() or "utf-8"
            try:
                return bruto.decode(tipo), resposta.geturl()
            except (LookupError, UnicodeDecodeError):
                return bruto.decode("latin-1"), resposta.geturl()
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return "", url


def _texto(pagina):
    sem_codigo = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", pagina)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", sem_codigo)))


def _links(pagina, base):
    host = urlparse(base).netloc.lower().removeprefix("www.")
    internos = []
    for href in re.findall(r'href=["\']([^"\'#]+)', pagina, re.I):
        alvo = urljoin(base, html.unescape(href))
        partes = urlparse(alvo)
        if partes.scheme in ("http", "https") and partes.netloc.lower().removeprefix("www.") == host \
                and PAGINAS.search(partes.path) and alvo not in internos:
            internos.append(alvo)
    return internos


def ler(url, max_paginas=6):
    """Tudo o que o site publica. Cada achado guarda a pagina onde apareceu."""
    inicio = url if "//" in url else "https://" + url
    pagina, final = _baixar(inicio)
    if not pagina and inicio.startswith("https://"):
        pagina, final = _baixar("http://" + inicio[8:])
    achado = {"site": final if pagina else "", "abriu": bool(pagina), "titulo": "", "descricao": "",
              "cnpjs": [], "telefones": [], "whatsapp": [], "emails": [], "redes": {}, "sinais": [], "paginas": []}
    if not pagina:
        return achado
    titulo = re.search(r"(?is)<title[^>]*>(.*?)</title>", pagina)
    achado["titulo"] = _texto(titulo.group(1)).strip()[:150] if titulo else ""
    descricao = re.search(r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', pagina)
    achado["descricao"] = html.unescape(descricao.group(1)).strip()[:300] if descricao else ""
    fila = [(final, pagina)] + [(link, None) for link in _links(pagina, final)[:max_paginas]]
    vistos = set()
    for endereco, conteudo in fila:
        if endereco in vistos:
            continue
        vistos.add(endereco)
        if conteudo is None:
            conteudo, endereco = _baixar(endereco)
            if not conteudo:
                continue
        achado["paginas"].append(endereco)
        _extrair(conteudo, endereco, achado)
    # E-mail so' do dominio do site ou de provedor comum: o resto costuma ser do tema ou de quem fez o site.
    dominio = urlparse(achado["site"]).netloc.lower().removeprefix("www.")
    raiz = ".".join(dominio.split(".")[-3:]) if dominio.endswith(".br") else ".".join(dominio.split(".")[-2:])
    achado["emails"] = sorted(
        [m for m in achado["emails"] if _mesmo_dono(m["valor"], raiz) or PROVEDORES.search(m["valor"])],
        key=lambda m: (not _mesmo_dono(m["valor"], raiz), not re.match(r"(comercial|vendas|contato|atendimento)", m["valor"])))
    return achado


def _mesmo_dono(email, raiz_site):
    """contato@aveccampinas.com.br e' do site ecomaveccampinas.com.br: o nome de um contem o do outro."""
    dominio = email.split("@")[1]
    if dominio.endswith(raiz_site):
        return True
    nome_email, nome_site = dominio.split(".")[0], raiz_site.split(".")[0]
    return len(nome_email) >= 5 and len(nome_site) >= 5 and (nome_email in nome_site or nome_site in nome_email)


def _juntar(lista, valor, pagina, chave="valor"):
    if valor and all(item[chave] != valor for item in lista):
        lista.append({chave: valor, "pagina": pagina})


def _extrair(pagina, endereco, achado):
    texto = _texto(pagina)
    for bruto in CNPJ.findall(texto):
        if receita.valido(bruto):
            _juntar(achado["cnpjs"], receita.formatado(bruto), endereco)
    for numero in WHATSAPP.findall(pagina):
        if receita.telefone_valido(numero):
            _juntar(achado["whatsapp"], receita.telefone_formatado(numero), endereco)
    for href in re.findall(r'href=["\']tel:([^"\']+)', pagina, re.I):
        if receita.telefone_valido(href):
            _juntar(achado["telefones"], receita.telefone_formatado(href), endereco)
    for ddd, meio, fim in TELEFONE.findall(texto):
        numero = ddd + meio + fim
        if receita.telefone_valido(numero):
            _juntar(achado["telefones"], receita.telefone_formatado(numero), endereco)
    for email in re.findall(r'mailto:([^"\'?]+)', pagina, re.I) + EMAIL.findall(texto):
        email = unquote(html.unescape(email)).strip().lower()
        if EMAIL.fullmatch(email) and not IGNORAR_EMAIL.search(email):
            _juntar(achado["emails"], email, endereco)
    for rede, padrao in REDES.items():
        if rede not in achado["redes"]:
            for link in padrao.findall(pagina):
                if not re.search(r"/(sharer|share|plugins|tr|dialog|intent)(/|\?|$)", link, re.I):
                    achado["redes"][rede] = link.rstrip("/")
                    break
    for nome, padrao, detalhe in (
            ("loja", LOJA, "tem loja online (carrinho ou plataforma de e-commerce no site)"),
            ("pedido_whatsapp", PEDIDO_WHATSAPP, "o site convida a fazer pedido ou orçamento pelo WhatsApp"),
            ("representantes", REPRESENTANTE, "o site fala em representantes ou revendedores"),
            ("vagas", VAGAS, "o site tem página de vagas ou trabalhe conosco")):
        alvo = pagina if nome == "loja" else texto
        trecho = padrao.search(alvo)
        if trecho and all(s["sinal"] != nome for s in achado["sinais"]):
            achado["sinais"].append({"sinal": nome, "detalhe": detalhe, "trecho": trecho.group(0)[:80], "pagina": endereco})
    if achado["whatsapp"] and all(s["sinal"] != "whatsapp" for s in achado["sinais"]):
        achado["sinais"].append({"sinal": "whatsapp", "detalhe": "o site tem botão ou link de WhatsApp",
                                 "trecho": achado["whatsapp"][0]["valor"], "pagina": achado["whatsapp"][0]["pagina"]})
