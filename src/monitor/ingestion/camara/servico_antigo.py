"""Ingestão do serviço antigo da Câmara (SitCamaraWS): frequência por dia e matrículas.

O serviço antigo é o único que lista quem estava em exercício no dia e a justificativa das
ausências (ADR-010, seção 3). Responde em XML e é lento: quem escolhe os dias a consultar é
a ingestão da presença, só os dias com sessão deliberativa encerrada na API v2.
"""

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa

from monitor.ingestion.camara.modelos import MatriculaApi
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.parquet import gravar_tabela

URL_SERVICO_ANTIGO = "https://www.camara.leg.br/SitCamaraWS"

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


def texto_dos_filhos(elemento: ET.Element) -> dict[str, Any]:
    """Um elemento XML como dicionário: cada filho sem filhos vira tag -> texto."""
    return {filho.tag: filho.text or "" for filho in elemento if len(filho) == 0}


def buscar_matriculas(cliente: ClienteApi) -> list[MatriculaApi]:
    """Todos os deputados em exercício hoje, com a matrícula e o id da API v2."""
    raiz = cliente.get_xml("/Deputados.asmx/ObterDeputados")
    return [MatriculaApi.model_validate(texto_dos_filhos(d)) for d in raiz.iter("deputado")]


def gravar_matriculas(matriculas: list[MatriculaApi], destino: Path) -> Path:
    """Grava o mapa matrícula -> id: uma linha por deputado em exercício."""
    carregado_em = datetime.now(UTC)
    linhas = [{**m.model_dump(), "_carregado_em": carregado_em} for m in matriculas]
    return gravar_tabela(linhas, ESQUEMA_MATRICULAS, destino)


def ingerir_matriculas(cliente: ClienteApi, pasta: Path) -> Path:
    """Busca e grava o mapa matrícula -> id."""
    return gravar_matriculas(buscar_matriculas(cliente), pasta / "matriculas.parquet")
