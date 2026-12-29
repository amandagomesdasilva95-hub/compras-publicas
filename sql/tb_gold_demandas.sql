-- 1 linha por categoria: disputas publicadas nos últimos 30 dias contra a média de 30 dias dos 90 anteriores
create or replace table tb_gold_demandas as
with disputas as (
    select nm_categoria, date_diff('day', dt_publicacao, getvariable('ts_referencia')::date) as qt_dia_atras
    from tb_silver_compras where st_valida and st_disputa and nm_categoria <> 'Outros'
)
select nm_categoria,
    count(*) filter (qt_dia_atras between 1 and 30)       as qt_disputa_30_dias,
    count(*) filter (qt_dia_atras between 31 and 120) / 3 as qt_disputa_anterior_med,
    qt_disputa_30_dias / qt_disputa_anterior_med - 1      as pc_variacao
from disputas
group by nm_categoria
having count(*) filter (qt_dia_atras between 31 and 120) >= 30;
