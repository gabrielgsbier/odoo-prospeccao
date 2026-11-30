"""O que fica guardado na maquina: conexao, perfis e o historico das execucoes.

Tudo em `dados/` (fora do Git): `config.json`, `perfis.json` e
`execucoes.jsonl` (uma linha por envio da rotina).
"""

import json
import os
import uuid
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "dados")
SAIDA = os.path.join(RAIZ, "saida")


def _caminho(nome):
    os.makedirs(PASTA, exist_ok=True)
    return os.path.join(PASTA, nome)


def _ler(nome, padrao):
    try:
        with open(_caminho(nome), encoding="utf-8") as arquivo:
            return json.load(arquivo)
    except (OSError, ValueError):
        return padrao


def _gravar(nome, valor):
    temporario = _caminho(nome + ".tmp")
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(valor, arquivo, ensure_ascii=False, indent=2)
    os.replace(temporario, _caminho(nome))


# ------------------------------------------------------------------ conexao

def config():
    return _ler("config.json", {"url": "", "banco": "", "chave": ""})


def salvar_config(url, chave, google=None):
    atual = config()
    url = (url or "").strip().rstrip("/")
    if url != atual.get("url"):
        atual["banco"] = ""  # endereco novo: a base e' descoberta de novo, se precisar
    atual["url"] = url
    if chave:  # vazio na tela = manter a chave guardada
        atual["chave"] = chave.strip()
    if google == "-":  # apagar a chave do Google
        atual["google_chave"] = ""
    elif google:
        atual["google_chave"] = google.strip()
    _gravar("config.json", atual)
    return atual


def config_publica():
    """Para a tela: a chave nunca volta inteira, so' o final."""
    atual = config()
    chave = atual.get("chave") or ""
    google = atual.get("google_chave") or ""
    return {"url": atual.get("url", ""),
            "chave_final": chave[-4:] if chave else "", "tem_chave": bool(chave),
            "google_final": google[-4:] if google else "", "tem_google": bool(google)}


def guardar_banco(nome):
    """A base que o app descobriu sozinho (servidor com varias bases)."""
    atual = config()
    atual["banco"] = nome
    _gravar("config.json", atual)


# ------------------------------------------------------------------ perfis

PADRAO_PERFIL = {
    "nome": "", "ativo": True, "segmento": "", "cidade": "", "oferta": "", "cliente_ideal": "",
    "tipo": "opportunity", "portes": ["micro", "pequena"], "sinais": [], "sinais_extra": "",
    "trazer": ["telefone", "email", "site"], "quantidade": 5, "vendedor_id": None, "vendedor_nome": "",
    "marcador": "IA-Prospecção", "exigir_cnpj": True, "cnaes": "",
    "local": "", "raio_km": 15, "termos": "",
    "diferenciais": "",
}


def perfis():
    return [dict(PADRAO_PERFIL, **p) for p in _ler("perfis.json", [])]


def perfil(perfil_id):
    return next((p for p in perfis() if p["id"] == perfil_id), None)


def salvar_perfil(dado):
    lista = perfis()
    dado = {chave: dado.get(chave, valor) for chave, valor in PADRAO_PERFIL.items()} | {"id": dado.get("id")}
    dado["quantidade"] = max(1, min(int(dado.get("quantidade") or 5), 50))
    dado["exigir_cnpj"] = bool(dado.get("exigir_cnpj"))
    dado["raio_km"] = max(1, min(int(dado.get("raio_km") or 15), 50))
    dado["portes"] = ["media" if p == "grande" else p for p in dado.get("portes") or []]
    if not dado["id"]:
        dado["id"] = uuid.uuid4().hex[:8]
        lista.append(dado)
    else:
        lista = [dado if p["id"] == dado["id"] else p for p in lista]
    _gravar("perfis.json", lista)
    return dado


def apagar_perfil(perfil_id):
    _gravar("perfis.json", [p for p in perfis() if p["id"] != perfil_id])


# ------------------------------------------------------------------ execucoes

def registrar_execucao(perfil_dado, resultado, arquivo=""):
    linha = {
        "quando": datetime.now().isoformat(timespec="seconds"),
        "perfil_id": perfil_dado["id"], "perfil": perfil_dado["nome"],
        "criados": resultado.get("criados", []), "pulados": resultado.get("pulados", []),
        "erro": resultado.get("erro", ""), "arquivo": arquivo,
    }
    with open(_caminho("execucoes.jsonl"), "a", encoding="utf-8") as saida:
        saida.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return linha


def execucoes(limite=60):
    try:
        with open(_caminho("execucoes.jsonl"), encoding="utf-8") as arquivo:
            linhas = [json.loads(l) for l in arquivo if l.strip()]
    except OSError:
        linhas = []
    return list(reversed(linhas))[:limite]
