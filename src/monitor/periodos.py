"""Meses de referência do pipeline (ver ADR-007, seção 4)."""

import calendar
from datetime import date


def meses_a_processar(hoje: date, quantidade: int = 3) -> list[str]:
    """Os últimos `quantidade` meses até o atual (AAAA-MM), do mais antigo ao mais novo."""
    ano, mes = hoje.year, hoje.month
    meses = []
    for _ in range(quantidade):
        meses.append(f"{ano:04d}-{mes:02d}")
        ano, mes = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
    return list(reversed(meses))


def limites_do_mes(mes: str) -> tuple[date, date]:
    """'2026-10' -> (date(2026, 10, 1), date(2026, 10, 31))."""
    ano, numero = (int(parte) for parte in mes.split("-"))
    ultimo_dia = calendar.monthrange(ano, numero)[1]
    return date(ano, numero, 1), date(ano, numero, ultimo_dia)


MESES_DE_DESPESA = 5


def janela_de_despesas(meses: list[str]) -> list[str]:
    """Os meses de despesa de uma execução: os 5 meses que terminam no último mês pedido.

    A janela é maior que a das outras métricas porque um mês de despesas só fecha 90 dias
    depois de terminar e precisa aparecer fechado no site (ADR-009, seções 2 e 4).
    Um único mês pedido (`--mes`) fica sozinho: quem pediu um mês quer só aquele.
    """
    if len(meses) <= 1:
        return meses
    ultimo = date.fromisoformat(f"{meses[-1]}-01")
    return meses_a_processar(ultimo, quantidade=MESES_DE_DESPESA)
