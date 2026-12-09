-- Uma linha por parlamentar e mês no resumo_despesas_mes (ADR-009, seção 7).
select parlamentar_sk, mes_ref, count(*) as linhas
from {{ ref('resumo_despesas_mes') }}
group by all
having count(*) > 1
