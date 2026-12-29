-- 1 linha por disputa que ainda aceita proposta
create or replace table tb_gold_disputas_abertas as
select id_compra_pk, nm_orgao, nm_municipio, nm_categoria, vl_estimado_brl, ts_fim_proposta,
    ts_fim_proposta <= getvariable('ts_referencia') + interval 7 day as st_encerra_em_7_dias
from tb_silver_compras
where st_valida and st_disputa and not st_suspensa and ts_fim_proposta > getvariable('ts_referencia');
