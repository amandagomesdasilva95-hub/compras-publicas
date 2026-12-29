-- 1 linha por categoria: disputas suspensas, revogadas ou anuladas
create or replace table tb_gold_interrupcoes as
select nm_categoria, count(*) as qt_disputa, count(*) filter (st_suspensa or st_cancelada) as qt_disputa_interrompida,
    qt_disputa_interrompida / qt_disputa as pc_interrompida
from tb_silver_compras
where st_disputa and not st_repetida and nm_categoria <> 'Outros'
group by nm_categoria
having count(*) >= 100;  -- com poucas disputas, um único caso muda a taxa
