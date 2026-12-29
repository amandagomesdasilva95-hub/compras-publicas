import json
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import api
import insights
import painel
import pipeline
from classificar import categoria

AGORA = datetime(2026, 12, 10, 10)


def compra(numero=1, processo="100/2026", sistema="Sistema A", valor=1000.0, resultado=None, modalidade="Pregão - Eletrônico",
           situacao="Divulgada no PNCP", texto="aquisição de medicamentos", atualizada="2026-12-01T09:00:00", publicada="2026-12-01T08:00:00",
           fim="2026-12-15T09:00:00"):
    return {"numeroControlePNCP": f"11222333000144-1-{numero:06d}/2026", "processo": processo, "usuarioNome": sistema, "srp": False,
            "orgaoEntidade": {"cnpj": "11222333000144", "razaoSocial": "MUNICIPIO DE TESTE", "esferaId": "M"},
            "unidadeOrgao": {"codigoIbge": "3200000", "municipioNome": "Teste"}, "modalidadeNome": modalidade, "situacaoCompraNome": situacao,
            "objetoCompra": texto, "valorTotalEstimado": valor, "valorTotalHomologado": resultado, "dataPublicacaoPncp": publicada,
            "dataEncerramentoProposta": fim, "dataAtualizacao": atualizada, "dataAtualizacaoGlobal": atualizada}


@pytest.fixture
def con(tmp_path):
    return pipeline.abrir(tmp_path / "teste.duckdb", historico=None)


def rodar(con, *compras, agora=AGORA):
    return pipeline.executar(con, agora, lambda *_: list(compras))


def valor(con, sql):
    return con.execute(sql).fetchone()[0]


def test_executar_duas_vezes_nao_muda_o_resultado(con):
    _, primeira = rodar(con, compra(1), compra(2, processo="200/2026"))
    _, segunda = rodar(con, compra(1), compra(2, processo="200/2026"))
    assert (primeira["novas"], primeira["alteradas"]) == (2, 0)
    assert (segunda["novas"], segunda["alteradas"], segunda["total"]) == (0, 0, 2)


def test_mudanca_atualiza_a_compra_e_guarda_o_historico(con):
    rodar(con, compra(1))
    _, r = rodar(con, compra(1, resultado=800.0, atualizada="2026-12-09T09:00:00"))
    assert (r["novas"], r["alteradas"]) == (0, 1)
    assert valor(con, "select count(*) from tb_bronze_compras") == 2
    assert valor(con, "select vl_contratado_brl from tb_silver_compras") == 800


def test_mesma_compra_em_dois_sistemas_conta_uma_vez(con):
    rodar(con, compra(1, processo="61.925/2026"), compra(2, processo="61925/2026", sistema="Sistema B", resultado=900.0))
    assert valor(con, "select count(*) from tb_silver_compras where st_repetida") == 1
    assert valor(con, "select vl_contratado_brl from tb_silver_compras where st_valida") == 900  # fica a que tem resultado


def test_repetida_com_cnpj_diferente_tambem_e_encontrada(con):
    outra = compra(2, sistema="Sistema B")
    outra["orgaoEntidade"]["cnpj"] = "99888777000166"
    rodar(con, compra(1), outra)
    assert valor(con, "select count(*) from tb_silver_compras where st_repetida") == 1


def test_valor_digitado_errado_fica_fora_da_soma(con):
    rodar(con, compra(1, processo="1", valor=3_600_000_000, resultado=60_000), compra(2, processo="2"))
    assert valor(con, "select sum(vl_estimado_brl) from tb_silver_compras") == 1000
    assert valor(con, "select vl_estimado_informado_brl from tb_silver_compras where st_valor_suspeito") == 3_600_000_000


def test_compras_diferentes_do_mesmo_sistema_nao_sao_repetidas(con):
    rodar(con, compra(1), compra(2))
    assert valor(con, "select count(*) from tb_silver_compras where st_valida") == 2


