from datetime import date, datetime

import duckdb
import httpx
import pytest

from monitor.ingestion.camara.servico_antigo import (
    URL_SERVICO_ANTIGO,
    buscar_frequencias_do_dia,
    buscar_matriculas,
    ingerir_frequencias,
    ingerir_matriculas,
)
from monitor.ingestion.core.cliente import ClienteApi

DIA_VAZIO = '<?xml version="1.0" encoding="utf-8"?><dia />'


def parlamentar(matricula, dia="Presença", justificativa="", sessoes=("Presença",)):
    """Um <parlamentar> no formato de ListarPresencasDia, com uma <sessaoDia> por frequência."""
    sessoes_xml = "".join(
        f"<sessaoDia><inicio>13/10/2026 1{i}:00:00</inicio>"
        f"<descricao>EXTRAORDINÁRIA Nº {i} - 13/10/2026</descricao>"
        f"<frequencia>{frequencia}</frequencia></sessaoDia>"
        for i, frequencia in enumerate(sessoes)
    )
    return (
        f"<parlamentar><carteiraParlamentar>{matricula}</carteiraParlamentar>"
        f"<nomeParlamentar>Dep {matricula}-PT/MG</nomeParlamentar>"
        f"<siglaPartido>PT   </siglaPartido><siglaUF>MG</siglaUF>"
        f"<descricaoFrequenciaDia>{dia}</descricaoFrequenciaDia>"
        f"<justificativa>{justificativa}</justificativa><presencaExterna>0</presencaExterna>"
        f"<sessoesDia>{sessoes_xml}</sessoesDia></parlamentar>"
    )


def xml_do_dia(*parlamentares):
    return (
        '<?xml version="1.0" encoding="utf-8"?><dia><data>13/10/2026 08:30:00</data>'
        f"<qtdeSessoesDia>1</qtdeSessoesDia><parlamentares>{''.join(parlamentares)}"
        "</parlamentares></dia>"
    )


def legado_falso(xml_por_data, recebidas=None):
    """Serviço antigo falso: responde ListarPresencasDia pela data; um dia sem XML vem vazio."""

    def handler(request):
        if recebidas is not None:
            recebidas.append(request)
        if request.url.path.endswith("/ObterDeputados"):
            return httpx.Response(200, content=XML_DEPUTADOS.encode())
        xml = xml_por_data.get(request.url.params["data"], DIA_VAZIO)
        return httpx.Response(200, content=xml.encode())

    transporte = httpx.MockTransport(handler)
    return ClienteApi(URL_SERVICO_ANTIGO, transport=transporte, espera_inicial=0)


XML_DEPUTADOS = (
    '<?xml version="1.0" encoding="utf-8"?><deputados>'
    "<deputado><ideCadastro>73808</ideCadastro><condicao>Titular</condicao>"
    "<matricula>213</matricula><nomeParlamentar>Sérgio Brito</nomeParlamentar>"
    "<uf>BA</uf><comissoes><titular /><suplente /></comissoes></deputado>"
    "<deputado><ideCadastro>74646</ideCadastro><condicao>Titular</condicao>"
    "<matricula>221</matricula><nomeParlamentar>Aécio Neves</nomeParlamentar>"
    "<uf>MG</uf><comissoes><titular /><suplente /></comissoes></deputado>"
    "</deputados>"
)


def test_buscar_matriculas_liga_a_matricula_ao_id():
    with legado_falso({}) as cliente:
        matriculas = buscar_matriculas(cliente)

    assert [(m.matricula, m.id_deputado, m.sigla_uf) for m in matriculas] == [
        (213, 73808, "BA"),
        (221, 74646, "MG"),
    ]


def test_ingerir_matriculas_grava_todos_os_deputados(tmp_path):
    with legado_falso({}) as cliente:
        arquivo = ingerir_matriculas(cliente, tmp_path)

    assert arquivo.name == "matriculas.parquet"
    assert duckdb.sql(f"select matricula, id_deputado from '{arquivo}'").fetchall() == [
        (213, 73808),
        (221, 74646),
    ]


