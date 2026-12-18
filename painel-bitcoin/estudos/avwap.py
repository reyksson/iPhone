import json, math, statistics as st, itertools, sys
from multiprocessing import Pool
TAXA = .001
SER = [(a, tf) for a in ("BTC", "ETH", "NEAR") for tf in ("60", "240", "720", "1440")]
def sd(x):
    m = sum(x) / len(x); return (sum((v - m) ** 2 for v in x) / len(x)) ** .5
def simula(K, p, i0, i1):
    """Compra no suporte do VWAP ancorado no fundo que iniciou a pernada atual.
    N: janela para achar o fundo (menor mínima das últimas N velas); a âncora só vale se o preço já subiu ao menos 'up' σ desde o fundo.
    Entrada: mínima da vela toca o VWAP (até b σ acima) e fecha acima dele. Stop inicial: VWAP − s σ (ou mínima da vela − s σ se sl='low').
    Saída: 'trail' (móvel k σ do melhor fechamento), 'avwap' (fecha abaixo do VWAP), 'alvo' (R fixo)."""
    O = [x[1] for x in K]; H = [x[2] for x in K]; L = [x[3] for x in K]; C = [x[4] for x in K]; V = [x[5] for x in K]
    tp = [(H[i] + L[i] + C[i]) / 3 for i in range(len(K))]
    PV = [0]; PVv = [0]
    for j in range(len(K)): PV.append(PV[-1] + tp[j] * V[j]); PVv.append(PVv[-1] + V[j])
    AN = ANC[(id(K), p["N"])]; SG = SGM[id(K)]
    tr = []; i = max(i0, p["N"] + 31); pos = None
    while i < i1:
        if pos is None:
            j0 = AN[i]
            if j0 >= i - 2: i += 1; continue
            vv = PVv[i + 1] - PVv[j0]
            if vv <= 0: i += 1; continue
            aw = (PV[i + 1] - PV[j0]) / vv; sg = SG[i]
            subiu = C[i] / L[j0] - 1 >= p["up"] * sg
            if subiu and L[i] <= aw * (1 + p["b"] * sg) and C[i] > aw and C[i - 1] > aw * (1 - 0 * sg):
                pe = C[i]; base = aw if p["sl"] == "avwap" else L[i]
                SL = base * (1 - p["s"] * sg)
                if SL >= pe * .999: i += 1; continue
                R = pe - SL
                pos = dict(pe=pe, SL=SL, R=R, best=pe, j0=j0, sg=sg, t=K[i][0], i=i)
            i += 1; continue
        c = C[i]; o = pos; sair = None
        if c <= o["SL"]: sair = c
        else:
            o["best"] = max(o["best"], c)
            if p["x"] == "trail": o["SL"] = max(o["SL"], o["best"] * (1 - p["k"] * o["sg"]))
            elif p["x"] == "avwap":
                aw = (PV[i + 1] - PV[o["j0"]]) / (PVv[i + 1] - PVv[o["j0"]])
                if c < aw * (1 - p["k"] * o["sg"]): sair = c
            elif p["x"] == "alvo" and c >= o["pe"] + p["k"] * o["R"]: sair = c
        if sair is None and i == i1 - 1: sair = c
        if sair is not None:
            pnl = sair * (1 - TAXA) - o["pe"] * (1 + TAXA); dz = o["R"] / o["pe"]
            tr.append(dict(t=o["t"], r=pnl / o["R"], ret=min(.01 / dz, .25) * pnl / o["pe"], n=i - o["i"]))
            pos = None
        i += 1
    return tr
def metr(tr):
    if not tr: return dict(n=0, eR=0, lg=0, dd=0, ac=0, rr=0)
    eq = pk = 1; dd = 0
    for t in tr: eq *= 1 + t["ret"]; pk = max(pk, eq); dd = max(dd, 1 - eq / pk)
    g = [t["r"] for t in tr if t["r"] > 0]; l = [-t["r"] for t in tr if t["r"] <= 0]
    return dict(n=len(tr), eR=sum(t["r"] for t in tr) / len(tr), lg=math.log(eq), dd=dd, ac=len(g) / len(tr), rr=(st.mean(g) / st.mean(l)) if g and l else 0)
def grade():
    G = []
    for N, up, b, s, sl in itertools.product((50, 100, 200), (3, 6), (0, .5, 1), (.5, 1.5), ("avwap", "low")):
        for x, ks in (("trail", (4, 6, 9)), ("avwap", (0, 1)), ("alvo", (2, 5, 9))):
            for k in ks: G.append(dict(N=N, up=up, b=b, s=s, sl=sl, x=x, k=k))
    return G
D = {}; ANC = {}; SGM = {}
from collections import deque
def prep(K):
    L = [x[3] for x in K]; C = [x[4] for x in K]
    for N in (50, 100, 200):
        a = [0] * len(K); dq = deque()
        for i in range(len(K)):
            while dq and L[dq[-1]] >= L[i]: dq.pop()
            dq.append(i)
            while dq[0] <= i - N: dq.popleft()
            a[i] = dq[0]
        ANC[(id(K), N)] = a
    sg = [1e-2] * len(K)
    for i in range(31, len(K)): sg[i] = max(sd([C[j] / C[j - 1] - 1 for j in range(i - 29, i + 1)]), 1e-4)
    SGM[id(K)] = sg
def init():
    for a, tf in SER: D[(a, tf)] = json.load(open(f"dados/{a}_{tf}.json")); prep(D[(a, tf)])
def roda(ip):
    i, p = ip; out = {}
    for a, tf in SER:
        K = D[(a, tf)]; n = len(K); c = int(n * .7)
        out[a + "_" + tf] = [metr(simula(K, p, 0, c)), metr(simula(K, p, c, n))]
    return i, out
if __name__ == "__main__":
    G = grade(); print(len(G), flush=True)
    with Pool(4, initializer=init) as pl:
        R = dict(pl.imap_unordered(roda, list(enumerate(G)), chunksize=4))
    json.dump([dict(p=G[i], r=R[i]) for i in range(len(G))], open("grade.json", "w"))
