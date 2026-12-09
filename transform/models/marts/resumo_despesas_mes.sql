-- Contrato canônico (ADR-003, ADR-009): uma linha por parlamentar e competência coletada.
-- Um mês sem lançamentos de um parlamentar tem total 0, porque a fonte fornece a métrica
-- (ADR-003, seção 5): sem a linha, o site não saberia distinguir "zero" de "não coletado".
with coletas as (
    {% for fonte in var('fontes_ativas') %}
    select * from {{ ref('int_' ~ fonte ~ '__coleta_despesas') }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

totais as (
    select
        parlamentar_sk,
        mes_ref,
        sum(valor_liquido) as despesa_total,
        count(*) as qtd_despesas
    from {{ ref('fato_despesa') }}
    group by all
)

select
    p.parlamentar_sk,
    c.mes_ref,
    cast(coalesce(t.despesa_total, 0) as decimal(14, 2)) as despesa_total,
    coalesce(t.qtd_despesas, 0) as qtd_despesas,
    c.data_fechamento,
    c.data_coleta > c.data_fechamento as mes_fechado,
    c.fonte,
    c._carregado_em,
    '1.3.0' as _versao_contrato
from coletas as c
inner join {{ ref('dim_parlamentar') }} as p
    on p.fonte = c.fonte
left join totais as t
    on t.parlamentar_sk = p.parlamentar_sk
    and t.mes_ref = c.mes_ref
where p.em_exercicio
