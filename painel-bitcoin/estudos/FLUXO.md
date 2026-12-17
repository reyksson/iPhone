# Estudo: seguir o rastro dos grandes players (fluxo, on-chain, derivativos e "smart money")

Data: 17/12/2026. Scripts: `fluxo_ic.py` (poder de previsão de cada sinal) e `fluxo_filtro.py` (filtro nas entradas do Spectral).
Dados gratuitos: bitcoin-data.com (fluxo dos ETFs à vista desde jan/2024; CDD, financiamento e contratos em aberto
desde dez/2022) e velas diárias da Bitstamp. Exchange inflow/outflow, whale ratio e saldo das baleias são pagos
(bitcoin-data.com respondeu 403) e não foram testados. CVD de verdade exige o lado agressor de cada negócio, que não
tem histórico gratuito; foi usada uma aproximação pela posição do fechamento na vela.

## Literatura
- Fluxo líquido de BTC para as corretoras não previu o retorno do BTC; o de USDT previu, sobretudo em 1 hora
  (Chi, arXiv 2411.06327, 2024). Reservas nas corretoras: relação negativa com retorno (Hoang e Baur, SSRN 3902504).
- Grandes transferências: efeito inconclusivo no total, aparece só por tamanho e motivo (Ante e Fiedler, Finance
  Research Letters, 2021); efeito curto, mais forte no mesmo período (arXiv 2602.08429); alertas de baleia geram 24 h de
  volatilidade (Fed da Filadélfia WP 26-42).
- ETFs: fluxo explica o nível do preço (Mazur e Polyzos, 2025), mas estudo de mercado achou que o fluxo segue o preço
  e quase não prevê os 5 dias seguintes (DWF Labs, 2026; sem revisão por pares).
- Financiamento negativo antes de altas: só relatório de mercado (K33, 6 episódios). Sem estudo acadêmico de previsão.
- Fluxo de ordens (CVD, livro, iceberg): prevê movimentos de segundos a minutos (Cont, Kukanov e Stoikov, 2014, e
  trabalhos em cripto); fraco em horizontes maiores.
- Order blocks, FVG, perfil de volume, VWAP ancorado: nenhum estudo acadêmico; um teste com zonas placebo não achou
  vantagem nos FVG.

## Resultado no BTC diário (IC = correlação de postos com o retorno seguinte; escolha 70% / validação 30%)
| Sinal | 7 dias (esc / val) | 30 dias (esc / val) | Leitura |
|---|---|---|---|
| ETF: entrada líquida 7 dias | +0,04 / +0,18 | +0,10 / +0,24 | mesmo sinal nos dois períodos, não significativo (t ≤ 1,2) |
| Financiamento 7d (contrário) | +0,03 / +0,16 | +0,15 / +0,12 | idem; já está no app |
| Combustível (OI sobe, preço cai, financ. negativo) | +0,07 / +0,09 | +0,02 / +0,15 | 25 eventos: +2,5% em 7d contra +0,8% da média |
| Contratos em aberto 7d | −0,08 / +0,07 | +0,01 / +0,08 | sem direção estável |
| CDD 7d x 180d | −0,08 / +0,01 | −0,06 / +0,03 | nada |
| VWAP ancorado no fundo de 90d | +0,02 / −0,01 | +0,03 / −0,04 | nada |
| Perfil de volume (acima do POC) | +0,02 / +0,03 | −0,02 / +0,05 | nada |
| Varrida de fundo com volume | +0,05 / −0,18 | +0,00 / −0,14 | contrário ao esperado na validação (1d: t −3,2) |
| Aproximação do CVD 14d | +0,07 / −0,04 | +0,07 / +0,08 | nada |

Filtro nas entradas do Spectral (BTC, desde jan/2024, saída nova): nenhum filtro aumentou o lucro total.
O filtro do ETF melhorou o ganho por operação e o rebaixamento em 4h e 12h, mas cortou metade das operações e piorou no diário.

## Conclusão
Nada disso mostrou ganho significativo no diário com os dados disponíveis. O candidato mais consistente é o fluxo dos
ETFs como mais um indicador de peso baixo no pilar de fluxo, não como trava. Limiares como whale ratio 0,45/0,55,
stop 1% a 2% abaixo do pavio e realizar 50% no VAH não têm base encontrada.
Limites: 2 a 4 anos de dados, um só ativo, poucos eventos; amostras sobrepostas; dados pagos não testados.
