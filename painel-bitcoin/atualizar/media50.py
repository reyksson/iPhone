"""Regra das indicações e da carteira: preço contra a média móvel simples de 50 velas (só compra).

Compra quando a vela FECHA acima da média de 50 velas, vindo de baixo; vende quando uma vela fecha abaixo dela.
Só nos tempos gráficos de 12 horas e 1 dia, de Bitcoin, Ethereum e NEAR.

Por que esta regra: foi a que o módulo "Testar estratégia" testou no Bitcoin diário (05/12/2023 a 05/12/2026: 34
operações, lucro com R$ 5.000 por operação de R$ 5.035, contra −0,86% de comprar e segurar). Ela foi conferida onde
não tinha sido vista (estudos/MEDIA50.md): BTC diário de 2013 a 2023, ETH e NEAR, 12 horas. Passou no diário e em 12h;
perdeu em 4h e 1h, por isso esses tempos não entram. Respaldo: Detzel et al. (Financial Management, 2021) mostram que a
razão entre preço e média móvel prevê o retorno diário do Bitcoin dentro e fora da amostra.

Escolhas sem teste: dividir o patrimônio em 6 partes iguais (uma por moeda e tempo gráfico) e entrar só no cruzamento.
"""
import bisect, json, time, urllib.request

N = 50; TAXA = .001; APORTE = 1000.0
ATIVOS = {"BTC": "btcusd", "ETH": "ethusd", "NEAR": "nearusd"}
TFS = (720, 1440)
PARTES = len(ATIVOS) * len(TFS)
# Combinado com o dono do app: ativação em 01/12/2026 e carteira contando desde 01/11/2026 (meia-noite de Brasília).
ATIVACAO = 1796094000; INICIO = 1793502000


def _get(u):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "spectral"}), timeout=30))
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def velas(par, tf):
    j = _get(f"https://www.bitstamp.net/api/v2/ohlc/{par}/?step={tf * 60}&limit=1000")
    try:
        return [[int(x["timestamp"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])] for x in j["data"]["ohlc"]]
    except Exception:
        return None


def media(C):
    out = [None] * len(C); s = 0.0
    for i, c in enumerate(C):
        s += c
        if i >= N: s -= C[i - N]
        if i >= N - 1: out[i] = s / N
    return out


def operacoes(K):
    """Operações da regra em velas fechadas: [(t_entrada, p_entrada, t_saida ou None, p_saida ou None)]. Tempo = fechamento da vela."""
    C = [x[4] for x in K]; M = media(C); T = []; p = None
    for i in range(N, len(C)):
        if p is None and C[i] > M[i] and C[i - 1] <= M[i - 1]: p = (i, C[i])
        elif p is not None and C[i] < M[i]: T.append((p[0], p[1], i, C[i])); p = None
    if p is not None: T.append((p[0], p[1], None, None))
    return T, M


def simula(D, t0, agora):
    """Carteira de papel com R$ 1.000 a partir de t0, entrando só em operações que começam depois de t0."""
    ev = []
    for k, (K, T) in D.items():
        tf = int(k.split("|")[1]) * 60
        for (ie, pe, isx, ps) in T:
            te = K[ie][0] + tf
            if te < t0: continue
            ev.append((te, 1, k, pe, None))
            if isx is not None: ev.append((K[isx][0] + tf, 0, k, ps, te))
    ev.sort(key=lambda e: (e[0], e[1]))
    TS = {k: ([x[0] + int(k.split("|")[1]) * 60 for x in K], [x[4] for x in K]) for k, (K, T) in D.items()}
    def preco(k, tm):
        ts, cs = TS[k]; j = bisect.bisect_right(ts, tm) - 1
        return cs[max(j, 0)]
    cx = APORTE; ab = {}; ops = []; cv = [[t0, APORTE]]
    pat = lambda: cx + sum(o["q"] * o["pa"] * (1 - TAXA) for o in ab.values())
    for tm, e, k, px, te in ev:
        for kk, o in ab.items(): o["pa"] = preco(kk, tm)
        if e:
            v = min(pat() / PARTES, cx / (1 + TAXA))
            if v < 1: continue
            cx -= v * (1 + TAXA); o = dict(k=k + "|m50", tp="m50", lado="l", te=tm, pe=px, v=round(v, 2), q=v / px, pa=px); ab[k] = o; ops.append(o)
        else:
            o = ab.pop(k, None)
            if not o: continue
            lq = o["q"] * px * (1 - TAXA); cx += lq
            o.update(ts_s=tm, ps=px, why="m50", r=round(lq - o["v"] * (1 + TAXA), 2), rp=round((lq / (o["v"] * (1 + TAXA)) - 1) * 100, 2))
            o.pop("pa", None); cv.append([tm, round(pat(), 2)])
    for k, o in ab.items(): o["pa"] = D[k][0][-1][4]
    fim = pat(); cv.append([agora, round(fim, 2)])
    return dict(sim=1, inicio=t0, aporte=APORTE, caixa=round(cx, 2), patrimonio=round(fim, 2), ts=agora, curva=cv, ops=ops)


