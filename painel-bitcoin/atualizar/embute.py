#!/usr/bin/env python3
"""Gera dist/index.html: a página com os dados já dentro dela (live.json, noticias.json e carteira.json), para abrir
com dado real mesmo onde a página não consegue buscar os arquivos. Use --sem-carteira quando a carteira publicada não
pôde ser lida, para não embutir uma carteira recomeçada do zero."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
html = open(os.path.join(R, "central-ia.html"), encoding="utf-8").read()
tags = ""
ARQ = {"btc": "data-btc-diario", "spectral": "carteira_spectral"}
for nome in ("live", "noticias", "carteira", "spectral", "btc"):
    if nome == "carteira" and "--sem-carteira" in sys.argv: continue
    if nome == "spectral" and "--sem-spectral" in sys.argv: continue
    try: d = json.load(open(os.path.join(R, ARQ.get(nome, nome) + ".json")))
    except Exception as e: print("sem", nome, e); continue
    tags += '<script type="application/json" id="emb-%s">%s</script>\n' % (nome, json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
marca = "<!--DADOS-->"
if marca not in html: sys.exit("marca <!--DADOS--> não encontrada em central-ia.html")
os.makedirs(os.path.join(R, "dist"), exist_ok=True)
open(os.path.join(R, "dist", "index.html"), "w", encoding="utf-8").write(html.replace(marca, tags, 1))
print("ok: dist/index.html com", tags.count("<script"), "blocos de dados,", len(html) + len(tags), "bytes")
