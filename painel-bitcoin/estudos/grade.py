import json, itertools
from multiprocessing import Pool
from sim import *
import sim, os
sim.TAXA = float(os.environ.get("TAXA", ".001"))
def grade():
    G = []
    for sm in (1.5, 2.5, 3.5):
        for sx in (False, True):
            for R in (1, 1.5, 2, 3, 5, 8, 12): G.append(dict(f="alvo fixo", sm=sm, T=[(R, 1)], be=False, k=None, ks="ja", sx=sx))
            for k in (1, 1.5, 2, 3, 4, 6):
                for ks in ("ja", "r1"): G.append(dict(f="só móvel", sm=sm, T=[], be=False, k=k, ks=ks, sx=sx))
            for P in (1, 1.5, 2, 3):
                for fr in (1 / 3, 1 / 2):
                    for k in (1, 2, 3, 4): G.append(dict(f="parcial+móvel", sm=sm, T=[(P, fr)], be=True, k=k, ks="p1", sx=sx))
            for T in ([(2, 1/3), (5, 1/2), (10, 1)], [(1, 1/3), (3, 1/2), (6, 1)], [(1.5, 1/3), (3, 1/2), (5, 1)], [(2, 1/3), (4, 1/2), (8, 1)], [(3, 1/3), (6, 1/2), (12, 1)]):
                for k in (.5, 1, 2): G.append(dict(f="3 etapas", sm=sm, T=T, be=True, lock=True, k=k, kf=.5, ks="p1", sx=sx))
        G.append(dict(f="só sinal", sm=sm, T=[], be=False, k=None, ks="ja", sx=True))
    return G
D = {}
def init():
    for a, tf in SER: D[(a, tf)] = carrega(a, tf)
def roda(ip):
    i, p = ip; out = {}
    for a, tf in SER:
        K, S = D[(a, tf)]; n = len(K); c = int(n * .7)
        out[a + "_" + tf] = [metr(simula(K, S, p, 0, c)), metr(simula(K, S, p, c, n))]
    return i, out
if __name__ == "__main__":
    G = grade(); print(len(G), flush=True)
    with Pool(4, initializer=init) as pl:
        R = {}
        for i, o in pl.imap_unordered(roda, list(enumerate(G)), chunksize=4):
            R[i] = o
            if len(R) % 50 == 0: print(len(R), flush=True)
    json.dump([dict(p=G[i], r=R[i]) for i in range(len(G))], open("grade.json", "w"))
