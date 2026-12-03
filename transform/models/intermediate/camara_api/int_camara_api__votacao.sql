-- Adaptador: votações nominais da Câmara no formato da dim_votacao (ADR-003, ADR-008).
-- Uma votação com todos os votos sem tipo é secreta: a API registra quem votou, não como.
with placar as (
    select
        id_votacao,
        count(tipo_voto) = 0 as secreta,
        count(*) filter (where tipo_voto = 'Sim') as votos_sim,
        count(*) filter (where tipo_voto = 'Não') as votos_nao,
        count(*) filter (where tipo_voto = 'Abstenção') as votos_abstencao,
        count(*) as total_votos
    from {{ ref('stg_camara_api__votos') }}
    group by id_votacao
)

select
    md5('camara_api|' || v.id) as votacao_sk,
    v.id as id_fonte,
    cast(v.data_hora_registro as date) as data_votacao,
    cast(date_trunc('month', v.data_hora_registro) as date) as mes_ref,
    v.descricao,
    v.aprovacao,
    p.secreta,
    case when p.secreta then null else p.votos_sim end as votos_sim,
    case when p.secreta then null else p.votos_nao end as votos_nao,
    case when p.secreta then null else p.votos_abstencao end as votos_abstencao,
    p.total_votos,
    a.sigla_tipo as proposicao_sigla,
    a.numero as proposicao_numero,
    a.ano as proposicao_ano,
    a.ementa as proposicao_ementa,
    'camara_api' as fonte,
    v._carregado_em
from {{ ref('stg_camara_api__votacoes') }} as v
inner join placar as p
    on v.id = p.id_votacao
left join {{ ref('stg_camara_api__afetadas') }} as a
    on v.id = a.id_votacao
where v.nominal
-- Na urgência de um projeto, a API pode listar o requerimento votado e o projeto: fica a proposição
-- que não é o objeto da votação, o projeto (ADR-008).
qualify row_number() over (
    partition by v.id
    order by concat(a.sigla_tipo, ' ', a.numero, '/', a.ano) = v.proposicao_objeto nulls first
) = 1
