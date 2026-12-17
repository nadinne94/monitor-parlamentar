import httpx
import pytest

from monitor.ingestion.camara.deputados import URL_API_CAMARA
from monitor.ingestion.camara.modelos import EventoApi
from monitor.ingestion.camara.presenca import buscar_presentes, buscar_sessoes
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.erros import IngestaoError


def evento(id_, inicio="2026-10-13T15:00", tipo="Sessão Deliberativa", situacao="Encerrada"):
    return {
        "id": id_,
        "dataHoraInicio": inicio,
        "dataHoraFim": None,
        "situacao": situacao,
        "descricaoTipo": tipo,
        "descricao": f"Evento {id_}",
    }


def presente(id_deputado, uf="MG"):
    return {
        "id": id_deputado,
        "nome": f"Dep {id_deputado}",
        "siglaPartido": "PT",
        "siglaUf": uf,
        "idLegislatura": 57,
    }


def cliente_falso(rotas, recebidas=None):
    """Cliente que responde a cada caminho com os dados da rota correspondente (ou 404)."""

    def handler(request):
        if recebidas is not None:
            recebidas.append(request)
        caminho = request.url.path.removeprefix("/api/v2")
        if caminho not in rotas:
            return httpx.Response(404)
        return httpx.Response(200, json={"dados": rotas[caminho], "links": []})

    return ClienteApi(URL_API_CAMARA, transport=httpx.MockTransport(handler), espera_inicial=0)


def test_buscar_sessoes_do_plenario_no_mes():
    recebidas = []

    with cliente_falso({"/eventos": [evento(1)]}, recebidas) as cliente:
        sessoes = buscar_sessoes(cliente, "2026-10")

    params = recebidas[0].url.params
    assert params["idOrgao"] == "180"
    assert params["dataInicio"] == "2026-10-01"
    assert params["dataFim"] == "2026-10-31"
    assert [s.id for s in sessoes] == [1]


def test_evento_de_fora_do_mes_e_erro():
    dados = [evento(1), evento(2, inicio="2026-11-03T15:00")]

    with cliente_falso({"/eventos": dados}) as cliente, pytest.raises(IngestaoError, match="2"):
        buscar_sessoes(cliente, "2026-10")


def test_busca_presentes_so_das_sessoes_deliberativas():
    recebidas = []
    sessoes = [
        EventoApi.model_validate(evento(1)),
        EventoApi.model_validate(evento(2, tipo="Sessão Não Deliberativa Solene")),
    ]
    rotas = {"/eventos/1/deputados": [presente(10), presente(20, uf="SP")]}

    with cliente_falso(rotas, recebidas) as cliente:
        presentes = buscar_presentes(cliente, sessoes)

    assert [r.url.path for r in recebidas] == ["/api/v2/eventos/1/deputados"]
    assert {id_: [d.id for d in deps] for id_, deps in presentes.items()} == {1: [10, 20]}


def test_sessao_deliberativa_sem_presentes_fica_com_lista_vazia():
    sessoes = [EventoApi.model_validate(evento(1, situacao="Cancelada"))]

    with cliente_falso({"/eventos/1/deputados": []}) as cliente:
        assert buscar_presentes(cliente, sessoes) == {1: []}
