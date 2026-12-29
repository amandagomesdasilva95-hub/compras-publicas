-- 1 linha por categoria: quanto o preço cai entre o valor estimado e o contratado, nas disputas com resultado
create or replace table tb_gold_quedas_preco as
select nm_categoria, count(*) as qt_disputa, median(1 - vl_contratado_brl / vl_estimado_brl) as pc_queda_medn
from tb_silver_compras
where st_valida and st_disputa and vl_contratado_brl <= vl_estimado_brl and nm_categoria <> 'Outros'
group by nm_categoria
having count(*) >= 10;  -- menos que isso, uma única compra muda o resultado
