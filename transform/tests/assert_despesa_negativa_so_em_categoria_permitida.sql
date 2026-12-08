-- ADR-009, seção 8: depois da correção de sinal, um valor negativo (um crédito) só aparece nas
-- categorias com permite_negativo. Substitui o valor_liquido >= 0 do roadmap.
select
    d.tipo_despesa,
    d.valor_liquido * m.sinal as valor
from {{ ref('stg_camara_api__despesas') }} as d
inner join {{ ref('mapa_categorias_despesa') }} as m
    on d.tipo_despesa = m.categoria_original
where d.valor_liquido * m.sinal < 0
  and not m.permite_negativo
