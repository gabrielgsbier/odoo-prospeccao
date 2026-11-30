"""A tela local: abre no navegador em http://127.0.0.1:8765 (so' na sua maquina).

Iniciar.bat roda este arquivo. Sem dependencias: so' Python 3.
"""

import json
import os
import socket
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from prospeccao import ErroOdoo, conectar, dados, leads

RAIZ = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(RAIZ, "web")
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}

PROMPT_ROTINA = (
    "Você é a rotina diária de prospecção. Abra o arquivo {raiz}\\ROTINA.md e siga as instruções dele "
    "do começo ao fim, sozinho, sem perguntar nada (ninguém está acompanhando). Nunca invente telefone, "
    "e-mail, site ou nome. Não envie mensagem a nenhuma empresa: você só prepara. Termine com o resumo "
    "curto pedido no ROTINA.md."
)


def estado():
    return {
        "config": dados.config_publica(),
        "perfis": dados.perfis(),
        "opcoes": {"sinais": leads.SINAIS, "trazer": leads.TRAZER, "portes": leads.PORTES},
        "rotina": {"prompt": PROMPT_ROTINA.format(raiz=RAIZ), "pasta": RAIZ},
    }


class Tela(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, valor, status=200):
        corpo = json.dumps(valor, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _corpo(self):
        tamanho = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(tamanho) or b"{}")

    def _arquivo(self, caminho):
        caminho = os.path.normpath(os.path.join(WEB, caminho.lstrip("/") or "index.html"))
        if not caminho.startswith(WEB) or not os.path.isfile(caminho):
            self.send_error(404)
            return
        with open(caminho, "rb") as arquivo:
            corpo = arquivo.read()
        self.send_response(200)
        self.send_header("Content-Type", TIPOS.get(os.path.splitext(caminho)[1], "application/octet-stream"))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _odoo(self, funcao):
        try:
            self._json(funcao(conectar()))
        except ErroOdoo as erro:
            self._json({"erro": str(erro)}, 400)

    def do_GET(self):
        caminho = urlparse(self.path).path
        if caminho == "/api/estado":
            return self._json(estado())
        if caminho == "/api/vendedores":
            return self._odoo(lambda odoo: odoo.vendedores())
        if caminho == "/api/resultados":
            marcadores = {p["marcador"] for p in dados.perfis() if p.get("marcador")}

            def resultados(odoo):
                return {"execucoes": dados.execucoes(), "recentes": leads.recentes(odoo, marcadores)}

            if not dados.config().get("chave"):
                return self._json({"execucoes": dados.execucoes(), "recentes": []})
            return self._odoo(resultados)
        return self._arquivo("index.html" if caminho == "/" else caminho)

    def do_POST(self):
        caminho = urlparse(self.path).path
        corpo = self._corpo()
        if caminho == "/api/config":
            dados.salvar_config(corpo.get("url"), corpo.get("chave"), corpo.get("google"))
            return self._odoo(lambda odoo: dict(odoo.testar(), config=dados.config_publica()))
        if caminho == "/api/testar":
            return self._odoo(lambda odoo: odoo.testar())
        if caminho == "/api/perfis":
            return self._json(dados.salvar_perfil(corpo))
        self.send_error(404)

    def do_DELETE(self):
        caminho = urlparse(self.path).path
        if caminho.startswith("/api/perfis/"):
            dados.apagar_perfil(caminho.rsplit("/", 1)[1])
            return self._json({"ok": True})
        self.send_error(404)


def porta_livre(inicio=8765):
    for porta in range(inicio, inicio + 20):
        with socket.socket() as teste:
            if teste.connect_ex(("127.0.0.1", porta)) != 0:
                return porta
    raise SystemExit("Nenhuma porta livre entre 8765 e 8784.")


def main():
    porta = porta_livre()
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Tela)
    endereco = f"http://127.0.0.1:{porta}"
    print(f"Prospeccao aberta em {endereco}  (feche esta janela para parar)", flush=True)
    if "--sem-navegador" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(endereco)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