def atualiza(caminho, agora=None):
    agora = int(agora or time.time())
    try: S = json.load(open(caminho))
    except Exception: S = None
    if not S or S.get("regra") != "m50":  # começa 30 dias antes da ativação (combinado com o dono do app), refeito com velas reais
        S = {"regra": "m50", "ativacao": ATIVACAO, "inicio": INICIO, "aovivo": agora, "aporte": APORTE, "caixa": APORTE, "ops": [], "proc": {},
             "curva": [[INICIO, APORTE]], "seq": 0}
    D, sinais = {}, {}
    for a, par in ATIVOS.items():
        for tf in TFS:
            K = velas(par, tf)
            if not K or len(K) < N + 2: continue
            K = [x for x in K if x[0] + tf * 60 <= agora]  # só velas fechadas
            T, M = operacoes(K); k = f"{a}|{tf}"; D[k] = (K, T)
            c, m, c0, m0 = K[-1][4], M[-1], K[-2][4], M[-2]
            acao = "comprar" if (c > m and c0 <= m0) else "vender" if (c < m and c0 >= m0) else "manter" if c > m else "fora"
            ult = T[-1] if T else None
            desde = (K[ult[0]][0] + tf * 60) if (ult and ult[2] is None) else None
            sinais[k] = dict(px=c, sma=round(m, 6), acao=acao, fecha=K[-1][0] + tf * 60, prox=K[-1][0] + 2 * tf * 60, desde=desde,
                             pe=ult[1] if (ult and ult[2] is None) else None)
    # ---- carteira de acompanhamento: vela fechada a vela fechada, em ordem de tempo entre todas as moedas ----
    abertas = {o["k"]: o for o in S["ops"] if "ts_s" not in o}
    pat = lambda: S["caixa"] + sum(o["q"] * o["pa"] * (1 - TAXA) for o in abertas.values())
    EV = []; MM = {}
    for k, (K, T) in D.items():
        tf = int(k.split("|")[1]) * 60; C = [x[4] for x in K]; MM[k] = media(C)
        ini = S["proc"].get(k, S["inicio"] - tf)  # sem leitura anterior: velas que fecham a partir do início da carteira
        for i in range(N, len(K)):
            if K[i][0] > ini: EV.append((K[i][0] + tf, k, i))
        S["proc"][k] = K[-1][0]
    EV.sort()
    for t, k, i in EV:
        K = D[k][0]; M = MM[k]; c, c0 = K[i][4], K[i - 1][4]; kq = k + "|m50"; o = abertas.get(kq)
        if o is not None: o["pa"] = c
        if o is None and c > M[i] and c0 <= M[i - 1]:
            v = min(pat() / PARTES, S["caixa"] / (1 + TAXA))
            if v >= 1:
                S["seq"] += 1; S["caixa"] -= v * (1 + TAXA)
                o = dict(id=S["seq"], k=kq, tp="m50", lado="l", te=t, pe=c, v=round(v, 2), q=v / c, pa=c, sma=round(M[i], 6),
                         sim=t < S.get("aovivo", 0))
                S["ops"].append(o); abertas[kq] = o; S["curva"].append([t, round(pat(), 2)])
        elif o is not None and c < M[i]:
            lq = o["q"] * c * (1 - TAXA); S["caixa"] += lq
            o.update(ts_s=t, ps=c, why="m50", r=round(lq - o["v"] * (1 + TAXA), 2), rp=round((lq / (o["v"] * (1 + TAXA)) - 1) * 100, 2))
            o.pop("pa", None); del abertas[kq]; S["curva"].append([t, round(pat(), 2)])
    p = pat()
    S["patrimonio"] = round(p, 2); S["caixa"] = round(S["caixa"], 4); S["ts"] = agora
    S["curva"] = [x for x in S["curva"] if x[0] != agora] + [[agora, round(p, 2)]]
    S["m50"] = dict(ts=agora, sinais=sinais, n=N, tfs=list(TFS))
    S["sims"] = {str(d): simula(D, agora - d * 86400, agora) for d in (90, 180, 365)}
    json.dump(S, open(caminho, "w"), ensure_ascii=False, separators=(",", ":"))
    return S


if __name__ == "__main__":
    import sys
    S = atualiza(sys.argv[1] if len(sys.argv) > 1 else "carteira.json")
    print("carteira:", S["patrimonio"], len(S["ops"]))
    for k, v in S["m50"]["sinais"].items(): print(k, v["acao"], v["px"], round(v["sma"], 4), v["desde"])
    for d, s in S["sims"].items(): print(d, "dias:", s["patrimonio"], len(s["ops"]))
