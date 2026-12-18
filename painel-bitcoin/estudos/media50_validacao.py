import json, math, statistics as st, time
def sma(C, n):
    a = [math.nan] * len(C); s = 0
    for i in range(len(C)):
        s += C[i]
        if i >= n: s -= C[i - n]
        if i >= n - 1: a[i] = s / n
    return a
def bt(K, n, i0, i1, fee=.001):
    C = [x[4] for x in K]; M = sma(C, n); T = []; p = None; eq = 1; pk = 1; dd = 0
    for i in range(max(i0, n), i1):
        if p is None and C[i] > M[i] and C[i - 1] <= M[i - 1]: p = C[i]
        elif p is not None and (C[i] < M[i] or i == i1 - 1):
            r = C[i] / p - 1 - 2 * fee; T.append(r); eq *= 1 + r; pk = max(pk, eq); dd = max(dd, 1 - eq / pk); p = None
    bh = C[i1 - 1] / C[max(i0, n)] - 1
    return T, eq - 1, dd, bh
D = lambda t: time.strftime("%Y-%m", time.gmtime(t))
print("Regra: compra quando o fechamento cruza acima da média simples de n velas; vende quando fecha abaixo. Taxa 0,1% por ponta. Capital todo em cada operação.\n")
for a, tf in (("BTC", "1440"), ("ETH", "1440"), ("NEAR", "1440"), ("BTC", "720"), ("ETH", "720"), ("NEAR", "720"), ("BTC", "240"), ("ETH", "240"), ("NEAR", "240"), ("BTC", "60")):
    K = json.load(open(f"est/dados/{a}_{tf}.json")); n = len(K)
    # período fora da janela em que a regra foi vista (o relatório usou BTC diário de 05/12/2023 a 05/12/2026)
    cut = next((i for i, x in enumerate(K) if x[0] >= 1701734400), n)
    linhas = []
    for nome, i0, i1 in (("antes de dez/2023 (não visto)", 0, cut), ("dez/2023 em diante", cut, n)):
        if i1 - i0 < 120: continue
        T, r, dd, bh = bt(K, 50, i0, i1)
        if not T: continue
        w = [x for x in T if x > 0]; l = [x for x in T if x <= 0]
        linhas.append(f"  {nome:30s} {D(K[max(i0,50)][0])}→{D(K[i1-1][0])}: {len(T):3d} ops, acerto {len(w)/len(T):.0%}, regra {r:+8.0%} (queda máx {dd:.0%}) x comprar e segurar {bh:+8.0%}")
    print(a, tf, "min"); print("\n".join(linhas))
print("\nSensibilidade no BTC diário 2013→nov/2023 (não visto): retorno da regra por tamanho da média")
K = json.load(open("est/dados/BTC_1440.json")); cut = next(i for i, x in enumerate(K) if x[0] >= 1701734400)
print("  " + "  ".join(f"{n}: {bt(K, n, 0, cut)[1]:+.0%}" for n in (20, 30, 40, 50, 60, 75, 100, 150, 200)), "| comprar e segurar", f"{bt(K,50,0,cut)[3]:+.0%}")
