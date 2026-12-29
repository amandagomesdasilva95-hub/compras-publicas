"""Testes nos dados. Cada consulta conta problemas: o esperado é sempre zero."""

TESTES = {
    "compra repetida na silver": "select count(*) - count(distinct id_compra_pk) from tb_silver_compras",
    "compra perdida entre bronze e silver": """
        select count(distinct b.id_compra) from tb_bronze_compras b left join tb_silver_compras s on s.id_compra_pk = b.id_compra
        where b.ts_publicacao >= date '2026-07-01' and s.id_compra_pk is null""",
    "compra sem órgão, município ou data": """
        select count(*) from tb_silver_compras where id_orgao_fk is null or id_municipio_fk is null or dt_publicacao is null""",
    "valor negativo": "select count(*) from tb_silver_compras where vl_estimado_brl < 0 or vl_contratado_brl < 0",
    "compra em dois sistemas somada duas vezes": """
        select count(*) from (
            select 1 from tb_silver_compras where st_valida and vl_estimado_brl is not null and no_processo_limpo <> ''
            group by nm_orgao, no_processo_limpo, vl_estimado_brl having count(distinct nm_sistema_origem) > 1)""",
    "disputa aberta com prazo vencido": "select count(*) from tb_gold_disputas_abertas where ts_fim_proposta <= getvariable('ts_referencia')",
    "disputa aberta que não está na silver": """
        select count(*) from tb_gold_disputas_abertas a left join tb_silver_compras s using (id_compra_pk) where not coalesce(s.st_valida, false)""",
    "queda de preço fora de 0 a 100%": "select count(*) from tb_gold_quedas_preco where pc_queda_medn not between 0 and 1",
}


def testar(con):
    return {nome: con.execute(sql).fetchone()[0] for nome, sql in TESTES.items()}
