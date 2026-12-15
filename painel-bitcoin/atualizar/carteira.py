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

# ---------- Coquetel: a carteira só compra e vende pelo conjunto das análises do painel (decisão do dono do app, 15/12/2026) ----------
# Nota geral de 0 a 100 = média das leituras reais dos indicadores, pesada pela evidência (A=3, B=2, C=1), com 7% vindo das notícias.
# Cinco pilares: tendência e momento, on-chain, sentimento e fluxo, macro e notícias; a favor acima de +0,2, contra abaixo de -0,2.
# Entrada: nota acima de 60, ao menos 3 pilares a favor e no máximo 1 contra. Saída: nota abaixo de 40, 3 ou mais pilares contra, ou o stop.
# Limites escolhidos pelo autor, sem teste no passado: a maior parte dos indicadores e as notícias não têm histórico para refazer a conta.
# Ativos: Bitcoin, Ethereum e NEAR. On-chain, sentimento e fluxo, macro e notícias medem o mercado (puxado pelo Bitcoin) e valem
# para os três. O pilar de tendência e momento do Ethereum e da NEAR é o do Bitcoin no painel, ajustado pela diferença entre o gráfico
# diário de cada moeda e o do Bitcoin (6 medidas de preço: média de 200 dias, cruzamento 50/200, média de 20 semanas, canal de 20 dias,
# retorno de 30 dias e IFR de 14 dias). Ajuste escolhido pelo autor, sem teste no passado.
ATIVOS = ("BTC", "ETH", "NEAR")


def _cl(x): return max(-1.0, min(1.0, x))


def tend_preco(C):
    c = C[-1]; m = lambda n: sum(C[-n:]) / len(C[-n:])
    m200, m50, m140 = m(200), m(50), m(140); w = C[-20:]; hi, lo = max(w), min(w)
    g = [C[i] - C[i - 1] for i in range(len(C) - 14, len(C))]; up = sum(x for x in g if x > 0); dn = -sum(x for x in g if x < 0)
    rsi = 100 if dn == 0 else 100 - 100 / (1 + up / dn)
    v = [_cl((c / m200 - 1) / .2), _cl((m50 / m200 - 1) / .1), _cl((c / m140 - 1) / .15), (c - lo) / (hi - lo) * 2 - 1 if hi > lo else 0,
         _cl((c / C[-31] - 1) / .2), _cl((rsi - 50) / 30)]
    return sum(v) / len(v)


def diario(L, a):
    return [x[4] for x in L.get("velas", {}).get(a + "|1440", []) if x[0] + 86400 <= L["ts"]]
TW = {"A": 3, "B": 2, "C": 1}; NEWS_W = .07
PIL = {"tend": ("Tendência", "Momento"), "onchain": ("On-chain",), "sent": ("Sentimento", "Fluxo", "Derivativos", "Volatilidade"), "macro": ("Macro",)}
COMPRA = 60; VENDA = 40


def coquetel(L, R):
    html = open(os.path.join(R, "central-ia.html"), encoding="utf-8").read()
    a = html.index("const IND=["); meta = {n: (g, e) for n, g, e in re.findall(
        r"\['([^']+)','(Tendência|Momento|Volatilidade|On-chain|Derivativos|Fluxo|Sentimento|Macro)','([ABC])'", html[a:html.index("];", a)])}
    rows = [(n, meta[n][0], meta[n][1], x[1]) for n, x in L.get("ind", {}).items()
            if n in meta and n != "Sentimento das notícias" and isinstance(x[1], (int, float))]
    wd = [r for r in rows if r[3] != 0]; w = sum(TW[r[2]] for r in wd)
    base = sum(TW[r[2]] * r[3] for r in wd) / w if w else 0
    pil = {}
    for k, gs in PIL.items():
        v = [r[3] for r in rows if r[1] in gs]; pil[k] = round(sum(v) / len(v), 3) if v else 0
    try: N = json.load(open(os.path.join(R, "noticias.json")))["itens"]
    except Exception: N = []
    now = L["ts"]; s = mx = 0
    for i in N:
        if i.get("tipo") == "AGENDA": continue
        k = i["forca"] * (.5 if i.get("tipo") == "RUMOR" else 1); s += i["dir"] * k * .5 ** (max(0, now - i.get("ts", now)) / 86400); mx += k
    pil["noticias"] = round(s / mx, 3) if mx else 0
    tw = [r for r in wd if r[1] in PIL["tend"]]; wt = sum(TW[r[2]] for r in tw); st = sum(TW[r[2]] * r[3] for r in tw)
    Cb = diario(L, "BTC"); tb = tend_preco(Cb) if len(Cb) >= 200 else None
    out = {"ts": now, "n": len(rows), "ativos": {}}
    for a in ATIVOS:
        P = dict(pil); s_a = st; ajuste = 0
        if a != "BTC":
            C = diario(L, a)
            if tb is None or len(C) < 200: continue
            ajuste = tend_preco(C) - tb; P["tend"] = round(_cl(pil["tend"] + ajuste), 3)
            s_a = sum(TW[r[2]] * _cl(r[3] + ajuste) for r in tw)  # cada leitura de tendência e momento leva o mesmo ajuste
        b = (sum(TW[r[2]] * r[3] for r in wd) - st + s_a) / w if w else 0
        nota = round(50 + 50 * ((1 - NEWS_W) * b + NEWS_W * P["noticias"]))
        fav = sum(v > .2 for v in P.values()); con = sum(v < -.2 for v in P.values())
        sinal = "compra" if nota > COMPRA and fav >= 3 and con <= 1 else "venda" if nota < VENDA or con >= 3 else "espera"
        Cd = diario(L, a)[-31:]; rr = [Cd[k] / Cd[k - 1] - 1 for k in range(1, len(Cd))]
        sd = (sum((x - sum(rr) / len(rr)) ** 2 for x in rr) / len(rr)) ** .5 if len(rr) > 5 else .03
        out["ativos"][a] = {"nota": nota, "pil": P, "fav": fav, "con": con, "sinal": sinal, "dz": round(max(.03, 2.5 * sd), 4),
                            "px": L.get("precos", {}).get(a, {}).get("p"), "ajuste": round(ajuste, 3)}
    return out

