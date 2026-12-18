"""Ingestão das sessões do Plenário e dos presentes em cada uma (ver ADR-010).

Grava os eventos do Plenário como a API os entrega, de todos os tipos e situações. Quais sessões
contam (deliberativas e encerradas) é decidido no dbt, onde ficam os testes das premissas. Aqui,
as deliberativas encerradas só escolhem os dias a consultar no serviço antigo, que é lento.
"""

from datetime import UTC, date, datetime
from pathlib import Path

import pyarrow as pa

from monitor.ingestion.camara.modelos import DeputadoApi, EventoApi
from monitor.ingestion.camara.servico_antigo import ingerir_frequencias
from monitor.ingestion.camara.votacoes import ID_PLENARIO
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.erros import IngestaoError
from monitor.ingestion.core.parquet import gravar_tabela
from monitor.periodos import limites_do_mes

TIPO_DELIBERATIVA = "Sessão Deliberativa"

ESQUEMA_SESSOES = pa.schema(
    [
        ("id", pa.int64()),
        ("data_hora_inicio", pa.timestamp("us")),
        ("data_hora_fim", pa.timestamp("us")),
        ("situacao", pa.string()),
        ("descricao_tipo", pa.string()),
        ("descricao", pa.string()),
        ("_carregado_em", pa.timestamp("us", tz="UTC")),
    ]
)

ESQUEMA_PRESENTES = pa.schema(
    [
        ("id_sessao", pa.int64()),
        ("id_deputado", pa.int64()),
        ("nome", pa.string()),
        ("sigla_partido", pa.string()),
        ("sigla_uf", pa.string()),
        ("_carregado_em", pa.timestamp("us", tz="UTC")),
    ]
)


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


def dias_a_consultar(sessoes: list[EventoApi]) -> list[date]:
    """Os dias com sessão deliberativa encerrada (ADR-010, seções 1 e 3), em ordem."""
    return sorted(
        {
            s.data_hora_inicio.date()
            for s in sessoes
            if s.descricao_tipo == TIPO_DELIBERATIVA and s.situacao.startswith("Encerrada")
        }
    )


def gravar_sessoes(sessoes: list[EventoApi], destino: Path) -> Path:
    """Grava os eventos do Plenário: uma linha por evento."""
    carregado_em = datetime.now(UTC)
    linhas = [{**s.model_dump(), "_carregado_em": carregado_em} for s in sessoes]
    return gravar_tabela(linhas, ESQUEMA_SESSOES, destino)


def gravar_presentes(presentes: dict[int, list[DeputadoApi]], destino: Path) -> Path:
    """Grava os presentes de todas as sessões: uma linha por sessão e deputado presente."""
    carregado_em = datetime.now(UTC)
    linhas = [
        {
            "id_sessao": id_sessao,
            "id_deputado": deputado.id,
            "nome": deputado.nome,
            "sigla_partido": deputado.sigla_partido,
            "sigla_uf": deputado.sigla_uf,
            "_carregado_em": carregado_em,
        }
        for id_sessao, deputados in presentes.items()
        for deputado in deputados
    ]
    return gravar_tabela(linhas, ESQUEMA_PRESENTES, destino)


def ingerir_presenca(
    cliente: ClienteApi, legado: ClienteApi, uf: str, mes: str, pasta: Path
) -> list[Path]:
    """Sessões e presentes do mês pela API v2; frequência dos dias com sessão pelo serviço
    antigo (ADR-010, seção 3)."""
    sessoes = buscar_sessoes(cliente, mes)
    presentes = buscar_presentes(cliente, sessoes)
    return [
        gravar_sessoes(sessoes, pasta / f"sessoes_{mes}.parquet"),
        gravar_presentes(presentes, pasta / f"presentes_{mes}.parquet"),
        ingerir_frequencias(legado, dias_a_consultar(sessoes), uf, mes, pasta),
    ]
