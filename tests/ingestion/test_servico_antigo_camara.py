import duckdb
import httpx

from monitor.ingestion.camara.servico_antigo import (
    URL_SERVICO_ANTIGO,
    buscar_matriculas,
    ingerir_matriculas,
)
from monitor.ingestion.core.cliente import ClienteApi

DIA_VAZIO = '<?xml version="1.0" encoding="utf-8"?><dia />'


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