def test_buscar_frequencias_do_dia_pede_a_data_e_a_uf():
    recebidas = []

    with legado_falso({"13/10/2026": xml_do_dia(parlamentar(221))}, recebidas) as cliente:
        frequencias = buscar_frequencias_do_dia(cliente, date(2026, 10, 13), "MG")

    assert recebidas[0].url.params["data"] == "13/10/2026"
    assert recebidas[0].url.params["siglaUF"] == "MG"
    assert [(f.matricula, f.frequencia_dia) for f in frequencias] == [(221, "Presença")]


def test_dia_ainda_nao_publicado_vem_vazio():
    with legado_falso({}) as cliente:
        assert buscar_frequencias_do_dia(cliente, date(2026, 10, 13), "MG") == []


def test_gravar_frequencias_uma_linha_por_dia_deputado_e_sessao(tmp_path):
    xml = xml_do_dia(
        parlamentar(221, sessoes=("Presença", "Ausência")),
        parlamentar(
            222,
            dia="Ausência justificada",
            justificativa="Missão Autorizada",
            sessoes=("Ausência",),
        ),
    )

    with legado_falso({"13/10/2026": xml}) as cliente:
        arquivo = ingerir_frequencias(cliente, [date(2026, 10, 13)], "MG", "2026-10", tmp_path)

    linhas = duckdb.sql(
        f"select data, matricula, frequencia_dia, justificativa, inicio_sessao, frequencia_sessao "
        f"from '{arquivo}' order by matricula, inicio_sessao"
    ).fetchall()
    assert linhas == [
        (date(2026, 10, 13), 221, "Presença", None, datetime(2026, 10, 13, 10), "Presença"),
        (date(2026, 10, 13), 221, "Presença", None, datetime(2026, 10, 13, 11), "Ausência"),
        (
            date(2026, 10, 13),
            222,
            "Ausência justificada",
            "Missão Autorizada",
            datetime(2026, 10, 13, 10),
            "Ausência",
        ),
    ]


def test_dia_nao_publicado_fica_de_fora_com_aviso(tmp_path, caplog):
    dias = [date(2026, 10, 13), date(2026, 10, 14)]

    with legado_falso({"13/10/2026": xml_do_dia(parlamentar(221))}) as cliente:
        arquivo = ingerir_frequencias(cliente, dias, "MG", "2026-10", tmp_path)

    assert duckdb.sql(f"select distinct data from '{arquivo}'").fetchall() == [
        (date(2026, 10, 13),)
    ]
    assert "2026-10-14" in caplog.text


def test_mes_sem_dias_grava_arquivo_vazio(tmp_path):
    with legado_falso({}) as cliente:
        arquivo = ingerir_frequencias(cliente, [], "MG", "2026-01", tmp_path)

    assert arquivo.name == "frequencias_2026-01.parquet"
    assert duckdb.sql(f"select count(*) from '{arquivo}'").fetchall() == [(0,)]


@pytest.mark.vcr
def test_servico_antigo_real_dia_com_duas_sessoes():
    """02/09/2026: três deputados de MG estiveram em só uma das duas sessões, e o dia marca
    Presença para os três (docs/spikes/s1-presenca.md)."""
    with ClienteApi(URL_SERVICO_ANTIGO, timeout=60) as cliente:
        frequencias = buscar_frequencias_do_dia(cliente, date(2026, 9, 2), "MG")

    em_uma_so = [
        f
        for f in frequencias
        if f.frequencia_dia == "Presença" and {s.frequencia for s in f.sessoes} != {"Presença"}
    ]
    assert len(frequencias) == 53
    assert all(len(f.sessoes) == 2 for f in frequencias)
    assert len(em_uma_so) == 3
