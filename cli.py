"""Comandos que a rotina diaria (Claude) usa. Ver ROTINA.md.

  python cli.py perfis                          -> perfis ativos + empresas ja' no Odoo (JSON)
  python cli.py descobrir <perfil_id>           -> busca no Google por localizacao e ja' confere site e Receita
  python cli.py site <endereco>                 -> CNPJ, contatos, redes e sinais publicados no site
  python cli.py cnpj <numero> [perfil_id]       -> cadastro na Receita e se passa no perfil
  python cli.py conferir <perfil_id> <arquivo>  -> confere o arquivo sem criar nada
  python cli.py enviar <perfil_id> <arquivo>    -> confere e cria as oportunidades
  python cli.py testar                          -> confere a conexao com o Odoo
"""

import json
import os
import sys

from prospeccao import ErroOdoo, conectar, dados, descobrir, leads, mapa, receita
from prospeccao import site as leitor_site


def saida(valor):
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(valor, ensure_ascii=False, indent=2))


def _perfil(perfil_id):
    perfil = dados.perfil(perfil_id)
    if not perfil:
        raise SystemExit(f"Perfil {perfil_id} não existe.")
    return perfil


def _empresas(arquivo):
    with open(arquivo, encoding="utf-8") as aberto:
        empresas = json.load(aberto)
    if isinstance(empresas, dict):
        empresas = empresas.get("leads") or empresas.get("empresas") or []
    return empresas


def cnpj(numero, perfil_id=None):
    """Nao precisa do Odoo: so' a Receita."""
    if not receita.valido(numero):
        return {"cnpj": numero, "valido": False, "motivo": "dígito verificador errado: CNPJ digitado errado ou inventado"}
    try:
        cadastro = receita.consultar(numero)
    except receita.SemResposta:
        return {"cnpj": numero, "valido": True, "motivo": "a Receita não respondeu agora: tente de novo em 1 minuto"}
    if cadastro is None:
        return {"cnpj": receita.formatado(numero), "valido": True, "existe": False, "motivo": "não existe na Receita"}
    return receita.resumo(cadastro, _perfil(perfil_id) if perfil_id else None) | {"valido": True, "existe": True}


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    if argv[0] == "cnpj" and len(argv) in (2, 3):
        return saida(cnpj(*argv[1:]))
    if argv[0] == "site" and len(argv) == 2:
        return saida(leitor_site.ler(argv[1]))
    try:
        odoo = conectar()
        if argv[0] == "testar":
            saida(odoo.testar())
        elif argv[0] == "perfis":
            conhecido = leads.conhecidas(odoo)
            ativos = [p for p in dados.perfis() if p.get("ativo")]
            for p in ativos:
                p["sinais_texto"] = [leads.SINAIS.get(s, s) for s in p.get("sinais", [])]
                p["trazer_texto"] = [leads.TRAZER.get(t, t) for t in p.get("trazer", [])]
                p["portes_texto"] = [leads.PORTES.get(t, t) for t in p.get("portes", [])]
            saida({"perfis": ativos, "nomes_conhecidos": sorted(n.split("|")[0] for n in conhecido["nomes"])[:3000],
                   "sites_conhecidos": sorted(conhecido["sites"])[:3000]})
        elif argv[0] == "descobrir" and len(argv) == 2:
            perfil = _perfil(argv[1])
            try:
                resultado = descobrir.candidatas(odoo, perfil)
            except mapa.ErroMapa as erro:
                raise SystemExit(f"ERRO: {erro}")
            os.makedirs(dados.SAIDA, exist_ok=True)
            arquivo = os.path.join(dados.SAIDA, f"{resultado['data']}-{perfil['id']}-candidatas.json")
            with open(arquivo, "w", encoding="utf-8") as aberto:
                json.dump(resultado, aberto, ensure_ascii=False, indent=1)
            prontas = [c for c in resultado["candidatas"] if c["pronta"]]
            saida({"arquivo": arquivo, "prontas": len(prontas), "sem_cnpj_no_site": len(resultado["candidatas"]) - len(prontas),
                   "descartadas": len(resultado["descartadas"]), "candidatas": resultado["candidatas"]})
        elif argv[0] in ("conferir", "enviar") and len(argv) == 3:
            perfil = _perfil(argv[1])
            resultado = leads.enviar(odoo, perfil, _empresas(argv[2]), simular=argv[0] == "conferir")
            if argv[0] == "enviar":
                dados.registrar_execucao(perfil, resultado, argv[2])
            saida(resultado)
        else:
            raise SystemExit(__doc__)
    except ErroOdoo as erro:
        if len(argv) >= 2 and argv[0] == "enviar" and dados.perfil(argv[1]):
            dados.registrar_execucao(dados.perfil(argv[1]), {"erro": str(erro)}, argv[2] if len(argv) > 2 else "")
        raise SystemExit(f"ERRO: {erro}")


if __name__ == "__main__":
    main(sys.argv[1:])
