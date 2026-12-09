-- O total de cada mês no resumo é a soma dos lançamentos do fato: nenhum lançamento fica de fora
-- do resumo, e nenhum é contado duas vezes. É o número que o site vai mostrar.
with fato as (
    select mes_ref, sum(valor_liquido) as total, count(*) as lancamentos
    from {{ ref('fato_despesa') }}
    group by all
),

resumo as (
    select mes_ref, sum(despesa_total) as total, sum(qtd_despesas) as lancamentos
    from {{ ref('resumo_despesas_mes') }}
    group by all
)

select
    coalesce(f.mes_ref, r.mes_ref) as mes_ref,
    f.total as total_fato,
    r.total as total_resumo,
    f.lancamentos as lancamentos_fato,
    r.lancamentos as lancamentos_resumo
from fato as f
full outer join resumo as r
    on f.mes_ref = r.mes_ref
where f.total is distinct from r.total
   or f.lancamentos is distinct from r.lancamentos
