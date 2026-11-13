"""Comandos que a rotina diaria (Claude) usa. Ver ROTINA.md.

  python cli.py perfis                         -> perfis ativos + empresas ja' no Odoo (JSON)
  python cli.py enviar <perfil_id> <arquivo>   -> cria as oportunidades do arquivo JSON
  python cli.py testar                         -> confere a conexao com o Odoo
"""

import json
import sys

from prospeccao import ErroOdoo, conectar, dados, leads


def saida(valor):
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(valor, ensure_ascii=False, indent=2))


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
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
        elif argv[0] == "enviar" and len(argv) == 3:
            perfil = dados.perfil(argv[1])
            if not perfil:
                raise SystemExit(f"Perfil {argv[1]} não existe.")
            with open(argv[2], encoding="utf-8") as arquivo:
                empresas = json.load(arquivo)
            if isinstance(empresas, dict):
                empresas = empresas.get("leads") or empresas.get("empresas") or []
            resultado = leads.enviar(odoo, perfil, empresas)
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
