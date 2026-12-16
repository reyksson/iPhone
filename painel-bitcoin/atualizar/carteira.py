#!/usr/bin/env python3
"""Carteira de acompanhamento do app: registro permanente, de papel, a partir da ativação.

Começa com R$ 1.000 no dia em que é criada e só conta o que acontece DEPOIS disso: a cada leitura, olha as velas que
fecharam desde a leitura anterior em cada ativo e tempo gráfico com regra aprovada, entra e sai como a regra manda e
grava tudo em carteira.json (operações, caixa e a curva do patrimônio). Nada é refeito para trás.
Escolhas do autor: arrisca 1% do patrimônio por operação (distância até o stop), no máximo 25% do patrimônio em uma
operação, taxa de 0,1% na compra e na venda. Os ativos são cotados em dólar; o resultado é o percentual da operação
aplicado ao valor em reais, sem a variação do dólar. Uma posição aberta segue a regra com que entrou até sair, mesmo
que a regra perca a aprovação depois.
"""
import json, os, re, math, time

# ---------- Spectral: a carteira só compra e vende pelo conjunto das análises do painel (decisão do dono do app, 15/12/2026) ----------
# Ativos: Bitcoin, Ethereum e NEAR, cada um em 7 tempos gráficos (1h, 4h, 12h, 1 dia, 3 dias, 1 semana e 1 mês): 21 indicações.
# Seis pilares por moeda e tempo gráfico:
#   - Tendência do gráfico e Momento e volume do gráfico: 13 medidas calculadas das velas daquela moeda naquele tempo gráfico
#     (médias, ADX, inclinação, Bollinger; IFR, retorno, MACD, estocástico, OBV, volume de alta x baixa, força contra o Bitcoin).
#     No Bitcoin de 1 dia para cima, entram também os indicadores de tendência e momento do painel (que são diários ou mais longos).
#   - On-chain, Sentimento e fluxo, Macro e Notícias: leitura única do painel, que vale para todos (não existem por hora).
# Peso de cada pilar depende do horizonte: nos gráficos curtos manda o gráfico; nos longos, on-chain e macro pesam mais.
# Concordância dentro do pilar: só fica "a favor" (ou "contra") se a média passa de +0,2 (ou -0,2) E pelo menos 60% do peso dos
# indicadores com leitura aponta para o mesmo lado; senão fica dividido (conta como neutro).
# Confluência geral: parcela dos indicadores com leitura que aponta para cima, dentro de cada pilar, somada com o peso do pilar.
# Entrada: nota acima de 60, ao menos 3 dos 6 pilares a favor, no máximo 1 contra, confluência de pelo menos 60% e nenhum
# tempo gráfico maior de confirmação contra (nota abaixo de 45). Saída: nota abaixo de 40, 3 ou mais pilares contra, ou o stop.
# Venda a descoberto (short, decisão do dono do app, 16/12/2026): espelho da compra. Entra vendido com nota abaixo de 40, ao menos
# 3 pilares contra, no máximo 1 a favor, confluência de no máximo 40% (60% apontando para baixo) e nenhum tempo gráfico maior de
# confirmação a favor (nota acima de 55). Recompra com nota acima de 60, 3 ou mais pilares a favor, ou no stop acima da entrada.
# Mesmo tamanho: perda máxima de 1% do patrimônio se bater no stop. Conta de papel: o valor da posição fica reservado no caixa e o
# resultado é a diferença entre o preço de venda e o de recompra, menos 0,1% de taxa em cada ponta (sem custo de aluguel/financiamento).
# Limites, pesos e medidas escolhidos pelo autor, sem teste no passado: a maior parte dos indicadores e as notícias não têm
# histórico para refazer a conta.
ATIVOS = ("BTC", "ETH", "NEAR"); TFS = (60, 240, 720, 1440, 4320, 10080, 43200)
CONFIRMA = {60: (240, 1440), 240: (1440,), 720: (1440,), 1440: (10080,), 4320: (10080,), 10080: (43200,), 43200: ()}
# peso dos pilares por horizonte: (gráfico tendência, gráfico momento, on-chain, sentimento e fluxo, macro, notícias)
PESO_TF = {60: (.35, .35, .025, .15, .025, .10), 240: (.35, .35, .025, .15, .025, .10), 720: (.28, .27, .10, .15, .10, .10),
           1440: (.28, .27, .10, .15, .10, .10), 4320: (.20, .20, .25, .10, .20, .05), 10080: (.20, .20, .25, .10, .20, .05),
           43200: (.20, .20, .25, .10, .20, .05)}
