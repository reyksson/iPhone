import json, math, itertools, sys
from multiprocessing import Pool
TAXA = .001; SER = [(a, tf) for a in ("BTC", "ETH", "NEAR") for tf in ("60", "240", "720", "1440")]
def sd(x):
    m = sum(x) / len(x); return (sum((v - m) ** 2 for v in x) / len(x)) ** .5
def carrega(a, tf):
    K = json.load(open(f"dados/{a}_{tf}.json")); S = json.load(open(f"dados/S_{a}_{tf}.json"))
    return K, S
def sinal(s):
    if not s: return 0, 0, 0
    mt, et, mm, em, cf = s; x = (mt + mm) / 2
    ent = 1 if (x > .2 and et == "f" and em == "f" and cf >= .6) else -1 if (x < -.2 and et == "c" and em == "c" and cf <= .4) else 0
    return ent, x, cf
def simula(K, S, p, i0, i1):
    """p: sm (stop em sigmas), T: lista [(R, frac do restante)] (último frac 1 = encerra), be: leva stop à entrada após 1ª parcial,
    k: stop móvel (múltiplo de dz) ou None, ks: quando o móvel começa ('ja', 'p1' após 1ª parcial, 'r1' após +1R), sx: sai pelo sinal,
    kf: fator do móvel quando o sinal deixa de ser favorável (1 = igual)."""
    C = [x[4] for x in K]; tr = []; i = max(i0, 221)
    while i < i1 - 1:
        e, x, cf = sinal(S[i])
        if not e: i += 1; continue
        rr = [C[j] / C[j - 1] - 1 for j in range(i - 29, i + 1)]
        dz = min(max(p["sm"] * sd(rr), .01), .5); pe = C[i]; ld = e
        SL = pe * (1 - ld * dz); best = pe; q = 1.0; pnl = -TAXA * pe; fase = 0; R = pe * dz; mfe = 0
        if ld == -1 and p["T"] and 1 - p["T"][0][0] * dz <= .05: pass
        j = i + 1; motivo = None
        while j < i1:
            c = C[j]; best = max(best, c) if ld == 1 else min(best, c); mfe = max(mfe, ld * (best - pe) / R)
            if ld * (c - SL) <= 0:
                pnl += q * (ld * (c - pe) - TAXA * c); q = 0; motivo = "stop" if fase == 0 else "movel"; break
            while fase < len(p["T"]):
                Rt, fr = p["T"][fase]; alvo = pe * (1 + ld * Rt * dz)
                if alvo <= 0 or ld * (c - alvo) < 0: break
                v = q * fr; pnl += v * (ld * (c - pe) - TAXA * c); q -= v; fase += 1
                if p["be"] and fase == 1: SL = pe if ld == 1 else pe
                if p.get("lock") and fase >= 2: SL = pe * (1 + ld * p["T"][fase - 2][0] * dz)
            if q <= 1e-9: motivo = "alvo"; q = 0; break
            if p["k"]:
                on = p["ks"] == "ja" or (p["ks"] == "p1" and fase >= 1) or (p["ks"] == "r1" and mfe >= 1)
                if on:
                    _, xx, _ = sinal(S[j]); fav = (xx >= 0) if ld == 1 else (xx <= 0)
                    kk = p["k"] * dz * (1 if fav else p.get("kf", 1))
                    ns = best * (1 - ld * kk); SL = max(SL, ns) if ld == 1 else min(SL, ns)
            if p["sx"]:
                _, xx, _ = sinal(S[j])
                if (ld == 1 and xx < -.2) or (ld == -1 and xx > .2):
                    pnl += q * (ld * (c - pe) - TAXA * c); q = 0; motivo = "sinal"; break
            j += 1
        if q > 0: j = min(j, i1 - 1); c = C[j]; pnl += q * (ld * (c - pe) - TAXA * c); motivo = "fim"
        tam = min(.01 / dz, .25)
        tr.append(dict(t=K[i][0], r=pnl / R, ret=tam * pnl / pe, mfe=mfe, m=motivo, dz=dz, n=j - i))
        i = j + 1
    return tr
def metr(tr):
    if not tr: return dict(n=0, eR=0, lg=0, dd=0, ac=0)
    eq = 1; pk = 1; dd = 0; lg = 0
    for t in tr:
        eq *= 1 + t["ret"]; pk = max(pk, eq); dd = max(dd, 1 - eq / pk)
    return dict(n=len(tr), eR=sum(t["r"] for t in tr) / len(tr), lg=math.log(eq), dd=dd, ac=sum(1 for t in tr if t["r"] > 0) / len(tr))
