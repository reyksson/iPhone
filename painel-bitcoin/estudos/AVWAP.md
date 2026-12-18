# Estudo: compra no suporte do VWAP ancorado no fundo da pernada (18/12/2026)

Script: `avwap.py`. Velas da Bitstamp (BTC, ETH, NEAR; 1h, 4h, 12h, 1 dia), taxa de 0,1% por ponta, risco de 1% por operação.
576 combinações: fundo = menor mínima das últimas 50/100/200 velas; pernada válida se o preço já subiu 3 ou 6 desvios;
entrada quando a mínima toca o VWAP (até 0, 0,5 ou 1 desvio acima) e fecha acima; stop 0,5 ou 1,5 desvio abaixo do VWAP
ou da mínima; saída por stop móvel, fechamento abaixo do VWAP ou alvo fixo. Escolha nos primeiros 70%, validação nos 30% finais.

Resultado: na escolha, a melhor regra lucrou nas 12 séries; na validação, só em 4 de 12 (lucro log médio −0,03).
Só 176 das 576 combinações tiveram lucro médio na validação (mediana −0,017). Funcionou no BTC 12h e diário e no NEAR
12h e diário; perdeu em todos os tempos do ETH e em 1h e 4h de todas as moedas. Acerto de 9% a 20%.
A relação ganho médio ÷ perda média (o "1 : 8,8" do módulo de teste) chega a 1:143 com 2 acertos: não mede lucro.
O módulo "Testar estratégia" do app não calcula VWAP ancorado; ele aproxima com outro indicador.
