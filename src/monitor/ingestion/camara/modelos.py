"""Modelos de validação das respostas da API da Câmara dos Deputados.

Descrevem os dados como a API os entrega, com os nomes de campo convertidos para
snake_case. Campos que o projeto não usa são descartados (ver docs/spikes/s0-api-deputados.md).
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from monitor.ingestion.core.privacidade import eh_cpf, mascarar_cpf, mascarar_cpfs_no_texto


class DeputadoApi(BaseModel):
    """Um item da lista `GET /deputados`."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    id: int = Field(gt=0)
    nome: str = Field(min_length=1)
    sigla_uf: str = Field(alias="siglaUf", pattern=r"^[A-Z]{2}$")
    id_legislatura: int = Field(alias="idLegislatura", gt=0)
    sigla_partido: str | None = Field(default=None, alias="siglaPartido")
    url_foto: str | None = Field(default=None, alias="urlFoto")
    email: str | None = None


class ProposicaoApi(BaseModel):
    """Um item da lista `GET /proposicoes` (ver docs/spikes/s3-api-proposicoes.md)."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    id: int = Field(gt=0)
    sigla_tipo: str = Field(alias="siglaTipo", min_length=1)
    cod_tipo: int = Field(alias="codTipo", gt=0)
    numero: int = Field(ge=0)
    ano: int = Field(ge=0)
    ementa: str = ""
    data_apresentacao: datetime = Field(alias="dataApresentacao")


class AutorApi(BaseModel):
    """Um item de `GET /proposicoes/{id}/autores`."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    nome: str = Field(min_length=1)
    tipo: str
    cod_tipo: int = Field(alias="codTipo")
    ordem_assinatura: int = Field(alias="ordemAssinatura", ge=0)
    proponente: bool
    uri: str | None = None

    @property
    def id_deputado(self) -> int | None:
        """O id do deputado, extraído da `uri`. None se o autor não for um deputado."""
        if self.uri is None or "/deputados/" not in self.uri:
            return None
        return int(self.uri.rsplit("/", 1)[-1])


class VotacaoApi(BaseModel):
    """Um item da lista `GET /votacoes` (ver docs/spikes/s5-api-votacoes.md)."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    id: str = Field(pattern=r"^\d+-\d+$")
    data_hora_registro: datetime = Field(alias="dataHoraRegistro")
    sigla_orgao: str = Field(alias="siglaOrgao", min_length=1)
    descricao: str = ""
    aprovacao: bool | None = None
    proposicao_objeto: str | None = Field(default=None, alias="proposicaoObjeto")
    uri_evento: str | None = Field(default=None, alias="uriEvento")


class EventoApi(BaseModel):
    """Um item da lista `GET /eventos` (ver docs/spikes/s1-presenca.md e ADR-010)."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    id: int = Field(gt=0)
    data_hora_inicio: datetime = Field(alias="dataHoraInicio")
    data_hora_fim: datetime | None = Field(default=None, alias="dataHoraFim")
    situacao: str = Field(min_length=1)
    descricao_tipo: str = Field(alias="descricaoTipo", min_length=1)
    descricao: str = ""


class DeputadoDoVotoApi(BaseModel):
    """O deputado que aparece em cada voto."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    id: int = Field(gt=0)
    nome: str = Field(min_length=1)
    sigla_partido: str | None = Field(default=None, alias="siglaPartido")
    sigla_uf: str = Field(alias="siglaUf", pattern=r"^[A-Z]{2}$")


class VotoApi(BaseModel):
    """Um item de `GET /votacoes/{id}/votos`."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    tipo_voto: str | None = Field(alias="tipoVoto", min_length=1)
    data_registro_voto: datetime = Field(alias="dataRegistroVoto")
    deputado: DeputadoDoVotoApi = Field(alias="deputado_")


