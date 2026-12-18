import json, math, time
def sma(C, n):
    a = [math.nan] * len(C); s = 0
    for i in range(len(C)):
        s += C[i]
        if i >= n: s -= C[i - n]
        if i >= n - 1: a[i] = s / n
    return a
def bt(K, n, i0, i1, lado, fee=.001):
    C = [x[4] for x in K]; M = sma(C, n); T = []; p = None; eq = 1; pk = 1; dd = 0
    for i in range(max(i0, n), i1):
        up = C[i] > M[i] and C[i - 1] <= M[i - 1]; dn = C[i] < M[i] and C[i - 1] >= M[i - 1]
        if p is None and (up if lado == "l" else dn): p = C[i]
        elif p is not None and ((C[i] < M[i]) if lado == "l" else (C[i] > M[i]) or i == i1 - 1) or (p is not None and i == i1 - 1):
            r = (C[i] / p - 1 if lado == "l" else p / C[i] - 1) - 2 * fee; T.append(r); eq *= 1 + r; pk = max(pk, eq); dd = max(dd, 1 - eq / pk); p = None
    return T, eq - 1, dd, C[i1 - 1] / C[max(i0, n)] - 1
D = lambda t: time.strftime("%Y-%m", time.gmtime(t))
print("Short: vende quando fecha abaixo da média de 50, recompra quando fecha acima. Taxa 0,1% por ponta, sem custo de financiamento.\n")
for a in ("BTC", "ETH", "NEAR"):
    for tf in ("1440", "720", "240"):
        K = json.load(open(f"est/dados/{a}_{tf}.json")); n = len(K); cut = next((i for i, x in enumerate(K) if x[0] >= 1701734400), n)
        for nome, i0, i1 in (("até nov/2023 (não visto)", 0, cut), ("dez/2023 → hoje", cut, n)):
            if i1 - i0 < 150: continue
            T, r, dd, bh = bt(K, 50, i0, i1, "s"); Tl, rl, _, _ = bt(K, 50, i0, i1, "l")
            w = sum(x > 0 for x in T)
            print(f"{a:4s} {tf:>5} {nome:26s} {D(K[max(i0,50)][0])}→{D(K[i1-1][0])}: short {len(T):3d} ops acerto {w/len(T):.0%} resultado {r:+7.0%} (queda máx {dd:.0%}) | compra {rl:+8.0%} | preço {bh:+7.0%}")
K = json.load(open("est/dados/BTC_1440.json")); cut = next(i for i, x in enumerate(K) if x[0] >= 1701734400)
print("\nBTC diário até nov/2023, short por tamanho da média:", "  ".join(f"{n}: {bt(K, n, 0, cut, 's')[1]:+.0%}" for n in (20, 30, 50, 75, 100, 150, 200)))
