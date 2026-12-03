-- A dim_votacao guarda uma proposição afetada por votação (ADR-008). Na urgência de um projeto, a API
-- pode listar o requerimento votado e o projeto; o intermediário fica com a que não é o objeto da
-- votação. Se sobrar mais de uma além do objeto, o desenho precisa ser revisto: para o build.
select a.id_votacao, count(*) as proposicoes
from {{ ref('stg_camara_api__afetadas') }} as a
inner join {{ ref('stg_camara_api__votacoes') }} as v
    on a.id_votacao = v.id
where concat(a.sigla_tipo, ' ', a.numero, '/', a.ano) is distinct from v.proposicao_objeto
group by a.id_votacao
having count(*) > 1
