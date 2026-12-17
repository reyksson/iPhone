# Estudo: alvos e stop móvel do Spectral

Data: 17/12/2026. Scripts nesta pasta (`baixa.py` → `sinais.py` → `grade.py` → `analisa.py`, `robustez.py`, `h1.py`).

## Pergunta
Qual combinação de alvo e stop móvel teria dado o melhor resultado nas entradas do Spectral, descontadas as taxas?
Os alvos 1:2 / 1:5 / 1:10 que estavam no app vieram de um exemplo, sem estudo.

## O que a literatura mostra (e o que não mostra)
- Seguir tendência ganha com poucas altas longas e muitas perdas pequenas (retornos com assimetria positiva):
  Hurst, Ooi e Pedersen, "A Century of Evidence on Trend-Following Investing", Journal of Portfolio Management, 2017.
  Cortar o lado direito com alvo fixo vai contra essa característica.
- Stops só agregam valor quando há momento/tendência; sob passeio aleatório reduzem o retorno esperado:
  Kaminski e Lo, "When do stop-loss rules stop losses?", Journal of Financial Markets 18 (2014).
- Stops apertados perdem para manter por causa do custo de transação; stops largos se saem melhor quando há regimes:
  Lo e Remorov, "Stop-loss strategies with serial correlation, regime switching, and transaction costs", JFM 34 (2017).
- Stop em estratégias de momento reduziu as grandes perdas (ações dos EUA, 1926–2011, sem custos):
  Han, Zhou e Zhu, "Taming Momentum Crashes: A Simple Stop-Loss Strategy" (2016).
- Cripto: há evidência de tendência no Bitcoin (Rozario et al., "A Decade of Evidence of Trend Following Investing in
  Cryptocurrencies", arXiv 2020), mas sem custos e com parâmetros instáveis ano a ano.
- Não encontrei estudo acadêmico que teste alvos fixos x stop móvel em cripto. Por isso o número em si saiu do teste abaixo.

## Teste
- Dados: velas da Bitstamp. BTC, ETH e NEAR em 1h (desde jul/2023), 4h (BTC/ETH desde 2020), 12h e 1 dia
  (BTC desde 2013/2016, ETH desde 2017, NEAR desde 2022). 12 séries.
- Entradas: substituto só de preço do Spectral (os dois pilares do gráfico, 13 medidas, concordância ≥60% e confluência).
  Os pilares on-chain, sentimento, macro e notícias e a confirmação pelo tempo maior não têm histórico e ficaram de fora.
- Taxa de 0,1% em cada ponta (também testado com 0,2%). Risco de 1% por operação, teto de 25%.
- Escolha nos primeiros 70% de cada série; validação nos 30% finais, que não foram usados para escolher.
- 399 combinações: alvo fixo (1R a 12R), só stop móvel (1 a 6×dz), parcial + móvel, 3 etapas (inclui 2/5/10),
  só sinal; stop inicial de 1,5, 2,5 e 3,5 desvios; com e sem saída pelo sinal contrário.

## Resultado
| Esquema | Nota na escolha | Nota na validação | Lucro log médio (validação) | Séries positivas (val.) |
|---|---|---|---|---|
| **Escolhido: stop 1,5σ, móvel a 4×dz (6σ), sem alvo, sem saída por sinal** | 0,85 (1º de 399) | 0,69 | +0,049 | 8/12 |
| Antigo do app: 1:2/1:5/1:10 + móvel | 0,38 (325º) | 0,39 | −0,029 | 6/12 |
| Alvo fixo 1:2 | 0,48 | 0,50 | −0,010 | 8/12 |
| Só saída pelo sinal | 0,76 | 0,65 | +0,021 | 6/12 |

Por família (média da nota na validação): só móvel 0,64 · só sinal 0,63 · parcial+móvel 0,50 · alvo fixo 0,45 · 3 etapas 0,41.
Correlação entre a ordem na escolha e na validação: 0,48 (a escolha carrega informação, mas com ruído).

Robustez (validação): o escolhido continuou à frente do esquema antigo com taxa de 0,2%, com corte 50/50 e com o stop
checado no fechamento de cada vela de 1h como o app faz (jul/2023 em diante: +0,073 contra −0,131).
Vizinhos (móvel a 5σ ou 7,5σ) ficaram parecidos: o achado robusto é "sem alvo fixo, móvel largo", não o número exato.

Chegada à excursão máxima a favor antes de sair (stop 1R): 1h 25% chegam a 2R, 8% a 5R, 3% a 10R; 1 dia 36%, 17%, 8%.

## Limites
- Teste no passado não garante resultado futuro. Acerto baixo (19% a 38%): ganha com poucas operações grandes.
- O tempo gráfico de 1h perdeu dinheiro em todas as regras de saída nas três moedas (validação). Vale estudar desligá-lo.
- Entradas aproximadas (só preço); sem custo de financiamento do short; sem derrapagem além da taxa.
