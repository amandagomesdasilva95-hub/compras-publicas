"""Transforma a descrição livre da compra em uma categoria.

Vale o assunto citado primeiro: em "reforma da unidade de saúde", a compra é uma obra.
"""
import re
import unicodedata

REGRAS = [
    ("Saúde", r"medicament|\bmedic[oa]s?\b|hospital|saude|odontolog|farmac|cirurg|laborator|exames?\b|vacina|enfermag|ambulancia|ortopedi|\bprotese|paciente|clinic|insumos? .*diabet|\bfraldas?\b|curativ|\bopme\b|seringa|terapeutic|reagente|oncolog|protese|\d ?mg\b|comprimidos?\b|capsulas?\b|\bagulha"),
    ("Alimentação", r"aliment|merenda|refeic|hortifrut|\bcarnes?\b|cestas? basicas?|coffee|\bbuffet|lanche|agua mineral|\bcafe\b|padaria|\bpaes\b|marmit|generos"),
    ("Cultura, esporte e eventos", r"\bshows?\b|artistic|artista|\bband[ao]s?\b|cantor|\beventos?\b|festa|festiv|cultur|musical|palco|sonorizac|esport|arbitragem|carnaval|natal\b|natalin|reveillon|apresentac"),
    ("Tecnologia", r"software|informatic|\btic?\b|tecnologia da informac|licenc.{0,25}(uso|software|microsoft)|licenciament|computador|notebook|servidor(es)? de|internet|sistema.{0,30}(gestao|informatiz|integrad|web)|\bnuvem\b|\bcloud\b|datacenter|computacional|videomonitor|impressora|telefon|telecom|link de dados|certificado digital|tablets?\b"),
    ("Veículos e transporte", r"veicul|combusti|gasolina|diesel|\bpneus?\b|\bfrota|transporte|onibus|caminh|maquinas? pesad|retroescavad|passagens|automotiv|motociclet|lubrificant|tratores|\btrator\b|fretament"),
    ("Obras e engenharia", r"\bobras?\b|engenharia|construc|paviment|reforma|drenagem|edificac|saneamento|asfalt|retrofit|recapeament|ponte\b|muro\b|iluminac|calcament|concret|projetos? (basico|executiv)|arquitet|contencao|urbaniza"),
    ("Capacitação", r"\bcursos?\b|capacitac|treinament|palestr|inscric|congress|seminario|formacao (continuada|de)|workshop|instrutor"),
    ("Limpeza e manutenção", r"limpeza|higien|conservac|manutenc|residuos|\blixo|vigilancia|seguranca patrimonial|jardinag|dedetiza|portaria\b|climatizac|ar.condicionad|rocada|zelador"),
]
# palavras genéricas: só valem quando nenhum assunto específico aparece
GERAIS = [
    ("Material e mobiliário", r"mobiliari|\bmove(l|is)\b|expediente|papelaria|uniform|material|materiais|\baquisicao|equipament|utensili|ferrament|fornecimento|\blivros?\b"),
    ("Serviços profissionais", r"consultori|assessori|juridic|advocat|contabi|auditori|public(idade|acao)|imprensa|seguros?\b|locac|aluguel|servic|assinatura|leiloeir|credenciament"),
]
REGRAS, GERAIS = ([(nome, re.compile(regra)) for nome, regra in lista] for lista in (REGRAS, GERAIS))


def limpar(texto):
    """Minúsculas, sem acento, sem a marca do portal, como '[Portal de Compras Públicas] - '."""
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    texto = re.sub(r"^\s*\[[^\]]*\]\s*-?\s*", "", texto)
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def categoria(texto):
    texto = limpar(texto)
    achados = [(r.start(), nome) for nome, regra in REGRAS if (r := regra.search(texto))]
    if achados:
        return min(achados)[1]
    return next((nome for nome, regra in GERAIS if regra.search(texto)), "Outros")
