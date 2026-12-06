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
import json, os

APORTE = 1000.0; RISCO = .01; TETO = .25; TAXA = .001


def atualiza(L, caminho, notas):
    ts = L["ts"]
    try: S = json.load(open(caminho))
    except Exception: S = None
    if not S or "inicio" not in S:
        S = {"inicio": ts, "aporte": APORTE, "caixa": APORTE, "ops": [], "proc": {}, "curva": [[ts, APORTE]], "seq": 0}
    regra = L.get("regra", {}); velas = L.get("velas", {})
    abertas = {o["k"]: o for o in S["ops"] if "ts_s" not in o}
    ult = {}
    for k in sorted(set(regra) | set(abertas)):
        v = velas.get(k)
        if not v: continue
        tf = int(k.split("|")[1]) * 60
        fech = [x for x in v if x[0] + tf <= ts]  # só velas já fechadas
        if len(fech) < 60: continue
        C = [x[4] for x in fech]; ult[k] = C[-1]
        if k not in S["proc"]:  # primeira vez: só valem velas que fecharem daqui para frente
            S["proc"][k] = fech[-1][0]; continue
        sc, mu, dv = notas(C)
        for i in range(len(fech)):
            t = fech[i][0]
            if t <= S["proc"][k] or i < 40: continue
            c = C[i]; o = abertas.get(k)
            if o:
                if o["tp"] == "tend": why = "tendencia" if c < min(C[i - o["x"]:i]) else ""
                else: why = "alvo" if c >= o["T"] else "stop" if c <= o["SL"] else "sinal" if sc[i] <= -0.6 else ""
                if why:
                    bruto = o["q"] * c; liq = bruto * (1 - TAXA); S["caixa"] += liq
                    o.update(ts_s=t + tf, ps=c, why=why, r=round(liq - o["v"] * (1 + TAXA), 2), rp=round((liq / (o["v"] * (1 + TAXA)) - 1) * 100, 2))
                    del abertas[k]
            elif k in regra:
                p = regra[k]; ent = False
                if p["tp"] == "tend":
                    if c > max(C[i - p["n"]:i]): ent = True; piso = min(C[i - p["x"] + 1:i + 1]); d = (c - piso) / c; extra = {"x": p["x"], "SL": piso}
                elif sc[i] >= p["th"]:
                    ent = True; T = max(mu[i] + p["k"] * dv[i], c * 1.002); SL = c - p["m"] * dv[i]; d = (c - SL) / c; extra = {"T": T, "SL": SL}
                if ent:
                    pat = S["caixa"] + sum(a["q"] * ult.get(a["k"], a["pe"]) for a in abertas.values())
                    val = min(pat * RISCO / max(d, .005), pat * TETO, S["caixa"] / (1 + TAXA))
                    if val >= 10:
                        S["seq"] += 1; S["caixa"] -= val * (1 + TAXA)
                        o = dict(id=S["seq"], k=k, tp=p["tp"], te=t + tf, pe=c, v=round(val, 2), q=val / c, d=round(d * 100, 2), **extra)
                        S["ops"].append(o); abertas[k] = o
        S["proc"][k] = fech[-1][0]
    pat = S["caixa"] + sum(a["q"] * ult.get(a["k"], a["pe"]) * (1 - TAXA) for a in abertas.values())
    S["patrimonio"] = round(pat, 2); S["caixa"] = round(S["caixa"], 4); S["ts"] = ts
    for a in abertas.values(): a["pa"] = ult.get(a["k"], a["pe"])
    S["curva"] = [p for p in S["curva"] if p[0] != ts] + [[ts, round(pat, 2)]]
    if len(S["curva"]) > 4000: S["curva"] = S["curva"][:1] + S["curva"][-3999:]
    json.dump(S, open(caminho, "w"), ensure_ascii=False, separators=(",", ":"))
    return S