APORTE = 1000.0; RISCO = .01; TETO = .25; TAXA = .001


def fecha(S, o, t, c, why, Q=None):
    liq = o["q"] * c * (1 - TAXA); S["caixa"] += liq
    o.update(ts_s=t, ps=c, why=why, r=round(liq - o["v"] * (1 + TAXA), 2), rp=round((liq / (o["v"] * (1 + TAXA)) - 1) * 100, 2))
    o.pop("pa", None)
    if Q: o["qs"] = {"nota": Q["nota"], "fav": Q["fav"], "con": Q["con"]}


def atualiza(L, caminho, notas, R=None):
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
    Q = coquetel(L, R); S.setdefault("coq_inicio", ts)
    for a, A in Q["ativos"].items():
        kq = a + "|coq"; px = A["px"]; ult[kq] = px; o = abertas.get(kq)
        h1v = velas.get(a + "|60") or []
        if o and px:  # stop: velas de 1 hora fechadas desde a leitura anterior
            for x in h1v:
                if x[0] > S["proc"].get(kq, o["te"]) and x[0] + 3600 <= ts and x[4] <= o["SL"]:
                    fecha(S, o, x[0] + 3600, x[4], "stop", A); del abertas[kq]; break
        if h1v: S["proc"][kq] = max(x[0] for x in h1v)
        if A["sinal"] == "venda":  # o coquetel manda sair: vale para a posição do coquetel e para a antiga do mesmo ativo
            for k in [k for k in abertas if k.split("|")[0] == a]:
                if px: fecha(S, abertas[k], ts, px, "coquetel", A); ult[k] = px; del abertas[k]
        if A["sinal"] == "compra" and not any(k.split("|")[0] == a for k in abertas) and px:
            dz = A["dz"]
            pat = S["caixa"] + sum(x["q"] * (ult.get(x["k"]) or x["pe"]) for x in abertas.values())
            val = min(pat * RISCO / dz, pat * TETO, S["caixa"] / (1 + TAXA))
            if val >= 10:
                S["seq"] += 1; S["caixa"] -= val * (1 + TAXA)
                o = dict(id=S["seq"], k=kq, tp="coq", te=ts, pe=px, v=round(val, 2), q=val / px, d=round(dz * 100, 2), SL=px * (1 - dz),
                         qe={"nota": A["nota"], "fav": A["fav"], "con": A["con"]})
                S["ops"].append(o); abertas[kq] = o
    S["coq"] = Q
    pat = S["caixa"] + sum(a["q"] * ult.get(a["k"], a["pe"]) * (1 - TAXA) for a in abertas.values())
    S["patrimonio"] = round(pat, 2); S["caixa"] = round(S["caixa"], 4); S["ts"] = ts
    for a in abertas.values(): a["pa"] = ult.get(a["k"], a["pe"])
    S["curva"] = [p for p in S["curva"] if p[0] != ts] + [[ts, round(pat, 2)]]
    if len(S["curva"]) > 4000: S["curva"] = S["curva"][:1] + S["curva"][-3999:]
    json.dump(S, open(caminho, "w"), ensure_ascii=False, separators=(",", ":"))
    return S
