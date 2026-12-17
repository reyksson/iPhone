import json, math, statistics as st, time
from scipy.stats import spearmanr
K = json.load(open("../est/dados/BTC_1440.json")); K = [x for x in K if x[0] >= 1640995200 - 200 * 86400]
dia = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t))
def serie(f, campo, soma=False):
    out = {}
    for r in json.load(open(f)):
        v = r.get(campo)
        if v is None: continue
        d = r["d"][:10]
        if soma: out[d] = out.get(d, 0) + float(v)
        else: out.setdefault(d, []).append(float(v))
    return {d: (v if soma else sum(v) / len(v)) for d, v in out.items()}
ETF = serie("etf-flow-btc.json", "etfFlow"); CDD = serie("cdd.json", "cdd"); FUN = serie("funding-rate.json", "fundingRate")
OI = {}
for r in json.load(open("open-interest-futures.json")):
    OI[r["d"][:10]] = sum(float(v) for k, v in r.items() if k not in ("d", "unixTs") and v not in (None, ""))
D = [dia(x[0]) for x in K]; C = [x[4] for x in K]; H = [x[2] for x in K]; L = [x[3] for x in K]; V = [x[5] for x in K]; n = len(K)
def janela(M, i, k, lag=1):
    v = [M.get(D[j]) for j in range(i - lag - k + 1, i - lag + 1)]
    return None if any(x is None for x in v) else v
F = {}
for i in range(200, n):
    f = {}
    e = [ETF.get(D[j], 0 if D[j] > "2024-01-11" else None) for j in range(i - 7, i)]; f["ETF: entrada líquida 7 dias (+)"] = None if None in e else sum(e)
    a, b = janela(CDD, i, 7), janela(CDD, i, 180); f["CDD: 7d vs 180d (−)"] = -math.log(st.mean(a) / st.mean(b)) if a and b else None
    u = janela(FUN, i, 7); f["Financiamento 7d (− contrário)"] = -st.mean(u) if u else None
    o = janela(OI, i, 8); f["Contratos em aberto: variação 7d (?)"] = o[-1] / o[0] - 1 if o else None
    if o and u: f["Combustível: OI subindo, preço caindo, financ. negativo (+)"] = 1.0 if (o[-1] > o[0] and C[i] < C[i - 7] and st.mean(u) < 0) else 0.0
    j0 = min(range(i - 89, i + 1), key=lambda j: L[j]); pv = sum((H[j] + L[j] + C[j]) / 3 * V[j] for j in range(j0, i + 1)); vv = sum(V[j0:i + 1])
    f["VWAP ancorado no fundo de 90d: preço acima (+)"] = C[i] / (pv / vv) - 1 if vv else None
    lo, hi = min(L[i - 89:i + 1]), max(H[i - 89:i + 1]); nb = 40; hist = [0] * nb
    for j in range(i - 89, i + 1):
        tp = (H[j] + L[j] + C[j]) / 3; hist[min(nb - 1, int((tp - lo) / (hi - lo) * nb))] += V[j]
    poc = lo + (max(range(nb), key=lambda b: hist[b]) + .5) * (hi - lo) / nb
    f["Perfil de volume 90d: preço acima do POC (+)"] = C[i] / poc - 1
    m20 = min(L[i - 20:i]); f["Varrida de fundo: fura mínima de 20d e fecha acima, volume alto (+)"] = 1.0 if (L[i] < m20 and C[i] > m20 and V[i] > st.mean(V[i - 20:i])) else 0.0
    clv = lambda j: ((C[j] - L[j]) - (H[j] - C[j])) / (H[j] - L[j]) if H[j] > L[j] else 0
    f["Aproximação do CVD 14d (fechamento na vela × volume) (+)"] = sum(clv(j) * V[j] for j in range(i - 13, i + 1)) / sum(V[i - 13:i + 1])
    F[i] = f
nomes = list(F[200].keys()) + ["Combustível: OI subindo, preço caindo, financ. negativo (+)"]
nomes = list(dict.fromkeys(nomes))
print("Correlação de postos (IC) entre o sinal e o retorno seguinte. t aproximado com amostras independentes = n/h.")
print("Escolha = até 70% das datas com dado; validação = 30% finais.\n")
for nm in nomes:
    idx = [i for i in F if F[i].get(nm) is not None and i + 30 < n]
    if len(idx) < 100: continue
    c = idx[int(len(idx) * .7)]
    linha = f"{nm[:62]:62s} {D[idx[0]]}→ n={len(idx)}"
    for h in (1, 7, 30):
        for parte, sel in (("esc", [i for i in idx if i < c]), ("val", [i for i in idx if i >= c])):
            x = [F[i][nm] for i in sel]; y = [math.log(C[i + h] / C[i]) for i in sel]
            ic = spearmanr(x, y).statistic; t = ic * math.sqrt(len(sel) / h)
            linha += f" | {h:>2}d {parte} {ic:+.2f} (t{t:+.1f})"
    print(linha)
print("\nEventos (varrida e combustível): retorno médio depois do evento x média de todos os dias")
for nm in ("Varrida de fundo: fura mínima de 20d e fecha acima, volume alto (+)", "Combustível: OI subindo, preço caindo, financ. negativo (+)"):
    idx = [i for i in F if F[i].get(nm) is not None and i + 30 < n]; ev = [i for i in idx if F[i][nm] == 1]
    for h in (7, 30):
        r = [C[i + h] / C[i] - 1 for i in ev]; b = [C[i + h] / C[i] - 1 for i in idx]
        print(f"  {nm[:40]} {h}d: {len(ev)} eventos, média {st.mean(r):+.1%}, positivos {sum(x>0 for x in r)/len(r):.0%} | todos os dias {st.mean(b):+.1%}, positivos {sum(x>0 for x in b)/len(b):.0%}")
json.dump({str(i): F[i] for i in F}, open("feat.json", "w"))
