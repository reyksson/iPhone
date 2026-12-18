# Estudo: preço contra a média móvel simples de 50 velas (18/12/2026)

Origem: o módulo "Testar estratégia" recebeu "VWAP ancorado de suporte" e, como não calcula VWAP, aproximou pela média de
50 dias. `media50_reproduz.py` roda o mesmo motor do app e reproduz o relatório exato (BTC diário de 05/12/2023 a
05/12/2026: 34 operações, 8 acertos, ganho médio +19,90%, perda média −2,25%, maior lucro +50,58% em 11/10/2024):
compra quando o fechamento cruza acima da média simples de 50 dias; vende quando fecha abaixo.

Validação (`media50_validacao.py`; Bitstamp, taxa de 0,1% por ponta, todo o capital em cada operação):
| Série | Período não visto | Regra | Comprar e segurar |
|---|---|---|---|
| BTC diário | 2013 → nov/2023 | +93.678% (queda máx. 51%) | +33.009% |
| ETH diário | 2017 → nov/2023 | +1.499% | +662% |
| BTC 12h | 2016 → nov/2023 | +27.626% | +11.001% |
| ETH 12h | 2017 → nov/2023 | +8.105% | +653% |
| BTC 4h | 2020 → nov/2023 | +88% | +272% (perdeu) |
| BTC 1h | dez/2023 → hoje | −80% | +5% (perdeu) |
Tamanho da média no BTC diário 2013–2023: 20 a 150 velas, todos acima de comprar e segurar (resultado não depende do 50).
Acerto de 20% a 30%: ganha nas altas longas e perde pouco muitas vezes.

Literatura: Detzel, Liu, Strauss, Zhou e Zhu (Financial Management, 2021): razão preço/média móvel prevê o retorno diário
do Bitcoin dentro e fora da amostra (resultados brutos de custos). Estudo amplo em Annals of Operations Research
(doi 10.1007/s10479-019-03357-1) não achou previsibilidade no Bitcoin no período mais recente.

Aplicado no app: 12 horas e 1 dia; BTC, ETH e NEAR; só compra. Escolhas sem teste: 1/6 do patrimônio por entrada
e entrada só no cruzamento. Carteira combinada com o dono: ativação em 01/12/2026, contando desde 01/11/2026.

## Short espelhado (18/12/2026)
Vende a descoberto quando fecha abaixo da média de 50 e recompra quando fecha acima (`media50_short.py`, taxa de 0,1%,
sem custo de financiamento). 12h e 1 dia: lucro nas 12 combinações (3 moedas × 2 tempos × 2 períodos), por exemplo BTC
diário 2013–2023 +169% (queda máx. 62%), ETH 12h 2017–2023 +979%, ETH diário dez/2023–hoje +354%. 4h: perdeu em 3 de 6.
Médias de 20 a 200 no BTC diário: todas positivas. Aplicado no app junto com a compra, em 12h e 1 dia.
