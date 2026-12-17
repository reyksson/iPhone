import json, sys, glob, os
sys.path.insert(0, "/home/user/iPhone/painel-bitcoin/atualizar")
from carteira import medidas, pilar
from multiprocessing import Pool
def roda(f):
    a, tf = os.path.basename(f)[:-5].split("_")
    K = json.load(open(f)); Kb = json.load(open(f"dados/BTC_{tf}.json")) if a != "BTC" else None
    ib = {x[0]: i for i, x in enumerate(Kb)} if Kb else None
    out = []
    for i in range(len(K)):
        if i < 220: out.append(None); continue
        W = K[i - 300 if i >= 300 else 0:i + 1]
        kb = None
        if ib and K[i][0] in ib: j = ib[K[i][0]]; kb = Kb[max(0, j - 30):j + 1]
        T, M = medidas(W, kb)
        pt = pilar([(v, 1) for _, v in T]); pm = pilar([(v, 1) for _, v in M])
        allv = [v for _, v in T + M if v != 0]; conf = sum(1 for v in allv if v > 0) / len(allv) if allv else .5
        out.append([round(pt[0], 3), pt[2], round(pm[0], 3), pm[2], round(conf, 3)])
    json.dump(out, open(f"dados/S_{a}_{tf}.json", "w")); return a, tf
if __name__ == "__main__":
    fs = [f for f in glob.glob("dados/*_*.json") if not os.path.basename(f).startswith("S_")]
    with Pool(4) as p:
        for r in p.imap_unordered(roda, fs): print(r, flush=True)