class DespesaApi(BaseModel):
    """Um item de `GET /deputados/{id}/despesas` (ver docs/spikes/s6-api-despesas.md).

    O CPF de fornecedor pessoa física é mascarado já na validação, e o nome e o link do
    comprovante dele são descartados (ADR-009, seção 6). O sinal do valor líquido é o da
    API; a correção por categoria acontece no dbt (ADR-009, seção 5).
    """

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    ano: int = Field(ge=2000)
    mes: int = Field(ge=1, le=12)
    tipo_despesa: str = Field(alias="tipoDespesa", min_length=1)
    # Nulo em passagens de missão oficial (ADR-009, atualização de dezembro de 2026).
    cod_documento: str | None = Field(default=None, alias="codDocumento")
    tipo_documento: str | None = Field(default=None, alias="tipoDocumento")
    data_documento: datetime | None = Field(default=None, alias="dataDocumento")
    num_documento: str | None = Field(default=None, alias="numDocumento")
    valor_documento: Decimal | None = Field(default=None, alias="valorDocumento")
    # A API às vezes manda null; o valor fica nulo, como na fonte (ADR-009, seção 5).
    valor_glosa: Decimal | None = Field(default=None, alias="valorGlosa")
    valor_liquido: Decimal = Field(alias="valorLiquido")
    url_documento: str | None = Field(default=None, alias="urlDocumento")
    nome_fornecedor: str | None = Field(default=None, alias="nomeFornecedor")
    documento_fornecedor: str | None = Field(default=None, alias="cnpjCpfFornecedor")
    fornecedor_pessoa_fisica: bool = False
    parcela: int | None = None

    @model_validator(mode="before")
    @classmethod
    def _proteger_dados_pessoais(cls, dados: dict[str, Any]) -> dict[str, Any]:
        """Roda antes de qualquer campo: o CPF completo nunca chega ao modelo."""
        dados = dict(dados)
        documento = dados.get("cnpjCpfFornecedor")
        if eh_cpf(documento):
            dados["cnpjCpfFornecedor"] = mascarar_cpf(documento)
            dados["nomeFornecedor"] = None
            dados["urlDocumento"] = None
            dados["fornecedor_pessoa_fisica"] = True
        elif dados.get("nomeFornecedor"):
            dados["nomeFornecedor"] = mascarar_cpfs_no_texto(dados["nomeFornecedor"])
        return dados


# Serviço antigo (SitCamaraWS): XML, datas no formato brasileiro (ADR-010, seção 3).


def data_hora_br(valor: str) -> datetime:
    """Converte "15/12/2026 09:00:00", o formato do serviço antigo, em datetime."""
    return datetime.strptime(valor.strip(), "%d/%m/%Y %H:%M:%S")


class MatriculaApi(BaseModel):
    """Um `<deputado>` de `Deputados.asmx/ObterDeputados`: liga a matrícula ao id da API v2."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    matricula: int = Field(gt=0)
    id_deputado: int = Field(alias="ideCadastro", gt=0)
    nome: str = Field(alias="nomeParlamentar", min_length=1)
    sigla_uf: str = Field(alias="uf", min_length=2, max_length=2)
    condicao: str = ""


class SessaoDiaApi(BaseModel):
    """Um `<sessaoDia>` de `ListarPresencasDia`: a frequência do deputado numa sessão."""

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    inicio: datetime
    descricao: str = Field(min_length=1)
    frequencia: str = Field(min_length=1)

    _inicio = field_validator("inicio", mode="before")(data_hora_br)


class FrequenciaDiaApi(BaseModel):
    """Um `<parlamentar>` de `ListarPresencasDia`: a frequência e a justificativa do dia.

    A justificativa só existe no nível do dia; nas sessões, só presença ou ausência
    (docs/spikes/s1-presenca.md).
    """

    model_config = ConfigDict(extra="ignore", frozen=True, str_strip_whitespace=True)

    matricula: int = Field(alias="carteiraParlamentar", gt=0)
    nome: str = Field(alias="nomeParlamentar", min_length=1)
    sigla_partido: str = Field(alias="siglaPartido")
    sigla_uf: str = Field(alias="siglaUF", min_length=2, max_length=2)
    frequencia_dia: str = Field(alias="descricaoFrequenciaDia", min_length=1)
    justificativa: str | None = None
    presenca_externa: int = Field(alias="presencaExterna")
    sessoes: list[SessaoDiaApi] = Field(alias="sessoesDia", min_length=1)

    @field_validator("justificativa")
    @classmethod
    def _vazia_vira_nula(cls, valor: str | None) -> str | None:
        return valor or None
