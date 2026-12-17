import json, statistics as st
X = json.load(open("grade.json")); keys = list(X[0]["r"].keys())
def nome(p):
    s = f'{p["f"]:13s} σ{p["sm"]} '
    if p["T"]: s += "alvos " + "/".join(f'{r}R' + ("" if fr == 1 else f'({fr:.2f})') for r, fr in p["T"]) + " "
    if p["k"]: s += f'móvel {p["k"]}×dz[{p["ks"]}] '
    s += "sinal" if p["sx"] else ""
    return s
for per in (0, 1):
    for k in keys:
        v = sorted(range(len(X)), key=lambda i: X[i]["r"][k][per]["lg"])
        for rk, i in enumerate(v): X[i].setdefault("pr", [[], []])[per].append(rk / (len(X) - 1))
for x in X:
    x["sc"] = [st.mean(x["pr"][0]), st.mean(x["pr"][1])]
    x["lg"] = [st.mean(x["r"][k][p]["lg"] for k in keys) for p in (0, 1)]
    x["pos"] = [sum(1 for k in keys if x["r"][k][p]["lg"] > 0) for p in (0, 1)]
    x["eR"] = [st.mean(x["r"][k][p]["eR"] for k in keys) for p in (0, 1)]
    x["dd"] = [st.mean(x["r"][k][p]["dd"] for k in keys) for p in (0, 1)]
    x["n"] = [sum(x["r"][k][p]["n"] for k in keys) for p in (0, 1)]
X.sort(key=lambda x: -x["sc"][0])
print("rank escolha | nota escolha, nota valid | lucro log médio esc/val | séries positivas esc/val | eR esc/val | DD médio val | ops")
for j, x in enumerate(X[:25]):
    print(f'{j+1:3d} {nome(x["p"]):70s} {x["sc"][0]:.2f} {x["sc"][1]:.2f} | {x["lg"][0]:+.3f} {x["lg"][1]:+.3f} | {x["pos"][0]:2d} {x["pos"][1]:2d} | {x["eR"][0]:+.2f} {x["eR"][1]:+.2f} | {x["dd"][1]:.2f} | {x["n"][0]} {x["n"][1]}')
print("--- referências")
for j, x in enumerate(X):
    p = x["p"]
    if (p["f"] == "3 etapas" and p["T"][0][0] == 2 and p["T"][1][0] == 5 and p["k"] == 1 and p["sm"] == 2.5 and p["sx"]) or p["f"] == "só sinal" or (p["f"] == "alvo fixo" and p["T"][0][0] == 2 and p["sm"] == 2.5):
        print(f'{j+1:3d} {nome(p):70s} {x["sc"][0]:.2f} {x["sc"][1]:.2f} | {x["lg"][0]:+.3f} {x["lg"][1]:+.3f} | {x["pos"][0]:2d} {x["pos"][1]:2d} | {x["eR"][0]:+.2f} {x["eR"][1]:+.2f} | {x["dd"][1]:.2f}')
import scipy.stats as ss
print("correlação de postos escolha×validação:", ss.spearmanr([x["sc"][0] for x in X], [x["sc"][1] for x in X]))
fam = {}
for x in X: fam.setdefault(x["p"]["f"], []).append(x)
for f, L in fam.items(): print(f, "nota val média", round(st.mean(y["sc"][1] for y in L), 2), "eR val médio", round(st.mean(y["eR"][1] for y in L), 2))
for sm in (1.5, 2.5, 3.5): print("σ", sm, round(st.mean(y["sc"][1] for y in X if y["p"]["sm"] == sm), 2))
for sx in (False, True): print("sinal", sx, round(st.mean(y["sc"][1] for y in X if y["p"]["sx"] == sx), 2))
