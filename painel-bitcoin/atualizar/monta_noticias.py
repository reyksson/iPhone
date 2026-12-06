#!/usr/bin/env python3
"""Confere a classificação das manchetes e grava painel-bitcoin/noticias.json.

Entrada: atualizar/classificacao.json, uma lista de objetos:
  {"i": identificador da manchete em manchetes.json (campo "i"), "t": título curto em português (sem o nome do veículo),
   "tipo": "FATO" | "RUMOR" | "AGENDA", "dir": 1 (alta) ou -1 (baixa), "forca": 1 | 0.6 | 0.3,
   "mexe": o que ela mexe (frase curta), "porque": por que importa (2 a 3 frases, só o que a manchete sustenta),
   "olhar": o que observar, "ind": [nomes de indicadores do app ligados a ela], "agenda_ts": epoch do evento (só AGENDA)}
Só classifique depois de ler o campo "texto" da matéria em manchetes.json. Item fora do formato é descartado com aviso; a fonte e o horário vêm de manchetes.json, não da classificação.
"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
M = json.load(open(os.path.join(H, "manchetes.json")))
C = json.load(open(os.path.join(H, "classificacao.json")))
html = open(os.path.join(R, "central-ia.html"), encoding="utf-8").read()
a = html.index("const IND=["); nomes = set(re.findall(r"\['([^']+)','(?:Tendência|Momento|Volatilidade|On-chain|Derivativos|Fluxo|Sentimento|Macro)'", html[a:html.index("];", a)]))
by = {m["i"]: m for m in M["manchetes"]}
out = []
for c in C:
    m = by.get(c.get("i"))
    ok = m and isinstance(c.get("t"), str) and 8 <= len(c["t"]) <= 140 and c.get("tipo") in ("FATO", "RUMOR", "AGENDA") and c.get("dir") in (1, -1) \
        and c.get("forca") in (1, 0.6, 0.3) and all(isinstance(c.get(k), str) and c[k].strip() for k in ("mexe", "porque", "olhar"))
    if not ok:
        print("descartado:", str(c)[:100]); continue
    it = {"t": c["t"].strip(), "tipo": c["tipo"], "dir": c["dir"], "forca": c["forca"], "mexe": c["mexe"].strip(), "porque": c["porque"].strip(), "olhar": c["olhar"].strip(),
          "ind": [n for n in c.get("ind", []) if n in nomes], "fonte": m["fonte"], "ts": m["ts"], "original": m["t"], "link": m.get("link", "")}
    fora = [n for n in c.get("ind", []) if n not in nomes]
    if fora: print("indicador desconhecido (ignorado):", fora)
    if c["tipo"] == "AGENDA" and isinstance(c.get("agenda_ts"), (int, float)) and c["agenda_ts"] > M["ts"] - 86400: it["agenda_ts"] = int(c["agenda_ts"])
    out.append(it)
if len(out) < 3:
    print("menos de 3 notícias válidas: noticias.json não foi alterado"); sys.exit(1)
json.dump({"ts": M["ts"], "itens": out[:16]}, open(os.path.join(R, "noticias.json"), "w"), ensure_ascii=False, separators=(",", ":"))
print("ok:", len(out[:16]), "notícias")
