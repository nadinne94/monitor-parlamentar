-- Adaptador: as competências de despesa coletadas e a data de fechamento de cada uma
-- (ADR-009, seção 4): o último dia do mês mais 90 dias, o prazo da norma para apresentar
-- comprovantes. O mês fechado se decide pela data da coleta, e não pela de hoje, para que o
-- mesmo dado bruto dê sempre o mesmo resultado, inclusive no CI.
select
    make_date(ano, mes, 1) as mes_ref,
    cast(last_day(make_date(ano, mes, 1)) + interval 90 day as date) as data_fechamento,
    cast(timezone('America/Sao_Paulo', max(_carregado_em)) as date) as data_coleta,
    max(_carregado_em) as _carregado_em,
    'camara_api' as fonte
from {{ ref('stg_camara_api__despesas') }}
group by ano, mes
