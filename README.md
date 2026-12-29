<img src="imagens/faixa.png" width="100%" alt="Compras públicas. Dados reais, do portal do governo ao insight.">

# Compras públicas do Espírito Santo

[![Pipeline](https://github.com/amandagomesdasilva95-hub/compras-publicas/actions/workflows/pipeline.yml/badge.svg)](https://github.com/amandagomesdasilva95-hub/compras-publicas/actions/workflows/pipeline.yml)

Pipeline que consulta o portal oficial de compras do governo a cada 6 horas, trata os dados e diz a uma empresa fornecedora **onde vender, por quanto e até quando**.

### [Abrir o painel](https://amandagomesdasilva95-hub.github.io/compras-publicas/)

[![Página de insights do painel](imagens/painel.png)](https://amandagomesdasilva95-hub.github.io/compras-publicas/)

> **Dados reais e públicos**, do [Portal Nacional de Contratações Públicas (PNCP)](https://pncp.gov.br), publicados desde julho de 2026.

## O problema

Uma empresa que quer vender ao governo precisa acompanhar centenas de órgãos, com prazos curtos e editais em textos longos. O portal mostra as compras, mas não diz quais merecem atenção.

| Pergunta de quem vende | Insight que o pipeline entrega |
|---|---|
| Onde ainda dá tempo de participar? | Disputas que encerram em 7 dias, com valor e link do edital |
| Que preço preciso alcançar? | Queda mediana entre o valor estimado e o contratado, por categoria |
| O que está sendo mais comprado? | Categorias que cresceram ou caíram em 30 dias |
| Quais órgãos acompanhar? | Os 10 compradores que mais abrem disputas |
| Onde posso perder tempo? | Categorias com mais disputas suspensas, revogadas ou anuladas |
| Posso confiar no total? | Compras publicadas em dobro, retiradas da soma |

Cada insight traz o número, por que importa, o que fazer e o limite da conclusão. Quando não há dados suficientes, ele não aparece.

## Como funciona

```mermaid
flowchart LR
    A[API do PNCP<br>a cada 6 horas] --> B[Bronze<br>todas as versões]
    B --> S[Silver<br>versão atual,<br>sem repetição]
    S --> G[Gold<br>regras de negócio]
    G --> Q{Testes}
    Q -->|aprovado| I[Insights<br>e painel]
    Q -->|reprovado| X[Desfaz<br>e avisa]
    I ~~~ E[" "]:::oculto ~~~ F[" "]:::oculto
    classDef oculto fill:none,stroke:none
```

| Problema real da fonte | Como o pipeline resolve |
|---|---|
| A API falha ou demora | Até cinco tentativas, com espera crescente |
| Os dados vêm em páginas de 50 compras | Busca todas e confere o total informado. Se faltar alguma, a carga para |
| Uma compra muda depois de publicada | Busca só o que mudou desde a última execução e guarda cada versão |
| **A mesma compra é publicada por dois sistemas** | Compara nome do órgão, processo e valor, e mantém um registro só |
| O número do processo muda de formato (`61.925/2026` e `61925/2026`) | Padroniza antes de comparar |
| O assunto vem em texto livre | Regras transformam a descrição em 11 categorias |
| **Valor digitado errado**, como R$ 3,6 bilhões para um contrato de R$ 60 mil | Sinaliza quando o estimado é 100 vezes maior que o contratado e tira da soma |
| Valor zerado | Tratado como "não informado", fora das contas de valor |
| A execução falha no meio | Tudo ou nada: o banco volta ao estado anterior |

**Privacidade:** a descrição da compra às vezes cita pessoas, como pacientes. O pipeline usa o texto para definir a categoria e não o guarda.

## Resultado

Primeira carga, com dados de 1º de julho a 29 de dezembro de 2026:

| Medida | Resultado |
|---|---|
| Compras recebidas | 15.131, de 421 órgãos nos 78 municípios |
| Publicadas em dobro e retiradas da soma | 495, no valor de R$ 1,4 bilhão |
| Com valor suspeito, fora das contas de valor | 48 |
| Pregões e concorrências válidos | 4.661, no valor estimado de R$ 15,3 bilhões |

**O que os dados mostraram nessa data:**

- **Prazo:** 59 disputas encerravam em 7 dias e somavam R$ 612 milhões.
- **Preço:** metade das disputas fechou pelo menos 25% abaixo do valor estimado. A queda vai de 14% em serviços profissionais a 32% em cultura, esporte e eventos.
- **Clientes:** 10 de 262 órgãos abriram 30% das disputas dos últimos 90 dias.

**Recomendação para quem vende ao governo:** acompanhar primeiro esses 10 órgãos e só entrar em disputas em que a margem suporte a queda típica da categoria. Os números atuais estão no [painel](https://amandagomesdasilva95-hub.github.io/compras-publicas/).

## Tabelas

| Tabela | Granularidade (1 linha por) |
|---|---|
| `tb_bronze_compras` | versão recebida de cada compra |
| `tb_silver_compras` | compra, na versão atual, com os problemas sinalizados |
| `tb_gold_disputas` | pregão ou concorrência válida |
| `tb_gold_disputas_abertas` | disputa que ainda aceita proposta |
| `tb_gold_quedas_preco`, `tb_gold_demandas`, `tb_gold_interrupcoes` | categoria |
| `tb_gold_compradores` | órgão comprador, nos últimos 90 dias |
| `tb_gold_repetidas` | município |
| `tb_gold_insights` | insight e execução, para comparar com a semana anterior |
| `tb_controle_execucoes` | execução |

## Testes

- **25 testes no código:** execução repetida, mudança de versão, compra em dois sistemas, prazo, API instável, coleta incompleta, privacidade e categorias.
- **8 testes nos dados, a cada execução:** o painel só é atualizado se todos passarem.

## Limites

- O valor estimado é definido pelo órgão. Em registro de preços, é um teto, não uma compra garantida.
- Itens sem vencedor reduzem o valor contratado, então parte da queda de preço pode não ser desconto.
- As categorias vêm de regras de texto e podem errar em casos isolados.
- O histórico começa em julho de 2026. Ainda não dá para separar mudança real de efeito de época do ano.

## Código

| Arquivo | Função |
|---|---|
| [`src/api.py`](src/api.py) | Consulta a API, com páginas e novas tentativas |
| [`src/classificar.py`](src/classificar.py) | Categoria a partir da descrição |
| [`src/bronze.py`](src/bronze.py) | Grava as versões novas |
| [`sql/`](sql) | Silver e gold, em SQL |
| [`src/insights.py`](src/insights.py) | Regras e textos dos insights |
| [`src/qualidade.py`](src/qualidade.py) | Testes nos dados |
| [`src/painel.py`](src/painel.py), [`painel/`](painel/index.html) | Dados e páginas do painel |
| [`src/pipeline.py`](src/pipeline.py) | Executa tudo na ordem |

## Como executar

```bash
pip install -r requirements.txt
python src/pipeline.py
python -m http.server -d saida/painel
```

Depois, abra `http://localhost:8000`. A primeira execução parte do histórico em `dados/historico.parquet`.

**Tecnologias:** Python, SQL, DuckDB, API REST, pytest, JavaScript, GitHub Actions e GitHub Pages.

Projeto de **Amanda Gomes** · [Portfólio](https://github.com/amandagomesdasilva95-hub)
