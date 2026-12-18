"""Ingestão do serviço antigo da Câmara (SitCamaraWS): frequência por dia e matrículas.

O serviço antigo é o único que lista quem estava em exercício no dia e a justificativa das
ausências (ADR-010, seção 3). Responde em XML e é lento: quem escolhe os dias a consultar é
a ingestão da presença, só os dias com sessão deliberativa encerrada na API v2.
"""

import logging
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa

from monitor.ingestion.camara.modelos import FrequenciaDiaApi, MatriculaApi
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.parquet import gravar_tabela

URL_SERVICO_ANTIGO = "https://www.camara.leg.br/SitCamaraWS"

log = logging.getLogger(__name__)

ESQUEMA_MATRICULAS = pa.schema(
    [
        ("matricula", pa.int64()),
        ("id_deputado", pa.int64()),
        ("nome", pa.string()),
        ("sigla_uf", pa.string()),
        ("condicao", pa.string()),
        ("_carregado_em", pa.timestamp("us", tz="UTC")),
    ]
)

ESQUEMA_FREQUENCIAS = pa.schema(
    [
        ("data", pa.date32()),
        ("matricula", pa.int64()),
        ("nome", pa.string()),
        ("sigla_partido", pa.string()),
        ("sigla_uf", pa.string()),
        ("frequencia_dia", pa.string()),
        ("justificativa", pa.string()),
        ("presenca_externa", pa.int64()),
        ("inicio_sessao", pa.timestamp("us")),
        ("descricao_sessao", pa.string()),
        ("frequencia_sessao", pa.string()),
        ("_carregado_em", pa.timestamp("us", tz="UTC")),
    ]
)


def texto_dos_filhos(elemento: ET.Element) -> dict[str, Any]:
    """Um elemento XML como dicionário: cada filho sem filhos vira tag -> texto."""
    return {filho.tag: filho.text or "" for filho in elemento if len(filho) == 0}


def buscar_matriculas(cliente: ClienteApi) -> list[MatriculaApi]:
    """Todos os deputados em exercício hoje, com a matrícula e o id da API v2."""
    raiz = cliente.get_xml("/Deputados.asmx/ObterDeputados")
    return [MatriculaApi.model_validate(texto_dos_filhos(d)) for d in raiz.iter("deputado")]


def buscar_frequencias_do_dia(cliente: ClienteApi, dia: date, uf: str) -> list[FrequenciaDiaApi]:
    """A frequência de cada deputado da UF no dia. Lista vazia se o dia ainda não saiu."""
    params = {
        "data": dia.strftime("%d/%m/%Y"),
        "numMatriculaParlamentar": "",
        "siglaPartido": "",
        "siglaUF": uf,
    }
    raiz = cliente.get_xml("/sessoesreunioes.asmx/ListarPresencasDia", params)
    return [
        FrequenciaDiaApi.model_validate(
            texto_dos_filhos(p) | {"sessoesDia": [texto_dos_filhos(s) for s in p.iter("sessaoDia")]}
        )
        for p in raiz.iter("parlamentar")
    ]


def gravar_matriculas(matriculas: list[MatriculaApi], destino: Path) -> Path:
    """Grava o mapa matrícula -> id: uma linha por deputado em exercício."""
    carregado_em = datetime.now(UTC)
    linhas = [{**m.model_dump(), "_carregado_em": carregado_em} for m in matriculas]
    return gravar_tabela(linhas, ESQUEMA_MATRICULAS, destino)


def gravar_frequencias(frequencias: dict[date, list[FrequenciaDiaApi]], destino: Path) -> Path:
    """Grava a frequência: uma linha por dia, deputado e sessão do dia."""
    carregado_em = datetime.now(UTC)
    linhas = [
        {
            "data": dia,
            **f.model_dump(exclude={"sessoes"}),
            "inicio_sessao": s.inicio,
            "descricao_sessao": s.descricao,
            "frequencia_sessao": s.frequencia,
            "_carregado_em": carregado_em,
        }
        for dia, registros in frequencias.items()
        for f in registros
        for s in f.sessoes
    ]
    return gravar_tabela(linhas, ESQUEMA_FREQUENCIAS, destino)


def ingerir_matriculas(cliente: ClienteApi, pasta: Path) -> Path:
    """Busca e grava o mapa matrícula -> id."""
    return gravar_matriculas(buscar_matriculas(cliente), pasta / "matriculas.parquet")


def ingerir_frequencias(
    cliente: ClienteApi, dias: list[date], uf: str, mes: str, pasta: Path
) -> Path:
    """Busca a frequência de cada dia pedido. Um dia ainda não publicado fica de fora, com um
    aviso, e entra na execução seguinte (ADR-010, seção 5)."""
    frequencias = {}
    for dia in dias:
        registros = buscar_frequencias_do_dia(cliente, dia, uf)
        if registros:
            frequencias[dia] = registros
        else:
            log.warning("%s: dia com sessão encerrada ainda sem registro no serviço antigo", dia)
    return gravar_frequencias(frequencias, pasta / f"frequencias_{mes}.parquet")
