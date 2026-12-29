"""Executa o pipeline: API, bronze, silver, gold, testes, insights e painel."""
import argparse
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

import api
import bronze
import insights
import painel
import qualidade

RAIZ = Path(__file__).resolve().parents[1]
HISTORICO = RAIZ / "dados/historico.parquet"
FIM_HISTORICO = date(2026, 12, 28)
SQL = ["tb_silver_compras", "tb_gold_disputas", "tb_gold_disputas_abertas", "tb_gold_quedas_preco",
       "tb_gold_demandas", "tb_gold_compradores", "tb_gold_interrupcoes", "tb_gold_repetidas"]


def abrir(arquivo, historico=HISTORICO):
    """Abre o banco. Na primeira vez, começa pela carga histórica que está no repositório."""
    Path(arquivo).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(arquivo))
    con.execute("""create table if not exists tb_controle_execucoes (
        dt_inicio_periodo date, dt_fim_periodo date, qt_compra_lida int, qt_compra_nova int, qt_compra_alterada int,
        ts_execucao_utc timestamp default (now() at time zone 'UTC'))""")
    bronze.criar(con)
    if historico and not con.execute("select count(*) from tb_controle_execucoes").fetchone()[0]:
        con.execute("begin")
        con.execute("insert into tb_bronze_compras by name from read_parquet(?)", [str(historico)])
        con.execute("""insert into tb_controle_execucoes by name
            select min(ts_publicacao)::date as dt_inicio_periodo, ?::date as dt_fim_periodo, count(*) as qt_compra_lida,
                   count(*) as qt_compra_nova, 0 as qt_compra_alterada from tb_bronze_compras""", [FIM_HISTORICO])
        con.execute("commit")
    return con


def executar(con, agora, buscar=api.buscar):
    """Tudo ou nada: se a coleta ou um teste falhar, o banco volta ao estado anterior."""
    ate = agora.date()
    ultimo = con.execute("select max(dt_fim_periodo) from tb_controle_execucoes").fetchone()[0]
    inicio = min(ultimo or ate, ate)  # relê o último dia, para não perder mudanças feitas no fim dele
    compras = buscar("atualizacao", inicio, ate)
    con.execute("set variable ts_referencia = ?::timestamp", [agora])
    con.execute("begin")
    try:
        novas, alteradas = bronze.gravar(con, compras)
        for tabela in SQL:
            con.execute((RAIZ / f"sql/{tabela}.sql").read_text(encoding="utf-8"))
        testes = qualidade.testar(con)
        if any(testes.values()):
            raise RuntimeError(f"testes de qualidade reprovados: { {n: q for n, q in testes.items() if q} }")
        lista = insights.gerar(con)
        insights.guardar(con, lista)
        con.execute("insert into tb_controle_execucoes values (?, ?, ?, ?, ?, now() at time zone 'UTC')",
                    [inicio, ate, len(compras), novas, alteradas])
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    total = con.execute("select count(*) from tb_silver_compras where st_valida").fetchone()[0]
    return lista, {"referencia": agora, "novas": novas, "alteradas": alteradas, "total": total, "testes": testes}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--banco", type=Path, default=RAIZ / "lake/compras.duckdb")
    p.add_argument("--saida", type=Path, default=RAIZ / "saida")
    a = p.parse_args()
    banco = abrir(a.banco)
    brasilia = datetime.now(ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None, microsecond=0)
    lista, resumo = executar(banco, brasilia)
    a.saida.mkdir(parents=True, exist_ok=True)
    painel.publicar(banco, lista, resumo, a.saida / "painel")
    texto = painel.relatorio(lista, resumo)
    (a.saida / "relatorio.md").write_text(texto, encoding="utf-8")
    print(texto)
