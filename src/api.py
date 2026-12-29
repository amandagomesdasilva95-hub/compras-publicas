"""Consulta a API pública do Portal Nacional de Contratações Públicas (PNCP)."""
import time
from concurrent.futures import ThreadPoolExecutor

import requests

URL = "https://pncp.gov.br/api/consulta/v1/contratacoes/"
MODALIDADES = range(1, 14)
TAMANHO = 50    # máximo aceito pela API
PARALELAS = 4   # a API é lenta; poucas consultas ao mesmo tempo para não sobrecarregar
TENTATIVAS = 5


def consultar(tipo, modalidade, inicio, fim, pagina=1, uf="ES", espera=5):
    """Uma página. Repete quando a API falha, esperando o dobro a cada vez."""
    filtro = {"dataInicial": f"{inicio:%Y%m%d}", "dataFinal": f"{fim:%Y%m%d}", "codigoModalidadeContratacao": modalidade,
              "uf": uf, "pagina": pagina, "tamanhoPagina": TAMANHO}
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(URL + tipo, params=filtro, timeout=90)
            if r.status_code == 204:  # nenhuma compra no filtro
                return {"data": [], "totalRegistros": 0, "totalPaginas": 0}
            if r.status_code == 200:
                return r.json()
            erro = f"HTTP {r.status_code}"
            if r.status_code < 500 and r.status_code != 429:
                break  # pedido inválido: repetir não resolve
        except (requests.RequestException, ValueError) as e:
            erro = type(e).__name__
        if tentativa < TENTATIVAS:
            time.sleep(espera * 2 ** (tentativa - 1))
    raise RuntimeError(f"API do PNCP falhou: {erro}, modalidade {modalidade}, página {pagina}")


def buscar(tipo, inicio, fim, consulta=consultar):
    """Todas as compras do período. tipo: 'publicacao' (histórico) ou 'atualizacao' (o que mudou)."""
    with ThreadPoolExecutor(PARALELAS) as fila:
        primeiras = list(fila.map(lambda m: (m, consulta(tipo, m, inicio, fim)), MODALIDADES))
        faltam = [(m, p) for m, r in primeiras for p in range(2, r["totalPaginas"] + 1)]
        demais = list(fila.map(lambda x: consulta(tipo, x[0], inicio, fim, x[1]), faltam))
    compras = [c for r in [r for _, r in primeiras] + demais for c in r["data"]]
    esperado = sum(r["totalRegistros"] for _, r in primeiras)
    if len(compras) < esperado:
        raise RuntimeError(f"coleta incompleta: a API informou {esperado} compras e entregou {len(compras)}")
    return compras
