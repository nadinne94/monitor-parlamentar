"""Registro das ingestões disponíveis, por nome de fonte do sources.yaml (ver ADR-003)."""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from monitor.ingestion.camara.deputados import URL_API_CAMARA, ingerir_deputados
from monitor.ingestion.camara.despesas import ingerir_despesas
from monitor.ingestion.camara.presenca import ingerir_presenca
from monitor.ingestion.camara.proposicoes import ingerir_proposicoes
from monitor.ingestion.camara.servico_antigo import URL_SERVICO_ANTIGO, ingerir_matriculas
from monitor.ingestion.camara.votacoes import ingerir_votacoes
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.erros import ConfiguracaoError
from monitor.periodos import janela_de_despesas

Ingestor = Callable[[Mapping[str, Any], Path, list[str]], list[Path]]


def ingerir_camara_api(
    parametros: Mapping[str, Any], dir_bruto: Path, meses: list[str]
) -> list[Path]:
    uf = parametros.get("uf")
    if not uf:
        raise ConfiguracaoError("A fonte camara_api precisa do parâmetro 'uf' no sources.yaml.")
    pasta = dir_bruto / "camara_api"
    arquivos = [ingerir_deputados(uf, pasta / "deputados.parquet")]
    # O serviço antigo passa dos 30 s às vezes: o limite por tentativa é o dobro do da API v2.
    with (
        ClienteApi(URL_API_CAMARA) as cliente,
        ClienteApi(URL_SERVICO_ANTIGO, timeout=60) as legado,
    ):
        arquivos.append(ingerir_matriculas(legado, pasta))
        for mes in meses:
            arquivos.extend(ingerir_proposicoes(cliente, uf, mes, pasta))
            arquivos.extend(ingerir_votacoes(cliente, mes, pasta))
            arquivos.extend(ingerir_presenca(cliente, legado, uf, mes, pasta))
        for mes in janela_de_despesas(meses):
            arquivos.extend(ingerir_despesas(cliente, uf, mes, pasta))
    return arquivos


INGESTORES: dict[str, Ingestor] = {"camara_api": ingerir_camara_api}

# Tabelas que cada fonte grava, para recuperar a última coleta guardada (ADR-006).
# As fixas têm um arquivo só; as mensais, um arquivo por mês (ex.: proposicoes_2026-10).
TABELAS_FIXAS: dict[str, list[str]] = {"camara_api": ["deputados", "matriculas"]}
TABELAS_MENSAIS: dict[str, list[str]] = {
    "camara_api": [
        "proposicoes",
        "autores",
        "votacoes",
        "votos",
        "afetadas",
        "sessoes",
        "presentes",
        "frequencias",
    ]
}
# Tabelas mensais com a janela própria das despesas (ADR-009, seção 2).
TABELAS_DE_DESPESA: dict[str, list[str]] = {"camara_api": ["despesas"]}


def tabelas_da_fonte(fonte: str, meses: list[str]) -> list[str]:
    """Os nomes das tabelas que a fonte grava para os meses dados, na ordem da ingestão."""
    mensais = [f"{tabela}_{mes}" for mes in meses for tabela in TABELAS_MENSAIS.get(fonte, [])]
    despesas = [
        f"{tabela}_{mes}"
        for mes in janela_de_despesas(meses)
        for tabela in TABELAS_DE_DESPESA.get(fonte, [])
    ]
    return TABELAS_FIXAS[fonte] + mensais + despesas
