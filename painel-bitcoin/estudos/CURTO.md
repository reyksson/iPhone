# Estudo: operar BTC em 5 e 15 minutos

Data: 26/12/2026. Scripts: `baixa5m.py` (velas), `curto.py` (37 regras), `curto_meiahora.py` (momentum de meia hora).
Dados: velas de 5 minutos do BTC/USD na Bitstamp, de 24/12/2023 a 26/12/2026 (316 mil velas); as de 15 minutos são
agregadas a partir delas. Escolha nos primeiros 70% (até 31/01/2026), validação nos 30% finais, sem ajuste.
Posição decidida no fechamento da vela e mantida até o fechamento seguinte. Taxas testadas por lado: 0,1% (corretora
à vista, tomador), 0,05% (futuros, tomador), 0,02% (ordem limitada, criador) e zero. Sem derrapagem: na prática o
resultado seria pior.

## O que a literatura mostra
- Day traders: no mercado de minicontratos do Brasil, 97% dos que insistiram por mais de 300 pregões perderam dinheiro
  (Chague, De-Losso e Giovannetti, "Day trading for a living?", 2019/2020). Em Taiwan, menos de 1% dos day traders
  teve lucro previsível depois das taxas (Barber, Lee, Liu e Odean, 2014).
- Regras técnicas em dados de minutos do Bitcoin mostram algum poder antes dos custos (Corbet, Eraslan, Lucey e
  Sensoy, Finance Research Letters, 2019), mas o ganho por operação é pequeno perto da taxa.
- Momentum intradiário de meia hora no Bitcoin (Shen, Urquhart e Wang, Financial Review, 2022): retorno do começo do
  dia prevendo o fim. Aqui, em 2024 a 2026, não se repetiu.
- Fluxo de ordens (livro, CVD) prevê segundos a minutos (Cont, Kukanov e Stoikov, 2014), mas exige dados de negócio a
  negócio que não temos e execução automática, fora do alcance de um app de indicações.

## Resultado
- Ganho bruto médio por operação entre −17 e +5 centésimos de ponto percentual (pb) em quase todas as regras. A ida e
  volta custa 20 pb com taxa de 0,1% e 4 pb com 0,02%.
- Com 0,1% por lado: as 37 regras perderam no período de escolha, nos dois tempos gráficos (−54% a −100%).
- Com 0,02% por lado: nenhuma ganhou no período de escolha; a melhor (média de 200 só compra, 15 min) empatou e perdeu
  25% na validação.
- Algumas regras de tendência em 15 min (momentum de 48 velas, rompimento de 50 e 100 velas) ganharam na validação,
  que foi um período de queda de 42% do BTC, mas tinham perdido no período de escolha: é sorte do período, não regra.
- Momentum de meia hora: −78% (escolha) e −50% (validação) com 0,1%; ganho bruto de −0,3 a +1,0 pb.
- Sem taxa, várias regras ganham: a vantagem existe, mas é menor que o custo de operar.

## Conclusão
Nenhuma combinação testada sustenta indicações em 5 ou 15 minutos para o usuário do app. O estudo não cobre fluxo de
ordens de alta frequência, ordens limitadas com fila nem derrapagem, e usa só uma corretora e três anos.
Limite técnico do app: a página não busca dados de fora; os dados chegam pela tarefa de hora em hora, o que deixaria
uma indicação de 5 minutos atrasada em até 12 velas.