PILN = ("gtend", "gmom", "onchain", "sent", "macro", "noticias")
CONC = .6; CONF_MIN = .6; MAIOR_CONTRA = 45; MAIOR_FAVOR = 55; CONF_MAX_S = .4


def _cl(x): return max(-1.0, min(1.0, x))


def _ema(a, n):
    k = 2 / (n + 1); e = [a[0]]
    for x in a[1:]: e.append(x * k + e[-1] * (1 - k))
    return e


def _sd(a):
    m = sum(a) / len(a); return (sum((x - m) ** 2 for x in a) / len(a)) ** .5


def medidas(K, Kb=None):
    """13 medidas de -1 a +1 a partir das velas [t,o,h,l,c,v] de uma moeda num tempo gráfico. Devolve (tendência, momento)."""
    C = [x[4] for x in K]; H = [x[2] for x in K]; Lo = [x[3] for x in K]; V = [x[5] if len(x) > 5 else 0 for x in K]
    n = len(C); c = C[-1]; m = lambda k: sum(C[-k:]) / len(C[-k:])
    lg = min(200, n - 1); ml, mc = m(lg), m(max(10, lg // 4))
    rr = [C[i] / C[i - 1] - 1 for i in range(max(1, n - 30), n)]; vol = max(_sd(rr), 1e-4)  # volatilidade típica da vela
    T, M = [], []
    T.append(("Preço x média longa", _cl((c / ml - 1) / (8 * vol))))
    T.append(("Média curta x longa", _cl((mc / ml - 1) / (6 * vol))))
    m20 = [sum(C[i - 20:i]) / 20 for i in range(n - 5, n + 1)] if n >= 26 else None
    if m20: T.append(("Inclinação da média de 20", _cl((m20[-1] / m20[0] - 1) / (2 * vol))))
    if n >= 30:  # ADX 14 com direção
        tr, pdm, ndm = [], [], []
        for i in range(n - 28, n):
            tr.append(max(H[i] - Lo[i], abs(H[i] - C[i - 1]), abs(Lo[i] - C[i - 1])))
            u, d = H[i] - H[i - 1], Lo[i - 1] - Lo[i]; pdm.append(u if u > d and u > 0 else 0); ndm.append(d if d > u and d > 0 else 0)
        st, sp, sn = sum(tr[-14:]), sum(pdm[-14:]), sum(ndm[-14:])
        if st > 0:
            pdi, ndi = sp / st, sn / st; dx = abs(pdi - ndi) / (pdi + ndi) if pdi + ndi else 0
            T.append(("ADX com direção", _cl((1 if pdi > ndi else -1) * min(1, dx / .4))))
    if n >= 20:
        w = C[-20:]; mb = sum(w) / 20; sdb = _sd(w)
        if sdb > 0: T.append(("Bandas de Bollinger", _cl((c - mb) / (2 * sdb))))
    g = [C[i] - C[i - 1] for i in range(n - 14, n)]; up = sum(x for x in g if x > 0); dn = -sum(x for x in g if x < 0)
    rsi = 100 if dn == 0 else 100 - 100 / (1 + up / dn); M.append(("IFR 14", _cl((rsi - 50) / 25)))
    k = min(30, n - 2); M.append(("Retorno de %d velas" % k, _cl((c / C[-1 - k] - 1) / (vol * k ** .5 * 1.5))))
    if n >= 40:
        mac = [a - b for a, b in zip(_ema(C, 12), _ema(C, 26))]; sig = _ema(mac, 9); h = mac[-1] - sig[-1]
        M.append(("MACD", _cl(h / (c * vol * .5))))
    hi, lo = max(H[-14:]), min(Lo[-14:])
    if hi > lo: M.append(("Estocástico 14", _cl(((c - lo) / (hi - lo) - .5) * 2)))
    if sum(V[-20:]) > 0:
        ob = 0; o0 = None
        for i in range(n - 20, n):
            ob += V[i] if C[i] > C[i - 1] else -V[i] if C[i] < C[i - 1] else 0
        M.append(("Saldo de volume (OBV)", _cl(ob / sum(V[-20:]) * 2)))
        vu = sum(V[i] for i in range(n - 10, n) if C[i] > C[i - 1]); vd = sum(V[i] for i in range(n - 10, n) if C[i] < C[i - 1])
        if vu + vd: M.append(("Volume de alta x baixa", _cl((vu - vd) / (vu + vd) * 1.5)))
    if Kb and len(Kb) >= 21:
        Cb = [x[4] for x in Kb]; M.append(("Força contra o Bitcoin", _cl(((c / C[-21]) - (Cb[-1] / Cb[-21])) / (vol * 20 ** .5))))
    return T, M


def pilar(itens):
    """itens: [(valor, peso)]. Devolve (média, concordância, estado)."""
    w = sum(p for v, p in itens if v != 0)
    if not w: return 0.0, 0.0, "z", .5
    mv = sum(v * p for v, p in itens if v != 0) / w
    lado = 1 if mv >= 0 else -1; conc = sum(p for v, p in itens if v * lado > 0) / w
    est = "f" if mv > .2 and conc >= CONC else "c" if mv < -.2 and conc >= CONC else "d" if abs(mv) > .2 else "z"
    return round(mv, 3), round(conc, 2), est, sum(p for v, p in itens if v > 0) / w


def diario(L, a):
    return [x[4] for x in L.get("velas", {}).get(a + "|1440", []) if x[0] + 86400 <= L["ts"]]
TW = {"A": 3, "B": 2, "C": 1}
PIL = {"tend": ("Tendência", "Momento"), "onchain": ("On-chain",), "sent": ("Sentimento", "Fluxo", "Derivativos", "Volatilidade"), "macro": ("Macro",)}
COMPRA = 60; VENDA = 40


def coquetel(L, R, tfc=None):
    html = open(os.path.join(R, "central-ia.html"), encoding="utf-8").read()
    a = html.index("const IND=["); meta = {n: (g, e) for n, g, e in re.findall(
        r"\['([^']+)','(Tendência|Momento|Volatilidade|On-chain|Derivativos|Fluxo|Sentimento|Macro)','([ABC])'", html[a:html.index("];", a)])}
    rows = [(n, meta[n][0], meta[n][1], x[1]) for n, x in L.get("ind", {}).items()
            if n in meta and n != "Sentimento das notícias" and isinstance(x[1], (int, float))]
    comum = {k: [(r[3], TW[r[2]]) for r in rows if r[1] in gs] for k, gs in PIL.items()}
    try: N = json.load(open(os.path.join(R, "noticias.json")))["itens"]
    except Exception: N = []
    now = L["ts"]; nit = []
    for i in N:
        if i.get("tipo") == "AGENDA": continue
        k = i["forca"] * (.5 if i.get("tipo") == "RUMOR" else 1) * .5 ** (max(0, now - i.get("ts", now)) / 86400)
        if k > 0: nit.append((i["dir"], k))
    comum["noticias"] = nit
    PC = {k: pilar(v) for k, v in comum.items()}
    out = {"ts": now, "n": len(rows), "pil": {k: PC[k][0] for k in ("onchain", "sent", "macro", "noticias")},
           "pilc": {k: list(PC[k][:3]) for k in ("onchain", "sent", "macro", "noticias")}, "sinais": {}}
    out["pil"]["tend"] = PC["tend"][0]
    for a in ATIVOS:
        for tf in TFS:
            K = (tfc or {}).get(f"{a}|{tf}", [])
            if len(K) < 31: continue
            T, M = medidas(K, None if a == "BTC" else (tfc or {}).get(f"BTC|{tf}"))
            gt = [(v, 1) for _, v in T]; gm = [(v, 1) for _, v in M]
            if a == "BTC" and tf >= 1440:  # indicadores diários do painel também valem para o Bitcoin de 1 dia para cima
                gt += [(r[3], TW[r[2]] / 2) for r in rows if r[1] == "Tendência"]
                gm += [(r[3], TW[r[2]] / 2) for r in rows if r[1] == "Momento"]
            P = {"gtend": pilar(gt), "gmom": pilar(gm), **{k: PC[k] for k in ("onchain", "sent", "macro", "noticias")}}
            pw = PESO_TF[tf]; b = sum(pw[i] * P[k][0] for i, k in enumerate(PILN)) / sum(pw[i] for i, k in enumerate(PILN))
            nota = round(50 + 50 * b)
            fav = sum(P[k][2] == "f" for k in PILN); con = sum(P[k][2] == "c" for k in PILN)
            conf = round(sum(pw[i] * P[k][3] for i, k in enumerate(PILN)) / sum(pw), 2)  # parcela que aponta para cima, com o peso de cada pilar
            C = [x[4] for x in K]; Cd = C[-31:]; rr = [Cd[k] / Cd[k - 1] - 1 for k in range(1, len(Cd))]
            out["sinais"][f"{a}|{tf}"] = {"nota": nota, "tend": P["gtend"][0], "mom": P["gmom"][0], "fav": fav, "con": con, "conf": conf,
                                          "pc": {k: list(P[k][:3]) for k in ("gtend", "gmom")},
                                          "ni": len(T) + len(M), "dz": round(min(.5, max(.01, 2.5 * _sd(rr))), 4),
                                          "px": L.get("precos", {}).get(a, {}).get("p")}
    for kk, A in out["sinais"].items():  # regras, com a confirmação dos tempos gráficos maiores
        a, tf = kk.split("|"); tf = int(tf)
        bloq = [t for t in CONFIRMA[tf] if f"{a}|{t}" in out["sinais"] and out["sinais"][f"{a}|{t}"]["nota"] < MAIOR_CONTRA]
        A["bloq"] = bloq
        bloq_s = [t for t in CONFIRMA[tf] if f"{a}|{t}" in out["sinais"] and out["sinais"][f"{a}|{t}"]["nota"] > MAIOR_FAVOR]
        A["bloq_s"] = bloq_s
        A["ss"] = ("short" if A["nota"] < VENDA and A["con"] >= 3 and A["fav"] <= 1 and A["conf"] <= CONF_MAX_S and not bloq_s
                   else "cobre" if A["nota"] > COMPRA or A["fav"] >= 3 else "")
        A["sinal"] = ("compra" if A["nota"] > COMPRA and A["fav"] >= 3 and A["con"] <= 1 and A["conf"] >= CONF_MIN and not bloq
                      else "venda" if A["nota"] < VENDA or A["con"] >= 3 else "espera")
    return out

APORTE = 1000.0; RISCO = .01; TETO = .25; TAXA = .001


def vale(o, c):
    """Quanto a posição vale agora, já descontada a taxa de saída."""
    if o.get("lado") == "s": return o["v"] + o["q"] * (o["pe"] - c) - o["q"] * c * TAXA
    return o["q"] * c * (1 - TAXA)


def fecha(S, o, t, c, why, Q=None):
    liq = vale(o, c); S["caixa"] += liq
    o.update(ts_s=t, ps=c, why=why, r=round(liq - o["v"] * (1 + TAXA), 2), rp=round((liq / (o["v"] * (1 + TAXA)) - 1) * 100, 2))
    o.pop("pa", None)
    if Q: o["qs"] = {"nota": Q["nota"], "fav": Q["fav"], "con": Q["con"], "conf": Q.get("conf")}


def atualiza(L, caminho, notas, R=None, tfc=None):
    ts = L["ts"]
    try: S = json.load(open(caminho))
    except Exception: S = None
    if not S or "inicio" not in S:
        S = {"inicio": ts, "aporte": APORTE, "caixa": APORTE, "ops": [], "proc": {}, "curva": [[ts, APORTE]], "seq": 0}
    regra = L.get("regra", {}); velas = L.get("velas", {})
    abertas = {o["k"]: o for o in S["ops"] if "ts_s" not in o}
    ult = {}
    for k in sorted(k for k in abertas if not k.endswith("|coq")):
        v = velas.get(k)
        if not v: continue
        tf = int(k.split("|")[1]) * 60
        fech = [x for x in v if x[0] + tf <= ts]  # só velas já fechadas
        if len(fech) < 60: continue
        C = [x[4] for x in fech]; ult[k] = C[-1]
        if k not in S["proc"]:  # primeira vez: só valem velas que fecharem daqui para frente
            S["proc"][k] = fech[-1][0]; continue
        for i in range(len(fech)):
            t = fech[i][0]
            if t <= S["proc"][k] or i < 40: continue
            c = C[i]; o = abertas.get(k)
            if o:
                why = "stop" if c <= o.get("SL", 0) else ""  # posições antigas: o stop protege; a saída normal agora é a do coquetel
                if why:
                    fecha(S, o, t + tf, c, why); del abertas[k]
        S["proc"][k] = fech[-1][0]
    # ---------- coquetel ----------
    R = R or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    Q = coquetel(L, R, tfc); S.setdefault("coq_inicio", ts)
    def patr():
        return S["caixa"] + sum(vale(x, ult.get(x["k"]) or x["pe"]) for x in abertas.values())
    for kk, A in Q["sinais"].items():
        a = kk.split("|")[0]; px = A["px"]; h1v = velas.get(a + "|60") or []
        for kq, lado in ((kk + "|coq", "l"), (kk + "|coqS", "s")):
            ult[kq] = px; o = abertas.get(kq)
            if o and px:  # stop: velas de 1 hora fechadas desde a leitura anterior (compra: fechou abaixo; venda: fechou acima)
                for x in h1v:
                    if x[0] > S["proc"].get(kq, o["te"]) and x[0] + 3600 <= ts and (x[4] >= o["SL"] if lado == "s" else x[4] <= o["SL"]):
                        fecha(S, o, x[0] + 3600, x[4], "stop", A); del abertas[kq]; o = None; break
            if h1v: S["proc"][kq] = max(x[0] for x in h1v)
            sai = (A["ss"] == "cobre") if lado == "s" else (A["sinal"] == "venda")
            if o and sai and px:
                fecha(S, o, ts, px, "coquetel", A); del abertas[kq]; o = None
            entra = (A["ss"] == "short") if lado == "s" else (A["sinal"] == "compra")
            if not o and entra and px:
                dz = A["dz"]; pat = patr()
                val = min(pat * RISCO / dz, pat * TETO, S["caixa"] / (1 + TAXA))
                if val >= 10:
                    S["seq"] += 1; S["caixa"] -= val * (1 + TAXA)
                    o = dict(id=S["seq"], k=kq, tp="coq", lado=lado, te=ts, pe=px, v=round(val, 2), q=val / px, d=round(dz * 100, 2),
                             SL=px * (1 + dz) if lado == "s" else px * (1 - dz),
                             qe={"nota": A["nota"], "fav": A["fav"], "con": A["con"], "conf": A.get("conf")})
                    S["ops"].append(o); abertas[kq] = o
    S["coq"] = Q
    pat = S["caixa"] + sum(vale(a, ult.get(a["k"], a["pe"])) for a in abertas.values())
    S["patrimonio"] = round(pat, 2); S["caixa"] = round(S["caixa"], 4); S["ts"] = ts
    for a in abertas.values(): a["pa"] = ult.get(a["k"], a["pe"])
    S["curva"] = [p for p in S["curva"] if p[0] != ts] + [[ts, round(pat, 2)]]
    if len(S["curva"]) > 4000: S["curva"] = S["curva"][:1] + S["curva"][-3999:]
    json.dump(S, open(caminho, "w"), ensure_ascii=False, separators=(",", ":"))
    return S
