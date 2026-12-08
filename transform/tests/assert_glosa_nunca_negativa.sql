-- ADR-009, seção 8: a glosa é o que a Câmara deixou de reembolsar, nunca um valor negativo.
-- A glosa nula, que a API manda em algumas categorias, não conta como negativa.
select tipo_despesa, valor_glosa
from {{ ref('stg_camara_api__despesas') }}
where valor_glosa < 0
