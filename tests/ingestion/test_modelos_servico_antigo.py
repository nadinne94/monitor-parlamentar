from datetime import datetime

import pytest
from pydantic import ValidationError

from monitor.ingestion.camara.modelos import FrequenciaDiaApi, MatriculaApi


@pytest.fixture
def item_matricula():
    """Um <deputado> real de ObterDeputados, já como dicionário de texto."""
    return {
        "ideCadastro": "73808",
        "condicao": "Titular",
        "matricula": "213",
        "nomeParlamentar": "Sérgio Brito",
        "uf": "BA",
        "partido": "PSD",
    }


@pytest.fixture
def item_frequencia():
    """Um <parlamentar> real de ListarPresencasDia (15/12/2026), já como dicionário de texto."""
    return {
        "carteiraParlamentar": "221",
        "nomeParlamentar": "Aécio Neves-PSDB/MG",
        "siglaPartido": "PSDB      ",
        "siglaUF": "MG",
        "descricaoFrequenciaDia": "Presença",
        "justificativa": "\n      ",
        "presencaExterna": "0",
        "sessoesDia": [
            {
                "inicio": "15/12/2026 09:00:00",
                "descricao": "EXTRAORDINÁRIA Nº 210 - 15/12/2026",
                "frequencia": "Presença",
            }
        ],
    }


def test_converte_matricula(item_matricula):
    matricula = MatriculaApi.model_validate(item_matricula)

    assert matricula.matricula == 213
    assert matricula.id_deputado == 73808
    assert matricula.sigla_uf == "BA"


def test_converte_frequencia_do_dia(item_frequencia):
    frequencia = FrequenciaDiaApi.model_validate(item_frequencia)

    assert frequencia.matricula == 221
    assert frequencia.sigla_partido == "PSDB"
    assert frequencia.frequencia_dia == "Presença"
    assert frequencia.justificativa is None
    assert frequencia.presenca_externa == 0
    assert frequencia.sessoes[0].inicio == datetime(2026, 12, 15, 9, 0)
    assert frequencia.sessoes[0].frequencia == "Presença"


def test_guarda_a_justificativa(item_frequencia):
    item_frequencia["descricaoFrequenciaDia"] = "Ausência justificada"
    item_frequencia["justificativa"] = "Missão Autorizada"
    item_frequencia["sessoesDia"][0]["frequencia"] = "Ausência"

    frequencia = FrequenciaDiaApi.model_validate(item_frequencia)

    assert frequencia.justificativa == "Missão Autorizada"


def test_rejeita_deputado_sem_sessao_no_dia(item_frequencia):
    item_frequencia["sessoesDia"] = []

    with pytest.raises(ValidationError):
        FrequenciaDiaApi.model_validate(item_frequencia)


def test_rejeita_data_fora_do_formato_brasileiro(item_frequencia):
    item_frequencia["sessoesDia"][0]["inicio"] = "2026-12-15T09:00"

    with pytest.raises(ValidationError):
        FrequenciaDiaApi.model_validate(item_frequencia)
