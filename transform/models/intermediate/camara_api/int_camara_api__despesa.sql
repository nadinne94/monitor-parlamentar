-- Adaptador: os lançamentos da cota no formato do fato_despesa (ADR-009, seções 3, 5 e 7).
-- O valor líquido passa ao sinal do arquivo anual (gasto positivo, crédito negativo) pelo
-- seed; a glosa nula, que a API manda no auxílio-moradia, vira zero.
with lancamentos as (
    select
        d.*,
        m.categoria,
        m.sinal,
        -- Desempata lançamentos idênticos em tudo que a chave usa (ADR-009, seção 7).
        row_number() over (
            partition by d.id_deputado, d.ano, d.mes, d.cod_documento, d.tipo_despesa,
                         d.num_documento, d.data_documento, d.valor_documento,
                         d.valor_glosa, d.valor_liquido
            order by d.cod_documento
        ) as ordem
    from {{ ref('stg_camara_api__despesas') }} as d
    inner join {{ ref('mapa_categorias_despesa') }} as m
        on d.tipo_despesa = m.categoria_original
)

select
    md5(concat_ws(
        '|', 'camara_api', id_deputado, ano, mes, cod_documento, tipo_despesa,
        num_documento, data_documento, valor_documento, valor_glosa, valor_liquido, ordem
    )) as despesa_sk,
    md5('camara_api|' || cast(id_deputado as varchar)) as parlamentar_sk,
    make_date(ano, mes, 1) as mes_ref,
    cast(data_documento as date) as data_documento,
    categoria,
    tipo_despesa as categoria_original,
    nome_fornecedor as fornecedor_nome,
    documento_fornecedor as fornecedor_documento,
    valor_documento,
    cast(coalesce(valor_glosa, 0) as decimal(12, 2)) as valor_glosa,
    cast(valor_liquido * sinal as decimal(12, 2)) as valor_liquido,
    url_documento,
    'camara_api' as fonte,
    _carregado_em
from lancamentos
