-- 1 linha por município: compras publicadas por dois sistemas, que seriam somadas duas vezes
create or replace table tb_gold_repetidas as
select nm_municipio, count(*) as qt_compra_repetida, sum(vl_estimado_brl) as vl_repetido_brl
from tb_silver_compras where st_repetida group by nm_municipio;
