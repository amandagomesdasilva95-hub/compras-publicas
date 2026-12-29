"""Publica o painel com os insights e o relatório de texto."""
import json
import shutil
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from insights import nome, num

RAIZ = Path(__file__).resolve().parents[1]
CONSULTAS = {
    "disputas": "from tb_gold_disputas order by dt_publicacao, id_compra_pk",
    "repetidas": "from tb_gold_repetidas order by vl_repetido_brl desc, nm_municipio",
    "execucoes": "select ts_execucao_utc, qt_compra_lida, qt_compra_nova, qt_compra_alterada from tb_controle_execucoes order by 1 desc limit 8",
}


def simples(v):
    if isinstance(v, Decimal):
        return float(v)
    return v.isoformat(timespec="minutes") if isinstance(v, datetime) else str(v) if isinstance(v, date) else v


def publicar(con, lista, r, destino):
    dados = {"resumo": {k: simples(v) for k, v in r.items()},
             "insights": [{k: i[k] for k in ("cd", "tema", "destaque", "titulo", "importa", "fazer", "limite", "antes")} for i in lista]}
    for chave, sql in CONSULTAS.items():
        c = con.execute(sql)
        dados[chave] = {"colunas": [d[0] for d in c.description], "linhas": [[simples(v) for v in l] for l in c.fetchall()]}
    d = dados["disputas"]
    orgao, cidade = d["colunas"].index("nm_orgao"), d["colunas"].index("nm_municipio")
    cidades = {l[cidade] for l in d["linhas"]}
    nomes = {o: nome(o, cidades) for o in {l[orgao] for l in d["linhas"]}}
    for l in d["linhas"]:
        l[orgao] = nomes[l[orgao]]
    shutil.copytree(RAIZ / "painel", destino, dirs_exist_ok=True)
    (Path(destino) / "dados.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def relatorio(lista, r):
    partes = ["# Compras públicas do Espírito Santo", "",
              f"Atualizado em {r['referencia']:%d/%m/%Y às %Hh%M} (Brasília). Nesta execução: {num(r['novas'])} compras novas e {num(r['alteradas'])} alteradas.", ""]
    for i in lista:
        partes += [f"## {i['titulo']}", "", f"**Por que importa:** {i['importa']}", "", f"**O que fazer:** {i['fazer']}", "", f"**Limite:** {i['limite']}", ""]
    partes += ["## Testes de qualidade", "", "| Teste | Problemas |", "|---|---|", *[f"| {t} | {q} |" for t, q in r["testes"].items()], ""]
    return "\n".join(partes)
