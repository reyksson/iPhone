import json, bisect, statistics as st
import sim
from sim import *
cand = {
 "atual 2/5/10": dict(sm=2.5, T=[(2,1/3),(5,1/2),(10,1)], be=True, lock=True, k=1, kf=.5, ks="p1", sx=True),
 "escolhido σ1.5 móvel 4×dz": dict(sm=1.5, T=[], be=False, k=4, ks="ja", sx=False),
 "σ2.5 móvel 3×dz": dict(sm=2.5, T=[], be=False, k=3, ks="ja", sx=False),
 "alvo fixo 2R": dict(sm=2.5, T=[(2,1)], be=False, k=None, ks="ja", sx=False),
}
def simh(K, S, H, p, tfs):
    C = [x[4] for x in K]; tk = [x[0] for x in K]; th = [x[0] for x in H]; tr = []
    i = max(221, bisect.bisect_left(tk, H[0][0]))
    while i < len(K) - 1:
        e, _, _ = sinal(S[i])
        if not e: i += 1; continue
        rr = [C[j] / C[j - 1] - 1 for j in range(i - 29, i + 1)]; dz = min(max(p["sm"] * sd(rr), .01), .5)
        pe = C[i]; ld = e; SL = pe * (1 - ld * dz); best = pe; q = 1; pnl = -sim.TAXA * pe; fase = 0; R = pe * dz; mfe = 0
        t0 = tk[i] + tfs; h = bisect.bisect_left(th, t0); fim = None
        while h < len(H):
            c = H[h][4]; tc = H[h][0] + 3600
            ii = bisect.bisect_right(tk, tc - tfs) - 1  # última vela do tempo gráfico já fechada
            best = max(best, c) if ld == 1 else min(best, c); mfe = max(mfe, ld * (best - pe) / R)
            if ld * (c - SL) <= 0: pnl += q * (ld * (c - pe) - sim.TAXA * c); q = 0; fim = tc; break
            while fase < len(p["T"]):
                Rt, fr = p["T"][fase]; alvo = pe * (1 + ld * Rt * dz)
                if alvo <= 0 or ld * (c - alvo) < 0: break
                v = q * fr; pnl += v * (ld * (c - pe) - sim.TAXA * c); q -= v; fase += 1
                if p["be"] and fase == 1: SL = pe
                if p.get("lock") and fase >= 2: SL = pe * (1 + ld * p["T"][fase - 2][0] * dz)
            if q <= 1e-9: q = 0; fim = tc; break
            _, xx, _ = sinal(S[ii])
            if p["k"] and (p["ks"] == "ja" or fase >= 1):
                fav = (xx >= 0) if ld == 1 else (xx <= 0); kk = p["k"] * dz * (1 if fav else p.get("kf", 1))
                ns = best * (1 - ld * kk); SL = max(SL, ns) if ld == 1 else min(SL, ns)
            if p["sx"] and ((ld == 1 and xx < -.2) or (ld == -1 and xx > .2)): pnl += q * (ld * (c - pe) - sim.TAXA * c); q = 0; fim = tc; break
            h += 1
        if fim is None: c = H[-1][4]; pnl += q * (ld * (c - pe) - sim.TAXA * c); fim = H[-1][0]
        tr.append(dict(t=tk[i], r=pnl / R, ret=min(.01 / dz, .25) * pnl / pe, mfe=mfe))
        i = max(i + 1, bisect.bisect_right(tk, fim - tfs))
    return tr
D = {s: carrega(*s) for s in SER}
for taxa in (.001, .002):
    sim.TAXA = taxa; print(f"\n== stop e móvel checados no fechamento de cada vela de 1h (como no app), jul/2023 a hoje, taxa {taxa*100:.1f}%")
    for nm, p in cand.items():
        lv, pos, eR = [], 0, []
        for a, tf in SER:
            K, S = D[(a, tf)]; H = D[(a, "60")][0]
            m = metr(simh(K, S, H, p, int(tf) * 60)); lv.append(m["lg"]); pos += m["lg"] > 0; eR.append(m["eR"])
        print(f"  {nm:28s} lucro log médio {st.mean(lv):+.3f} séries positivas {pos}/12 eR {st.mean(eR):+.2f}  | por série: " + " ".join(f"{v:+.2f}" for v in lv))
