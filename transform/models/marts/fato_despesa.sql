-- Contrato canônico (ADR-003, ADR-009): uma linha por lançamento da cota parlamentar.
-- Só entram parlamentares da dimensão, como no fato_proposicao.
with lancamentos as (
    {% for fonte in var('fontes_ativas') %}
    select * from {{ ref('int_' ~ fonte ~ '__despesa') }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    l.despesa_sk,
    l.parlamentar_sk,
    l.mes_ref,
    l.data_documento,
    l.categoria,
    l.categoria_original,
    l.fornecedor_nome,
    l.fornecedor_documento,
    l.valor_documento,
    l.valor_glosa,
    l.valor_liquido,
    l.url_documento,
    l.fonte,
    l._carregado_em,
    '1.3.0' as _versao_contrato
from lancamentos as l
inner join {{ ref('dim_parlamentar') }} as d
    on l.parlamentar_sk = d.parlamentar_sk
