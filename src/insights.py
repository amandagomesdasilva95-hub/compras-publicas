"""Escreve os insights a partir das tabelas gold. Cada um diz o que aconteceu, por que importa e o que fazer.

Um insight só aparece quando os dados passam do mínimo definido na regra.
"""
import re


def num(v, casas=0):
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(v):
    return num(100 * v) + "%"


def reais(v):
    if v is None:
        return "não informado"
    v = float(v)
    for corte, nome in ((1e9, "bilhões"), (1e6, "milhões"), (1e3, "mil")):
        if v >= corte:
            casas = 1 if corte > 1e3 and v / corte < 100 else 0
            texto = num(v / corte, casas)
            return f"R$ {texto} {nome[:-3] + 'ão' if nome != 'mil' and v / corte < 2 else nome}"
    return "R$ " + num(v)


ACENTOS = {p.upper().translate(str.maketrans("ÁÂÃÇÉÊÍÓÔÕÚ", "AAACEEIOOOU")): p for p in (
    "Município Municípios São Rio Sul Secretaria Saúde Educação Fundação Inovação Câmara Instituto Espírito Consórcio Público Pública Região "
    "Serviço Autônomo Água Ciência Tecnologia Previdência Assistência Ministério Polícia Militar Civil Penitenciário Trânsito Justiça "
    "Tribunal Eleitoral Trabalho Conselho Regional Habitação Agricultura Defesa Agropecuária Companhia Empresa Associação Gestão "
    "Administração Segurança Universidade Superintendência Agência Infraestrutura Meio Ambiente Hídricos Turismo").split()}


def nome(texto, extras=()):
    """'MUNICIPIO DE SAO MATEUS' vira 'Município de São Mateus'. extras: nomes com acento, como os dos municípios."""
    acentos = ACENTOS | {p.upper().translate(str.maketrans("ÁÂÃÇÉÊÍÓÔÕÚ", "AAACEEIOOOU")): p for e in extras for p in e.split() if len(p) > 3}
    def palavra(p):
        if p in ("DE", "DO", "DA", "DOS", "DAS", "E", "EM"):
            return p.lower()
        return acentos.get(p) or (p.capitalize() if len(p) > 3 or p in ("SAO", "RIO", "SUL") else p)
    return re.sub(r"\w+", lambda m: palavra(m[0]), " ".join(texto.split()))


def prazo(con):
    qt, valor, total, abertas = con.execute("""select count(*) filter (st_encerra_em_7_dias), sum(vl_estimado_brl) filter (st_encerra_em_7_dias),
        sum(vl_estimado_brl), count(*) from tb_gold_disputas_abertas""").fetchone()
    if not qt or not valor:
        return None
    return dict(cd="prazo", tema="Prazo", valor=float(valor), destaque=reais(valor),
                titulo=f"{num(qt)} disputas encerram nos próximos 7 dias e somam {reais(valor)}",
                importa=f"São {pct(qt / abertas)} das {num(abertas)} disputas que ainda aceitam proposta. Depois do prazo, não há como participar.",
                fazer="Comece pelas maiores, na página Oportunidades. Se não der tempo de preparar a documentação, descarte agora e foque nas que encerram depois.",
                limite="O valor é o estimado pelo órgão. Em registro de preços, ele é um teto, não uma compra garantida.")


def preco(con):
    r = con.execute("select nm_categoria, pc_queda_medn, qt_disputa from tb_gold_quedas_preco order by 2 desc").fetchall()
    if len(r) < 3 or r[0][1] - r[-1][1] < 0.05:
        return None
    return dict(cd="preco", tema="Preço", valor=r[0][1], destaque=pct(r[0][1]),
                titulo=f"Em {r[0][0]}, a disputa derruba o preço em {pct(r[0][1])}. Em {r[-1][0]}, em {pct(r[-1][1])}",
                importa="Quem entra com o preço estimado perde onde a queda é grande e cede margem à toa onde ela é pequena.",
                fazer=f"Em {r[0][0]}, calcule o menor preço possível antes de entrar. Em {r[-1][0]}, comece com desconto menor.",
                limite="É a mediana: metade das disputas caiu mais, metade caiu menos. Itens sem vencedor também reduzem o valor contratado, então parte da queda pode não ser desconto.")


