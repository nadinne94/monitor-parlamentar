-- ADR-009, seção 8: toda categoria da fonte está no seed. Sem o seed, o sinal do valor de uma
-- categoria nova seria um palpite: para o build, diferente do aviso dos tipos de proposição.
select distinct d.tipo_despesa
from {{ ref('stg_camara_api__despesas') }} as d
left join {{ ref('mapa_categorias_despesa') }} as m
    on d.tipo_despesa = m.categoria_original
where m.categoria_original is null
