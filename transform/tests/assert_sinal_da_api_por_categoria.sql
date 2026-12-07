-- ADR-009, seção 8: a API publica o líquido com o sinal que o seed prevê. Com sinal -1, o gasto
-- vem negativo (ou zero); com sinal 1, o líquido nunca tem o sinal oposto ao do documento. Se a
-- Câmara mudar o sinal de uma categoria, o build para, em vez de o site mostrar o valor invertido.
select
    d.tipo_despesa,
    m.sinal,
    d.valor_documento,
    d.valor_liquido
from {{ ref('stg_camara_api__despesas') }} as d
inner join {{ ref('mapa_categorias_despesa') }} as m
    on d.tipo_despesa = m.categoria_original
where (m.sinal = -1 and d.valor_liquido > 0)
   or (m.sinal = 1 and d.valor_liquido * d.valor_documento < 0)
