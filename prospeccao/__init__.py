"""Prospeccao de leads para o Odoo 19, rodando na sua maquina."""

from . import dados, leads
from .odoo import ErroOdoo, Odoo


def conectar():
    atual = dados.config()
    return Odoo(atual.get("url"), atual.get("chave"), atual.get("banco"),
                ao_descobrir_banco=dados.guardar_banco)


__all__ = ["ErroOdoo", "Odoo", "conectar", "dados", "leads"]
