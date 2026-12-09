-- Staging: um lançamento da cota parlamentar por linha (documento × categoria), de todas as
-- competências coletadas. O valor líquido fica com o sinal da API, para auditoria; a correção
-- por categoria vem depois, pelo seed mapa_categorias_despesa (ADR-009, seção 5).
select
    id_deputado,
    ano,
    mes,
    tipo_despesa,
    cod_documento,
    tipo_documento,
    data_documento,
    num_documento,
    valor_documento,
    valor_glosa,
    valor_liquido,
    url_documento,
    documento_fornecedor,
    nome_fornecedor,
    fornecedor_pessoa_fisica,
    _carregado_em
from {{ source('camara_api', 'despesas') }}
