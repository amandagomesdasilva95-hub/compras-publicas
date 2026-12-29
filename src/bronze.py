"""Bronze: guarda cada versão recebida de cada compra, sem apagar as anteriores."""
from datetime import datetime, timezone

from classificar import categoria

COLUNAS = {
    "id_compra": "varchar", "id_orgao": "varchar", "nm_orgao": "varchar", "tp_esfera": "varchar",
    "id_municipio": "varchar", "nm_municipio": "varchar", "nm_modalidade": "varchar", "st_registro_preco": "boolean",
    "nm_situacao": "varchar", "nm_categoria": "varchar", "ds_processo": "varchar", "nm_sistema_origem": "varchar",
    "vl_estimado_brl": "decimal(18,2)", "vl_contratado_brl": "decimal(18,2)",
    "ts_publicacao": "timestamp", "ts_fim_proposta": "timestamp", "ts_atualizacao": "timestamp", "ts_ingestao_utc": "timestamp",
}


def linha(c, agora):
    """Só os campos necessários. A descrição pode citar pessoas: ela define a categoria e não é guardada."""
    orgao, unidade = c["orgaoEntidade"], c["unidadeOrgao"]
    return (c["numeroControlePNCP"], orgao["cnpj"], orgao["razaoSocial"], orgao["esferaId"],
            unidade["codigoIbge"], unidade["municipioNome"], c["modalidadeNome"], c["srp"],
            c["situacaoCompraNome"], categoria(c["objetoCompra"]), c["processo"], c["usuarioNome"],
            c["valorTotalEstimado"], c["valorTotalHomologado"],
            c["dataPublicacaoPncp"], c["dataEncerramentoProposta"], c["dataAtualizacaoGlobal"] or c["dataAtualizacao"], agora)


def criar(con):
    con.execute(f"create table if not exists tb_bronze_compras ({', '.join(f'{n} {t}' for n, t in COLUNAS.items())})")


def gravar(con, compras):
    """Inclui apenas as versões que ainda não existem. Devolve (compras novas, compras alteradas)."""
    agora = datetime.now(timezone.utc).replace(tzinfo=None)
    con.execute("create or replace temp table entrada as from tb_bronze_compras limit 0")
    if compras:
        con.executemany(f"insert into entrada values ({', '.join('?' * len(COLUNAS))})", [linha(c, agora) for c in compras])
    novas, alteradas = con.execute("""
        select count(distinct id_compra) filter (id_compra not in (select id_compra from tb_bronze_compras)),
               count(distinct id_compra) filter (id_compra in (select id_compra from tb_bronze_compras)
                                                 and (id_compra, ts_atualizacao) not in (select (id_compra, ts_atualizacao) from tb_bronze_compras))
        from entrada""").fetchone()
    con.execute("""
        insert into tb_bronze_compras
        select distinct on (id_compra, ts_atualizacao) * from entrada e
        where not exists (from tb_bronze_compras b where b.id_compra = e.id_compra and b.ts_atualizacao = e.ts_atualizacao)""")
    return novas, alteradas
