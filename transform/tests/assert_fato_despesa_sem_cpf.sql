-- ADR-009, seções 6 e 8: nenhuma coluna de texto do fato_despesa tem um CPF sem máscara.
-- A expressão é a mesma da ingestão (core/privacidade.py): 11 dígitos, com ou sem pontuação,
-- sem dígito colado antes ou depois. Um CNPJ (14 dígitos seguidos) e um CPF mascarado não casam.
with textos as (
    select despesa_sk, 'categoria' as coluna, categoria as texto from {{ ref('fato_despesa') }}
    union all
    select despesa_sk, 'categoria_original', categoria_original from {{ ref('fato_despesa') }}
    union all
    select despesa_sk, 'fornecedor_nome', fornecedor_nome from {{ ref('fato_despesa') }}
    union all
    select despesa_sk, 'fornecedor_documento', fornecedor_documento from {{ ref('fato_despesa') }}
    union all
    select despesa_sk, 'url_documento', url_documento from {{ ref('fato_despesa') }}
)

select despesa_sk, coluna
from textos
where regexp_matches(texto, '(^|[^0-9])[0-9]{3}\.?[0-9]{3}\.?[0-9]{3}-?[0-9]{2}([^0-9]|$)')