def demanda(con):
    r = con.execute("select nm_categoria, pc_variacao, qt_disputa_30_dias, qt_disputa_anterior_med from tb_gold_demandas order by 2 desc").fetchall()
    if len(r) < 3:
        return None
    antes, agora = sum(x[3] for x in r), sum(x[2] for x in r)
    geral = agora / antes - 1
    c, v, q, m = r[0]
    if abs(v - geral) < 0.10:
        return None
    sinal = lambda x: ("+" if x > 0 else "") + pct(x)
    if v > 0:
        destaque, titulo = sinal(v), f"{c} cresceu {pct(v)} em 30 dias, enquanto o total de disputas {'subiu' if geral > 0 else 'caiu'} {pct(abs(geral))}"
    else:
        destaque, titulo = sinal(geral), f"O total de disputas caiu {pct(-geral)} em 30 dias. {c} foi a que menos caiu, {pct(-v)}"
    return dict(cd="demanda", tema="Demanda", valor=v, destaque=destaque, titulo=titulo,
                importa=f"Em {c}, foram {num(q)} disputas nos últimos 30 dias, contra {num(m)} por mês nos três meses anteriores.",
                fazer=f"Reforce a busca de editais em {c} e reveja o esforço em {r[-1][0]}, que variou {sinal(r[-1][1])}.",
                limite="O histórico começa em julho de 2026. Ainda não dá para separar mudança real de efeito de fim de ano.")


def compradores(con):
    r = con.execute("select nm_orgao, qt_disputa, vl_estimado_brl, nm_categoria_principal from tb_gold_compradores order by 2 desc, 3 desc, 1").fetchall()
    cidades = [c for c, in con.execute("select distinct nm_municipio from tb_silver_compras").fetchall()]
    if len(r) < 20:
        return None
    parte = sum(x[1] for x in r[:10]) / sum(x[1] for x in r)
    return dict(cd="compradores", tema="Clientes", valor=parte, destaque=pct(parte),
                titulo=f"10 de {num(len(r))} órgãos abriram {pct(parte)} das disputas dos últimos 90 dias",
                importa="Acompanhar todos os órgãos custa caro. Poucos compradores frequentes dão mais chances com menos esforço.",
                fazer=f"Mantenha o cadastro em dia nestes 10 órgãos e acompanhe toda semana. {nome(r[0][0], cidades)} lidera, com {num(r[0][1])} disputas.",
                limite="Mede a quantidade de disputas, não a chance de ganhar.")


def interrupcoes(con):
    r = con.execute("select nm_categoria, pc_interrompida, qt_disputa_interrompida, qt_disputa from tb_gold_interrupcoes order by 2 desc").fetchall()
    n, t = sum(x[2] for x in r), sum(x[3] for x in r)
    if len(r) < 3 or n < 20:
        return None
    return dict(cd="interrupcoes", tema="Risco", valor=n / t, destaque=pct(n / t),
                titulo=f"{num(n)} de {num(t)} disputas foram suspensas, revogadas ou anuladas. {r[0][0]} tem a maior taxa, {pct(r[0][1])}",
                importa="Preparar proposta custa tempo. Uma disputa interrompida pode não voltar ou voltar com regras diferentes.",
                fazer=f"Em {r[0][0]}, confira a situação do edital no dia do envio e não reserve estoque ou equipe antes do resultado.",
                limite="Mostra a situação atual. Disputas que foram suspensas e já voltaram não entram na conta.")


def repetidas(con):
    r = con.execute("select nm_municipio, qt_compra_repetida, vl_repetido_brl from tb_gold_repetidas order by 3 desc").fetchall()
    if not r:
        return None
    q, v = sum(x[1] for x in r), sum(x[2] for x in r)
    return dict(cd="repetidas", tema="Dados", valor=float(v), destaque=reais(v),
                titulo=f"{num(q)} compras aparecem duas vezes no portal e inflariam o total em {reais(v)}",
                importa="A mesma compra é publicada por dois sistemas diferentes. Quem soma a base sem conferir superestima o mercado.",
                fazer="Compare órgão, número do processo e valor antes de somar ou de contar oportunidades. O pipeline já faz isso e mantém só um registro.",
                limite="A regra exige órgão, processo e valor iguais em sistemas diferentes. Repetições com valor alterado escapam.")


REGRAS = [prazo, preco, demanda, compradores, interrupcoes, repetidas]


def gerar(con):
    return [i for regra in REGRAS if (i := regra(con))]


def guardar(con, lista):
    """Guarda o número principal de cada execução, para comparar com a semana anterior."""
    con.execute("create table if not exists tb_gold_insights (cd_insight varchar, ds_titulo varchar, vl_destaque double, ts_referencia timestamp)")
    for i in lista:
        i["antes"] = (con.execute("""select ds_titulo from tb_gold_insights where cd_insight = ? and ts_referencia <= getvariable('ts_referencia') - interval 7 day
            order by ts_referencia desc limit 1""", [i["cd"]]).fetchone() or [None])[0]
        con.execute("insert into tb_gold_insights values (?, ?, ?, getvariable('ts_referencia'))", [i["cd"], i["titulo"], i["valor"]])
