-- 1 linha por órgão: disputas publicadas nos últimos 90 dias
create or replace table tb_gold_compradores as
select nm_orgao, mode(nm_categoria) as nm_categoria_principal,
    count(*) as qt_disputa, coalesce(sum(vl_estimado_brl), 0) as vl_estimado_brl
from tb_silver_compras
where st_valida and st_disputa and dt_publicacao > getvariable('ts_referencia')::date - 90
group by nm_orgao;
