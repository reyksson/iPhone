import json, sys, time, statistics as st, math
sys.path.insert(0, "../est"); import os; os.chdir("../est")
from sim import *
os.chdir("../flux")
F = json.load(open("feat.json")); KD = json.load(open("../est/dados/BTC_1440.json")); KD = [x for x in KD if x[0] >= 1640995200 - 200 * 86400]
fd = {time.strftime("%Y-%m-%d", time.gmtime(KD[int(i)][0])): v for i, v in F.items()}
p = dict(sm=1.5, T=[], be=False, k=4, ks="ja", sx=False)
fund = [v["Financiamento 7d (− contrário)"] for v in fd.values() if v.get("Financiamento 7d (− contrário)") is not None]
filtros = {
 "sem filtro": lambda f, ld: True,
 "financiamento a favor (contrário)": lambda f, ld: f.get("Financiamento 7d (− contrário)") is not None and (f["Financiamento 7d (− contrário)"] >= 0) == (ld == 1),
 "ETF 7d a favor": lambda f, ld: f.get("ETF: entrada líquida 7 dias (+)") is not None and (f["ETF: entrada líquida 7 dias (+)"] > 0) == (ld == 1),
 "CDD a favor": lambda f, ld: f.get("CDD: 7d vs 180d (−)") is not None and (f["CDD: 7d vs 180d (−)"] >= 0) == (ld == 1),
}
for tf in ("240", "720", "1440"):
    K, S = carrega("BTC", tf); n = len(K); i0 = next(i for i, x in enumerate(K) if x[0] >= 1706140800)  # a partir de 25/01/2024 (ETF)
    tr = simula(K, S, p, i0, n)
    for nm, fl in filtros.items():
        sel = []
        for t in tr:
            d = time.strftime("%Y-%m-%d", time.gmtime(t["t"])); f = fd.get(d, {}); ld = 1 if t["r"] * 0 == 0 else 1
            # lado: refaz pelo sinal na data
            i = next(j for j, x in enumerate(K) if x[0] == t["t"]); e, _, _ = sinal(S[i])
            if fl(f, e): sel.append(t)
        m = metr(sel)
        print(f"BTC {tf:>5} {nm:34s} ops {m['n']:3d}  eR {m['eR']:+.2f}  lucro log {m['lg']:+.3f}  acerto {m['ac']:.0%}  DD {m['dd']:.0%}")
    print()
