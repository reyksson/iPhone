"""Regra das indicações e da carteira: preço contra a média móvel simples de 50 velas, comprado e vendido a descoberto.

Compra quando a vela FECHA acima da média de 50 velas, vindo de baixo; sai quando uma vela fecha abaixo dela e, nesse
mesmo fechamento, vende a descoberto (short); recompra quando uma vela fecha acima. O short foi conferido do mesmo jeito
(estudos/MEDIA50.md): lucrou em 12h e 1 dia nas três moedas, nos dois períodos; perdeu em 4h.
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
    """Operações da regra em velas fechadas: [(lado, i_entrada, p_entrada, i_saida ou None, p_saida ou None)].
    Cruzou para cima: sai do vendido e compra. Cruzou para baixo: sai da compra e vende a descoberto."""
    C = [x[4] for x in K]; M = media(C); T = []; p = None
    for i in range(N, len(C)):
        up = C[i] > M[i] and C[i - 1] <= M[i - 1]; dn = C[i] < M[i] and C[i - 1] >= M[i - 1]
        if p and ((p[0] == "l" and C[i] < M[i]) or (p[0] == "s" and C[i] > M[i])): T.append(p + (i, C[i])); p = None
        if p is None and (up or dn): p = ("l" if up else "s", i, C[i])
    if p is not None: T.append(p + (None, None))
    return T, M


def vale(o, c):
    """Quanto a posição vale agora, já descontada a taxa de saída. Vendido: ganha quando o preço cai."""
    if o["lado"] == "s": return o["v"] + o["q"] * (o["pe"] - c) - o["q"] * c * TAXA
    return o["q"] * c * (1 - TAXA)


def _fecha(o, t, c):
    lq = vale(o, c)
    o.update(ts_s=t, ps=c, why="m50", r=round(lq - o["v"] * (1 + TAXA), 2), rp=round((lq / (o["v"] * (1 + TAXA)) - 1) * 100, 2))
    o.pop("pa", None); return lq


def _roda(EV, D, MM, W, inicio=None):
    """Aplica a regra em ordem de tempo. W: estado da carteira (caixa, ops, abertas, curva, seq)."""
    ab = W["abertas"]; pat = lambda: W["caixa"] + sum(vale(o, o["pa"]) for o in ab.values())
    for t, k, i in EV:
        K = D[k][0]; M = MM[k]; c, c0 = K[i][4], K[i - 1][4]; kq = k + "|m50"; o = ab.get(kq)
        if o is not None: o["pa"] = c
        up = c > M[i] and c0 <= M[i - 1]; dn = c < M[i] and c0 >= M[i - 1]
        if o is not None and ((o["lado"] == "l" and c < M[i]) or (o["lado"] == "s" and c > M[i])):
            W["caixa"] += _fecha(o, t, c); del ab[kq]; o = None
        if o is None and (up or dn):
            v = min(pat() / PARTES, W["caixa"] / (1 + TAXA))
            if v >= 1:
                W["seq"] += 1; W["caixa"] -= v * (1 + TAXA)
                o = dict(id=W["seq"], k=kq, tp="m50", lado="l" if up else "s", te=t, pe=c, v=round(v, 2), q=v / c, pa=c, sma=round(M[i], 6))
                if W.get("aovivo"): o["sim"] = t < W["aovivo"]
                W["ops"].append(o); ab[kq] = o
        # curva: patrimônio a cada fechamento de vela, com as posições abertas a preço de mercado
        cv = W["curva"]
        if cv and cv[-1][0] == t: cv[-1][1] = round(pat(), 2)
        else: cv.append([t, round(pat(), 2)])
    return pat()


def _eventos(D, MM, desde):
    EV = []
    for k, (K, T) in D.items():
        tf = int(k.split("|")[1]) * 60; ini = desde(k, tf)
        for i in range(N, len(K)):
            if K[i][0] > ini: EV.append((K[i][0] + tf, k, i))
    return sorted(EV)


def simula(D, MM, t0, agora):
    """Carteira de papel com R$ 1.000 a partir de t0: só entra em cruzamentos que acontecem depois de t0."""
    W = dict(caixa=APORTE, ops=[], abertas={}, curva=[[t0, APORTE]], seq=0)
    fim = _roda(_eventos(D, MM, lambda k, tf: t0 - tf), D, MM, W)
    W["curva"].append([agora, round(fim, 2)])
    for o in W["ops"]: o.pop("id", None)
    return dict(sim=1, inicio=t0, aporte=APORTE, caixa=round(W["caixa"], 2), patrimonio=round(fim, 2), ts=agora, curva=W["curva"], ops=W["ops"])


def atualiza(caminho, agora=None):
    agora = int(agora or time.time())
    try: S = json.load(open(caminho))
    except Exception: S = None
    if not S or S.get("regra") != "m50ls":  # começa 30 dias antes da ativação (combinado com o dono do app), refeito com velas reais
        S = {"regra": "m50ls", "ativacao": ATIVACAO, "inicio": INICIO, "aovivo": agora, "aporte": APORTE, "caixa": APORTE, "ops": [], "proc": {},
             "curva": [[INICIO, APORTE]], "seq": 0}
    D, MM, sinais = {}, {}, {}
    for a, par in ATIVOS.items():
        for tf in TFS:
            K = velas(par, tf)
            if not K or len(K) < N + 2: continue
            K = [x for x in K if x[0] + tf * 60 <= agora]  # só velas fechadas
            T, M = operacoes(K); k = f"{a}|{tf}"; D[k] = (K, T); MM[k] = M
            c, m, c0, m0 = K[-1][4], M[-1], K[-2][4], M[-2]
            acao = "comprar" if (c > m and c0 <= m0) else "short" if (c < m and c0 >= m0) else "manter" if c > m else "vendido"
            ult = T[-1] if T and T[-1][3] is None else None
            C = [x[4] for x in K]
            # gatilho exato da próxima vela: a média nova inclui o próprio fechamento, então cruza quando o fechamento
            # passa da média dos últimos 49 fechamentos
            gat = sum(C[-(N - 1):]) / (N - 1)
            # projeção: se o preço ficar parado no valor de agora, em quantas velas a média alcança o preço (sinal contrário)
            proj = None
            for j in range(1, N + 1):
                mj = (sum(C[-(N - j):]) + j * c) / N if j < N else c
                if (c > mj) != (c > m) or j == N: proj = dict(velas=j, ts=K[-1][0] + (j + 1) * tf * 60, media=round(mj, 6)); break
            sinais[k] = dict(px=c, sma=round(m, 6), acao=acao, fecha=K[-1][0] + tf * 60, prox=K[-1][0] + 2 * tf * 60, gat=round(gat, 6), proj=proj,
                             lado=ult[0] if ult else None, desde=(K[ult[1]][0] + tf * 60) if ult else None, pe=ult[2] if ult else None)
    # ---- carteira de acompanhamento: vela fechada a vela fechada, em ordem de tempo entre todas as moedas ----
    W = dict(caixa=S["caixa"], ops=S["ops"], abertas={o["k"]: o for o in S["ops"] if "ts_s" not in o}, curva=S["curva"], seq=S["seq"], aovivo=S.get("aovivo"))
    EV = _eventos(D, MM, lambda k, tf: S["proc"].get(k, S["inicio"] - tf))
    for k, (K, T) in D.items(): S["proc"][k] = K[-1][0]
    p = _roda(EV, D, MM, W)
    S["caixa"] = round(W["caixa"], 4); S["seq"] = W["seq"]
    S["patrimonio"] = round(p, 2); S["ts"] = agora
    S["curva"] = [x for x in S["curva"] if x[0] != agora] + [[agora, round(p, 2)]]
    S["m50"] = dict(ts=agora, sinais=sinais, n=N, tfs=list(TFS))
    S["sims"] = {str(d): simula(D, MM, agora - d * 86400, agora) for d in (90, 180, 365)}
    json.dump(S, open(caminho, "w"), ensure_ascii=False, separators=(",", ":"))
    return S


if __name__ == "__main__":
    import sys
    S = atualiza(sys.argv[1] if len(sys.argv) > 1 else "carteira.json")
    print("carteira:", S["patrimonio"], len(S["ops"]))
    for k, v in S["m50"]["sinais"].items(): print(k, v["acao"], v["px"], round(v["sma"], 4), v["lado"], v["desde"], v["pe"])
    for d, s in S["sims"].items(): print(d, "dias:", s["patrimonio"], len(s["ops"]))