def test_so_disputa_no_prazo_e_sem_suspensao_fica_aberta(con):
    rodar(con, compra(1, processo="1"), compra(2, processo="2", fim="2026-12-09T09:00:00"), compra(3, processo="3", situacao="Suspensa"),
          compra(4, processo="4", modalidade="Dispensa"), compra(5, processo="5", situacao="Revogada"))
    assert valor(con, "select string_agg(right(id_compra_pk, 6), ',') from tb_gold_disputas_abertas") == "1/2026"


def test_insight_e_painel_mostram_o_mesmo_valor(con, tmp_path):
    lista, r = rodar(con, compra(7, valor=2_500_000))
    assert lista[0]["cd"] == "prazo" and lista[0]["destaque"] == "R$ 2,5 milhões"
    painel.publicar(con, lista, r, tmp_path / "painel")
    dados = json.loads((tmp_path / "painel/dados.json").read_text(encoding="utf-8"))
    assert dados["insights"][0]["destaque"] == "R$ 2,5 milhões"
    assert dados["disputas"]["linhas"][0][dados["disputas"]["colunas"].index("vl_estimado_brl")] == 2_500_000


def test_sem_dados_suficientes_nao_inventa_insight(con):
    lista, _ = rodar(con, compra(1, valor=0))
    assert lista == []


def test_teste_reprovado_desfaz_a_carga(con):
    rodar(con, compra(1))
    with pytest.raises(RuntimeError, match="valor negativo"):
        rodar(con, compra(2, valor=-5))
    assert valor(con, "select count(*) from tb_bronze_compras") == 1
    assert valor(con, "select count(*) from tb_silver_compras") == 1


def test_descricao_nao_e_guardada(con):
    rodar(con, compra(1, texto="medicamento para o paciente Fulano de Tal"))
    assert "Fulano" not in str(con.execute("from tb_bronze_compras").fetchall())


def test_coleta_incompleta_falha():
    def consulta(tipo, modalidade, inicio, fim, pagina=1):
        return {"data": [{}], "totalRegistros": 60, "totalPaginas": 2} if modalidade == 6 else {"data": [], "totalRegistros": 0, "totalPaginas": 0}
    with pytest.raises(RuntimeError, match="coleta incompleta"):
        api.buscar("atualizacao", date(2026, 12, 1), date(2026, 12, 1), consulta)


def test_api_instavel_e_consultada_de_novo(monkeypatch):
    class Resposta:
        def __init__(self, codigo): self.status_code = codigo
        def json(self): return {"data": [], "totalRegistros": 0, "totalPaginas": 0}
    respostas = [Resposta(503), Resposta(429), Resposta(200)]
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: respostas.pop(0))
    api.consultar("atualizacao", 6, date(2026, 12, 1), date(2026, 12, 1), espera=0)
    assert respostas == []


@pytest.mark.parametrize("texto, esperado", [
    ("[Portal] - Registro de preços para aquisição de MEDICAMENTOS", "Saúde"),
    ("Execução da obra de reforma da unidade de saúde", "Obras e engenharia"),
    ("Aquisição de gêneros alimentícios para a merenda", "Alimentação"),
    ("Licença de software de gestão da frota", "Tecnologia"),
    ("Aquisição de cadeiras", "Material e mobiliário"),
    ("xyz", "Outros"),
])
def test_categoria(texto, esperado):
    assert categoria(texto) == esperado


@pytest.mark.parametrize("v, texto", [(None, "não informado"), (950, "R$ 950"), (1_409_605_000, "R$ 1,4 bilhão"), (265e6, "R$ 265 milhões"), (45_774, "R$ 46 mil")])
def test_valor_por_extenso(v, texto):
    assert insights.reais(v) == texto


def test_nome_do_orgao():
    assert insights.nome("MUNICIPIO DE SAO MATEUS") == "Município de São Mateus"
    assert insights.nome("CAMARA MUNICIPAL (GUACUI)", ["Guaçuí"]) == "Câmara Municipal (Guaçuí)"
