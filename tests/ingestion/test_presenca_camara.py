from datetime import date, datetime

import duckdb
import httpx
import pytest

from monitor.ingestion.camara.deputados import URL_API_CAMARA
from monitor.ingestion.camara.modelos import DeputadoApi, EventoApi
from monitor.ingestion.camara.presenca import (
    buscar_presentes,
    buscar_sessoes,
    dias_a_consultar,
    gravar_presentes,
    gravar_sessoes,
    ingerir_presenca,
)
from monitor.ingestion.core.cliente import ClienteApi
from monitor.ingestion.core.erros import IngestaoError
from tests.ingestion.test_servico_antigo_camara import legado_falso, parlamentar, xml_do_dia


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


def test_gravar_sessoes_guarda_todos_os_eventos(tmp_path):
    sessoes = [
        EventoApi.model_validate(evento(1)),
        EventoApi.model_validate(evento(2, tipo="Sessão Não Deliberativa Solene")),
    ]

    arquivo = gravar_sessoes(sessoes, tmp_path / "sessoes_2026-10.parquet")

    linhas = duckdb.sql(
        f"select id, data_hora_inicio, descricao_tipo, situacao from '{arquivo}' order by id"
    ).fetchall()
    assert linhas == [
        (1, datetime(2026, 10, 13, 15, 0), "Sessão Deliberativa", "Encerrada"),
        (2, datetime(2026, 10, 13, 15, 0), "Sessão Não Deliberativa Solene", "Encerrada"),
    ]


def test_gravar_presentes_uma_linha_por_sessao_e_deputado(tmp_path):
    presentes = {
        1: [DeputadoApi.model_validate(presente(10)), DeputadoApi.model_validate(presente(20))],
        2: [DeputadoApi.model_validate(presente(10))],
    }

    arquivo = gravar_presentes(presentes, tmp_path / "presentes_2026-10.parquet")

    linhas = duckdb.sql(
        f"select id_sessao, id_deputado, sigla_uf from '{arquivo}' order by all"
    ).fetchall()
    assert linhas == [(1, 10, "MG"), (1, 20, "MG"), (2, 10, "MG")]


def test_dias_a_consultar_so_com_deliberativa_encerrada():
    sessoes = [
        EventoApi.model_validate(evento(1, inicio="2026-12-15T11:49")),
        EventoApi.model_validate(evento(2, inicio="2026-12-15T18:00")),
        EventoApi.model_validate(
            evento(3, inicio="2026-12-09T15:04", situacao="Encerrada (Final)")
        ),
        EventoApi.model_validate(evento(4, inicio="2026-12-16T12:36", situacao="Em Andamento")),
        EventoApi.model_validate(evento(5, inicio="2026-12-17T16:00", situacao="Convocada")),
        EventoApi.model_validate(
            evento(6, inicio="2026-12-18T10:00", tipo="Sessão Não Deliberativa Solene")
        ),
    ]

    assert dias_a_consultar(sessoes) == [date(2026, 12, 9), date(2026, 12, 15)]


def test_mes_sem_sessoes_grava_arquivos_vazios(tmp_path):
    with cliente_falso({"/eventos": []}) as cliente, legado_falso({}) as legado:
        arquivos = ingerir_presenca(cliente, legado, "MG", "2026-01", tmp_path)

    assert [a.name for a in arquivos] == [
        "sessoes_2026-01.parquet",
        "presentes_2026-01.parquet",
        "frequencias_2026-01.parquet",
    ]
    assert all(duckdb.sql(f"select count(*) from '{a}'").fetchall() == [(0,)] for a in arquivos)


def test_ingerir_presenca_grava_sessoes_presentes_e_frequencias(tmp_path):
    rotas = {
        "/eventos": [evento(1), evento(2, tipo="Sessão Não Deliberativa Solene")],
        "/eventos/1/deputados": [presente(10)],
    }
    xml = {"13/10/2026": xml_do_dia(parlamentar(221))}

    with cliente_falso(rotas) as cliente, legado_falso(xml) as legado:
        arquivos = ingerir_presenca(cliente, legado, "MG", "2026-10", tmp_path)

    sessoes, presentes, frequencias = arquivos
    assert duckdb.sql(f"select count(*) from '{sessoes}'").fetchall() == [(2,)]
    assert duckdb.sql(f"select id_sessao, id_deputado from '{presentes}'").fetchall() == [(1, 10)]
    assert duckdb.sql(f"select data, matricula from '{frequencias}'").fetchall() == [
        (date(2026, 10, 13), 221)
    ]


@pytest.mark.vcr
def test_api_real_sessoes_e_presentes_de_um_dia_com_duas_deliberativas():
    """02/09/2026: duas sessões deliberativas no mesmo dia (ver docs/spikes/s1-presenca.md)."""
    with ClienteApi(URL_API_CAMARA) as cliente:
        sessoes = [s for s in buscar_sessoes(cliente, "2026-09") if s.data_hora_inicio.day == 2]
        presentes = buscar_presentes(cliente, sessoes)

    assert [s.id for s in sessoes] == [82955, 82956]
    assert {id_: len(deps) for id_, deps in presentes.items()} == {82955: 488, 82956: 508}
