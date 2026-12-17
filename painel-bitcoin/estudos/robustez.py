import time
import json, statistics as st, sim
from sim import *
cand = {
 "atual (2/5/10 + móvel, σ2.5)": dict(sm=2.5, T=[(2,1/3),(5,1/2),(10,1)], be=True, lock=True, k=1, kf=.5, ks="p1", sx=True),
 "escolhido (σ1.5, móvel 4×dz)": dict(sm=1.5, T=[], be=False, k=4, ks="ja", sx=False),
 "vizinho σ2.5 móvel 2×dz": dict(sm=2.5, T=[], be=False, k=2, ks="ja", sx=False),
 "vizinho σ2.5 móvel 3×dz": dict(sm=2.5, T=[], be=False, k=3, ks="ja", sx=False),
 "alvo fixo 2R σ2.5": dict(sm=2.5, T=[(2,1)], be=False, k=None, ks="ja", sx=False),
 "só sinal σ2.5": dict(sm=2.5, T=[], be=False, k=None, ks="ja", sx=True),
}
D = {s: carrega(*s) for s in SER}
for taxa in (.001, .002):
  sim.TAXA = taxa
  for corte in (.5, .7):
    print(f"\n== taxa {taxa*100:.1f}% por ponta, escolha até {int(corte*100)}% / validação depois")
    for nm, p in cand.items():
        lv, pos, eR = [], 0, []
        for s in SER:
            K, S = D[s]; c = int(len(K) * corte); m = metr(simula(K, S, p, c, len(K))); lv.append(m["lg"]); pos += m["lg"] > 0; eR.append(m["eR"])
        print(f"  {nm:32s} lucro log médio {st.mean(lv):+.3f}  séries positivas {pos:2d}/12  eR médio {st.mean(eR):+.2f}")
sim.TAXA = .001
print("\n== chegada a 2R, 5R, 10R (máxima excursão a favor antes de sair), esquema sem alvo, stop 1R + saída por sinal, σ2.5")
p = dict(sm=2.5, T=[], be=False, k=None, ks="ja", sx=True)
for tf in ("60", "240", "720", "1440"):
    M = []
    for a in ("BTC", "ETH", "NEAR"): K, S = D[(a, tf)]; M += [t["mfe"] for t in simula(K, S, p, 0, len(K))]
    print(f"  {tf:>5} min: {len(M)} operações, chegaram a 1R {sum(m>=1 for m in M)/len(M):.0%}, 2R {sum(m>=2 for m in M)/len(M):.0%}, 5R {sum(m>=5 for m in M)/len(M):.0%}, 10R {sum(m>=10 for m in M)/len(M):.0%}")
print("\n== escolhido x atual na validação (30% final), por série: lucro log")
for s in SER:
    K, S = D[s]; c = int(len(K) * .7); r = [metr(simula(K, S, cand[n], c, len(K))) for n in ("atual (2/5/10 + móvel, σ2.5)", "escolhido (σ1.5, móvel 4×dz)")]
    print(f"  {s[0]:4s} {s[1]:>5}: atual {r[0]['lg']:+.3f} ({r[0]['n']} ops)  escolhido {r[1]['lg']:+.3f} ({r[1]['n']} ops, acerto {r[1]['ac']:.0%}, DD {r[1]['dd']:.0%})  início val {time.strftime('%Y-%m', time.gmtime(K[c][0]))}")
