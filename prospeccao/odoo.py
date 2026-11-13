"""Cliente da API aberta do Odoo 19 (JSON-2), so' com a biblioteca padrao.

Cada chamada e' `POST <base>/json/2/<modelo>/<metodo>` com a chave de API
no cabecalho `Authorization: Bearer ...`. A documentacao de cada base fica em
`<base>/doc`. Nada e' customizado no Odoo: so' modelos e metodos nativos.
"""

import json
import urllib.error
import urllib.request
from urllib.parse import urlparse


class ErroOdoo(Exception):
    def __init__(self, mensagem, codigo=None):
        super().__init__(mensagem)
        self.codigo = codigo


class Odoo:
    def __init__(self, url, chave, banco="", ao_descobrir_banco=None):
        if not url or not chave:
            raise ErroOdoo("Preencha o endereço da base e a chave de API na tela Conexão.")
        self.url = url.rstrip("/")
        partes = urlparse(self.url)
        self.alvo = self.url
        self.host = None
        # O Windows nao resolve `*.localhost` (base local de teste): fala com
        # 127.0.0.1 e diz qual base pelo cabecalho Host, como o navegador faz.
        if (partes.hostname or "").endswith(".localhost"):
            porta = f":{partes.port}" if partes.port else ""
            self.alvo = f"{partes.scheme}://127.0.0.1{porta}"
            self.host = partes.netloc
        self.chave = chave.strip()
        # SO' URL E CHAVE. A base certa e' a do endereco (cada base no seu
        # subdominio, como no Odoo.sh e no Odoo Online). Servidor com varias bases
        # que nao separa por endereco responde 404: ai' o app descobre sozinho
        # qual base aceita esta chave e guarda (`ao_descobrir_banco`).
        self.banco = (banco or "").strip()
        self.ao_descobrir_banco = ao_descobrir_banco

    def _pedir(self, caminho, corpo=None, metodo="POST"):
        cabecalhos = {"Content-Type": "application/json", "Authorization": f"Bearer {self.chave}"}
        if self.host:
            cabecalhos["Host"] = self.host
        if self.banco:
            cabecalhos["X-Odoo-Database"] = self.banco
        dados = json.dumps(corpo).encode() if corpo is not None else None
        pedido = urllib.request.Request(self.alvo + caminho, data=dados, headers=cabecalhos, method=metodo)
        try:
            with urllib.request.urlopen(pedido, timeout=60) as resposta:
                texto = resposta.read().decode()
        except urllib.error.HTTPError as erro:
            texto = erro.read().decode(errors="replace")
            try:
                mensagem = json.loads(texto).get("message") or texto[:200]
            except ValueError:
                mensagem = {
                    401: "Chave de API recusada. Gere uma nova no Odoo (Preferências, Segurança).",
                    404: "Endereço não encontrado. Confira a URL da base.",
                }.get(erro.code, f"O Odoo respondeu {erro.code}.")
            if "apikey" in mensagem.lower() or erro.code == 401:
                mensagem = "Chave de API recusada. Gere uma nova no Odoo (Preferências, Segurança da conta)."
            raise ErroOdoo(mensagem, erro.code) from None
        except urllib.error.URLError as erro:
            raise ErroOdoo(f"Não consegui falar com {self.url} ({erro.reason}).") from None
        return json.loads(texto) if texto else None

    def chamar(self, modelo, metodo, **parametros):
        parametros.setdefault("context", {"lang": "pt_BR"})
        try:
            return self._pedir(f"/json/2/{modelo}/{metodo}", parametros)
        except ErroOdoo as erro:
            if erro.codigo != 404 or self.banco or not self._descobrir_banco():
                raise
            return self._pedir(f"/json/2/{modelo}/{metodo}", parametros)

    def _descobrir_banco(self):
        """Servidor com varias bases: acha a que aceita esta chave. True se achou."""
        try:
            lista = (self._pedir("/web/database/list", {"jsonrpc": "2.0", "params": {}}) or {}).get("result") or []
        except ErroOdoo:
            lista = []
        for nome in lista:
            self.banco = nome
            try:
                self._pedir("/json/2/res.users/context_get", {})
            except ErroOdoo:
                continue
            if self.ao_descobrir_banco:
                self.ao_descobrir_banco(nome)
            return True
        self.banco = ""
        if not lista:
            raise ErroOdoo("Este servidor tem várias bases e não informa a lista. Use o endereço próprio da "
                           "sua base (o que você abre no navegador para entrar).", 404)
        raise ErroOdoo("Nenhuma base deste servidor aceitou a chave. Confira a chave e o endereço.", 404)

    def link(self, modelo, registro):
        return f"{self.url}/odoo/{'crm' if modelo == 'crm.lead' else modelo}/{registro}"

    # ------------------------------------------------------------- conferencia

    def testar(self):
        """Confere chave, CRM instalado e permissao de criar oportunidade."""
        resultado = {"ok": False, "passos": []}

        def passo(nome, ok, detalhe=""):
            resultado["passos"].append({"nome": nome, "ok": ok, "detalhe": detalhe})
            return ok

        try:
            versao = self._pedir("/web/webclient/version_info", {"jsonrpc": "2.0", "params": {}})
            serie = (versao or {}).get("result", {}).get("server_serie", "")
            passo("Base respondeu", True, f"Odoo {serie}" if serie else "")
        except ErroOdoo as erro:
            passo("Base respondeu", False, str(erro))
            return resultado
        try:
            total = self.chamar("crm.lead", "search_count", domain=[])
            passo("Chave de API aceita e CRM instalado", True, f"{total} oportunidades na base")
        except ErroOdoo as erro:
            passo("Chave de API aceita e CRM instalado", False, str(erro))
            return resultado
        # `has_access` e' o publico; o `check_access` o Odoo 19 nao deixa chamar de fora.
        try:
            pode = self.chamar("crm.lead", "has_access", ids=[], operation="create")
        except ErroOdoo as erro:
            passo("Permissão para criar oportunidades", False, str(erro))
            return resultado
        if not passo("Permissão para criar oportunidades", bool(pode),
                     "" if pode else "Este usuário não pode criar oportunidades: dê acesso de Vendas a ele."):
            return resultado
        resultado["ok"] = True
        return resultado

    def vendedores(self):
        return self.chamar("res.users", "search_read", domain=[["share", "=", False]],
                           fields=["id", "name"], order="name")
