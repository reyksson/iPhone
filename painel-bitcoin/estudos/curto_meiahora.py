"""Momentum intradiário de meia hora (como em Shen, Urquhart e Wang, 2022): o retorno do dia (UTC) até 23:30 ou o da
primeira meia hora decide a posição na última meia hora. Uma operação por dia, entrada 23:30 e saída 24:00 UTC."""
import json, numpy as np
K = np.array(json.load(open("dados/BTC_5.json"))); t = K[:, 0].astype(int); c = K[:, 4]
dia = t // 86400; seg = t % 86400; out = []
for d in np.unique(dia)[1:-1]:
    ix = np.where(dia == d)[0]
    if len(ix) < 280: continue
    S = dict(zip(seg[ix], ix)); a = S.get(0); b = S.get(1800); e = S.get(84600); f = S.get(86100)
    if None in (a, b, e, f): continue
    p0 = K[a, 1]; out.append((d, np.sign(c[b] / p0 - 1), np.sign(c[e] / p0 - 1), c[f] / c[e] - 1))
D = np.array(out); n = len(D); cut = int(n * .7)
for nome, col in (("primeira meia hora", 1), ("dia até 23:30", 2)):
    for tx in (0.001, 0.0005, 0.0002, 0):
        g = D[:, col] * D[:, 3] - 2 * tx
        e, v = np.prod(1 + g[:cut]) - 1, np.prod(1 + g[cut:]) - 1
        print(f"{nome:20s} taxa {tx:.2%}: escolha {e:+7.1%} · validação {v:+7.1%} · ganho bruto médio {np.mean(D[:,col]*D[:,3])*1e4:+.1f} pb · {n} dias")
