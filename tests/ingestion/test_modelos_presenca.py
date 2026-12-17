from datetime import datetime

import pytest
from pydantic import ValidationError

from monitor.ingestion.camara.modelos import EventoApi


@pytest.fixture
def item_evento():
    """Um item real da lista de eventos do Plenário (ver docs/spikes/s1-presenca.md)."""
    return {
        "id": 82955,
        "uri": "https://dadosabertos.camara.leg.br/api/v2/eventos/82955",
        "dataHoraInicio": "2026-09-02T11:23",
        "dataHoraFim": "2026-09-02T12:07",
        "situacao": "Encerrada",
        "descricaoTipo": "Sessão Deliberativa",
        "descricao": "Sessão Deliberativa Extraordinária Semipresencial (AM nº 123/2020)",
        "localExterno": None,
        "orgaos": [{"id": 180, "sigla": "PLEN"}],
        "urlRegistro": "https://www.youtube.com/watch?v=jMn5XGelQ-Y",
    }


def test_converte_item_da_lista(item_evento):
    evento = EventoApi.model_validate(item_evento)

    assert evento.id == 82955
    assert evento.data_hora_inicio == datetime(2026, 9, 2, 11, 23)
    assert evento.data_hora_fim == datetime(2026, 9, 2, 12, 7)
    assert evento.situacao == "Encerrada"
    assert evento.descricao_tipo == "Sessão Deliberativa"


def test_sessao_sem_fim(item_evento):
    item_evento["dataHoraFim"] = None
    item_evento["situacao"] = "Em Andamento"

    assert EventoApi.model_validate(item_evento).data_hora_fim is None


def test_situacao_sem_espacos_nas_pontas(item_evento):
    item_evento["situacao"] = "Encerrada (Final)   "

    assert EventoApi.model_validate(item_evento).situacao == "Encerrada (Final)"


@pytest.mark.parametrize("campo", ["situacao", "descricaoTipo"])
def test_rejeita_situacao_ou_tipo_vazio(item_evento, campo):
    item_evento[campo] = ""

    with pytest.raises(ValidationError):
        EventoApi.model_validate(item_evento)
