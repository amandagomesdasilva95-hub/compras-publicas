-- 1 linha por disputa válida (pregão ou concorrência): base das páginas do painel
create or replace table tb_gold_disputas as
select id_compra_pk, nm_orgao, nm_municipio, nm_categoria, dt_publicacao, ts_fim_proposta, st_suspensa, vl_estimado_brl, vl_contratado_brl
from tb_silver_compras
where st_valida and st_disputa;
