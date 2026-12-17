"""Ingestão das sessões do Plenário e dos presentes em cada uma (ver ADR-010).

Grava os eventos do Plenário como a API os entrega, de todos os tipos e situações. Quais sessões
contam (deliberativas e encerradas) é decidido no dbt, onde ficam os testes das premissas.
"""

from monitor.ingestion.camara.modelos import DeputadoApi, EventoApi
from monitor.ingestion.camara.votacoes import ID_PLENARIO
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.erros import IngestaoError
from monitor.periodos import limites_do_mes

TIPO_DELIBERATIVA = "Sessão Deliberativa"


def buscar_presentes(cliente: ClienteApi, sessoes: list[EventoApi]) -> dict[int, list[DeputadoApi]]:
    """Os presentes de cada sessão deliberativa. As outras não têm registro de presença."""
    return {
        sessao.id: [
            DeputadoApi.model_validate(item)
            for item in cliente.get_json(f"/eventos/{sessao.id}/deputados")["dados"]
        ]
        for sessao in sessoes
        if sessao.descricao_tipo == TIPO_DELIBERATIVA
    }


def buscar_sessoes(cliente: ClienteApi, mes: str) -> list[EventoApi]:
    """Eventos do Plenário iniciados no mês. Falha se vierem eventos de outras datas."""
    inicio, fim = limites_do_mes(mes)
    params = {
        "idOrgao": ID_PLENARIO,
        "dataInicio": inicio.isoformat(),
        "dataFim": fim.isoformat(),
        "ordem": "ASC",
        "ordenarPor": "dataHoraInicio",
        "itens": 100,
    }
    sessoes = [EventoApi.model_validate(item) for item in cliente.paginar("/eventos", params)]
    fora_do_mes = [s.id for s in sessoes if not inicio <= s.data_hora_inicio.date() <= fim]
    if fora_do_mes:
        raise IngestaoError(
            f"Pedido para {mes}, mas vieram eventos de outras datas: {fora_do_mes}."
        )
    return sessoes
