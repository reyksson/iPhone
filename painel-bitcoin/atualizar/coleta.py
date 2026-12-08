#!/usr/bin/env python3
"""Coletor do Central IA Bitcoin.

Busca dados públicos (Bitstamp, alternative.me, Deribit, mempool.space, blockchain.info, CoinGecko, bitcoin-data.com,
os feeds de InfoMoney, Livecoins, Portal do Bitcoin, Money Times e g1), calcula as leituras dos indicadores e grava:
  painel-bitcoin/live.json            -> preços, velas reais, referências e leituras (vai para a página)
  painel-bitcoin/atualizar/manchetes.json -> matérias das últimas 24 h com o texto, para o Claude ler e classificar em noticias.json
Nenhum valor é inventado: fonte que falha deixa o indicador sem leitura (e a falha vai para live.json em "falhas").
Sinal: de -1 (aguarde) a +1 (compre); 0 = só informativo, não entra na nota.
"""
import hashlib, html, json, math, re, os, subprocess, sys, time, urllib.parse, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NOW = int(time.time())
FALHAS = []
FULL = {}  # fechamentos longos de cada ativo e tempo gráfico, para testar a regra da carteira
LIXO = {"Vietnam.vn", "SpaceMoney", "Mais Minas", "CoinMarketCap", "Changelly", "Coinbase"}  # fontes que só trazem ruído para o tema


def get(url, as_json=True, t=25, ua="Mozilla/5.0"):
    try:
        for n_ in range(3):  # até 3 tentativas: as fontes gratuitas às vezes cortam a resposta
            try:
                r = subprocess.run(["curl", "-sL", "-m", str(t)] + (["-A", ua] if ua else []) + [url], capture_output=True, timeout=t + 5)
                if r.returncode != 0 or not r.stdout:
                    raise RuntimeError("curl %s" % r.returncode)
                return json.loads(r.stdout) if as_json else r.stdout.decode("utf-8", "replace")
            except Exception:
                if n_ == 2: raise
                time.sleep(3)
    except Exception as e:  # noqa
        FALHAS.append("%s: %s" % (urllib.parse.urlparse(url).netloc + urllib.parse.urlparse(url).path[:40], str(e)[:60]))
        return None


def nf(v, d=0):
    s = f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")
    return s


def pct(v, d=1):
    return ("+" if v >= 0 else "−") + nf(abs(v), d) + "%"


def cl(v, a=-1.0, b=1.0):
    return max(a, min(b, v))


def kmil(v):
    return nf(v / 1000, 1) + " mil"


# ---------- séries ----------
def ohlc(pair, step, limit):
    j = get(f"https://www.bitstamp.net/api/v2/ohlc/{pair}/?step={step}&limit={limit}")
    try:
        return [[int(x["timestamp"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x["volume"])] for x in j["data"]["ohlc"]]
    except Exception:
        return []


def weekly(d):
    out = {}
    for t, o, h, l, c, v in d:
        k = (t - 345600) // 604800  # semanas começando na segunda (epoch foi quinta)
        if k not in out:
            out[k] = [k * 604800 + 345600, o, h, l, c, v]
        else:
            w = out[k]; w[2] = max(w[2], h); w[3] = min(w[3], l); w[4] = c; w[5] += v
    return [out[k] for k in sorted(out)]


def sma(a, n):
    return sum(a[-n:]) / n if len(a) >= n else None


def ema(a, n):
    k = 2 / (n + 1); v = a[0]; out = []
    for x in a:
        v = x * k + v * (1 - k); out.append(v)
    return out


def rsi(a, n=14):
    g = l = 0.0
    for i in range(1, len(a)):
        d = a[i] - a[i - 1]; up = max(d, 0); dn = max(-d, 0)
        if i <= n:
            g += up / n; l += dn / n
        else:
            g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


def atr(d, n=14):
    v = None
    for i in range(1, len(d)):
        tr = max(d[i][2] - d[i][3], abs(d[i][2] - d[i - 1][4]), abs(d[i][3] - d[i - 1][4]))
        v = tr if v is None else (v * (n - 1) + tr) / n
    return v


def adx(d, n=14):
    tr = pd = md = 0.0; ad = None; p1 = m1 = 0
    for i in range(1, len(d)):
        c, p = d[i], d[i - 1]; u = c[2] - p[2]; dw = p[3] - c[3]
        t = max(c[2] - c[3], abs(c[2] - p[4]), abs(c[3] - p[4]))
        tr = tr - tr / n + t; pd = pd - pd / n + (u if u > dw and u > 0 else 0); md = md - md / n + (dw if dw > u and dw > 0 else 0)
        p1 = 100 * pd / (tr or 1); m1 = 100 * md / (tr or 1); dx = 100 * abs(p1 - m1) / ((p1 + m1) or 1)
        ad = dx if ad is None else (ad * (n - 1) + dx) / n
    return ad, p1, m1


def supertrend(d, n=10, m=3):
    at = None; up = dn = 0.0; dr = 1
    for i in range(1, len(d)):
        tr = max(d[i][2] - d[i][3], abs(d[i][2] - d[i - 1][4]), abs(d[i][3] - d[i - 1][4]))
        at = tr if at is None else (at * (n - 1) + tr) / n
        mid = (d[i][2] + d[i][3]) / 2; u = mid - m * at; l = mid + m * at
        up = max(u, up) if d[i - 1][4] > up else u
        dn = min(l, dn) if d[i - 1][4] < dn else l
        if dr == 1 and d[i][4] < up: dr = -1
        elif dr == -1 and d[i][4] > dn: dr = 1
    return dr


def sd(a):
    m = sum(a) / len(a)
    return math.sqrt(sum((x - m) ** 2 for x in a) / len(a))


# ---------- Regra da carteira: só vale onde o histórico real mostra 70% de acerto (exigência escolhida pelo dono do app) ----------
ACERTO = 0; FATOR = 1.2  # ACERTO 0: o que aprova é o lucro, não a taxa de acerto
# Duas regras são testadas em cada ativo e tempo gráfico com até 1.000 velas reais (Bitcoin diário: últimos 2.000 dias; semanal: desde 2013):
#  "rev"  (retorno à média): compra esticado para baixo (nota 0,6 / 0,8 / 0,95), alvo na média de 20 velas + 0, 0,5 ou
#         1 desvio, stop 1,5 / 2,5 / 4 desvios abaixo da entrada;
#  "tend" (seguir tendência): compra quando o fechamento passa do maior das 20 velas anteriores e sai quando fecha abaixo
#         do menor das últimas 5, 10 ou 20. Não tem alvo fixo: ganha pouco na maioria e muito quando a tendência dura.
# Desconta 0,1% de taxa em cada ponta. Os primeiros 60% das velas escolhem a variação (a de maior lucro somado); os
# últimos 40% conferem. Só é aprovada com resultado médio positivo e ganhos
# somados de pelo menos 1,2 vez as perdas somadas (FATOR, escolha do autor) nas DUAS partes. Passado não garante futuro.
def notas(C):
    sc = [0.0] * len(C); mu = [0.0] * len(C); dv = [0.0] * len(C)
    for i in range(29, len(C)):
        a = C[max(0, i - 39):i + 1]; r = rsi(a, 14); w = a[-20:]; m = sum(w) / 20; d = sd(w) or 1e-9
        sc[i] = (cl((50 - r) / 20) + cl(-(a[-1] - m) / (2 * d))) / 2; mu[i] = m; dv[i] = d
    return sc, mu, dv


def simula(C, sc, mu, dv, th, k, m):
    tr = []; pos = None
    for i in range(30, len(C)):
        c = C[i]
        if pos and (c >= pos[1] or c <= pos[2] or sc[i] <= -0.6):
            tr.append((pos[3], c / pos[0] - 1 - 0.002)); pos = None
        if not pos and sc[i] >= th:
            pos = (c, max(mu[i] + k * dv[i], c * 1.002), c - m * dv[i], i)
    return tr


def simula_tend(C, n, x):
    tr = []; pos = None
    for i in range(30, len(C)):
        c = C[i]
        if pos:
            if c < min(C[i - x:i]): tr.append((pos[1], c / pos[0] - 1 - 0.002)); pos = None
        elif c > max(C[i - n:i]): pos = (c, i)
    return tr


def _est(a):
    g = sum(r for r in a if r > 0); l = -sum(r for r in a if r < 0)
    nw = sum(1 for r in a if r > 0)
    return {"n": len(a), "w": nw / len(a), "m": sum(a) / len(a), "f": g / l if l else 9.0, "g": g / nw if nw else 0.0, "p": l / (len(a) - nw) if len(a) > nw else 0.0}


def _passa(e): return e["w"] >= ACERTO and e["m"] > 0 and e["f"] >= FATOR


def aprova(C):
    sc, mu, dv = notas(C); corte = int(len(C) * .6); cand = []
    for th in (.6, .8, .95):
        for k in (0, .5, 1):
            for m in (1.5, 2.5, 4): cand.append(({"tp": "rev", "th": th, "k": k, "m": m}, simula(C, sc, mu, dv, th, k, m)))
    for x in (5, 10, 20): cand.append(({"tp": "tend", "n": 20, "x": x}, simula_tend(C, 20, x)))
    best = {}
    for par, tr in cand:
        a = [r for i, r in tr if i < corte]; b = [r for i, r in tr if i >= corte]
        if len(a) < 10 or len(b) < 8: continue  # amostra mínima: 10 operações no ajuste e 8 na conferência
        ea = _est(a)
        if _passa(ea) and (par["tp"] not in best or sum(a) > best[par["tp"]][0]): best[par["tp"]] = (sum(a), par, ea, _est(b), sum(b))
    ok = [v for v in best.values() if _passa(v[3])]
    if not ok: return None
    _, par, ea, eb, _ = max(ok, key=lambda v: v[4])  # se as duas regras passam, fica a de maior lucro na conferência
    return dict(par, nc=ea["n"], wc=round(ea["w"] * 100), nv=eb["n"], wv=round(eb["w"] * 100), mc=round(ea["m"] * 100, 2), mv=round(eb["m"] * 100, 2),
                fc=round(ea["f"], 2), fv=round(eb["f"], 2), gv=round(eb["g"] * 100, 2), pv=round(eb["p"] * 100, 2))


IND = {}


def put(nome, leitura, sinal, expl=None, data=None):
    IND[nome] = [leitura, round(cl(sinal), 2), expl, data]


# Cesta de ativos: todos os pares em dólar da Bitstamp com pelo menos 100 dias de história e volume mediano de
# US$ 20 mil por dia (os dois limites são escolha do autor), fora moedas estáveis e moedas de governo (oscilação
# diária abaixo de 0,5%). Para cada um: retorno de 90 e 30 dias ("eficácia"), oscilação diária e retorno de 90 dias
# dividido pela oscilação do período ("eficiência"). Vão para a página os 60 de maior volume; a página ordena.
# No teste de 22 meses (dez/2026) nenhum critério escolheu ativos que ganhassem da média com consistência.
def cesta():
    ms = get("https://www.bitstamp.net/api/v2/markets/", t=15)
    if not ms: return None
    it = []; ruins = 0
    for m in ms:
        if m.get("counter_currency") != "USD" or m.get("market_type", "SPOT") != "SPOT" or m.get("trading") != "Enabled": continue
        j = get(f"https://www.bitstamp.net/api/v2/ohlc/{m['market_symbol']}/?step=86400&limit=120", t=12)
        try: k = [(float(x["close"]), float(x["volume"])) for x in j["data"]["ohlc"]]
        except Exception:
            ruins += 1
            if ruins >= 5: FALHAS.append("cesta: fonte falhando, lista incompleta"); break
            continue
        time.sleep(.1)
        if len(k) < 100: continue
        c = [x[0] for x in k[-91:]]; r = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]; dv = sd(r)
        v = sorted(x[0] * x[1] for x in k[-30:])[15]
        if dv < .005 or v < 20000: continue
        it.append({"a": m["base_currency"], "nome": m.get("description", "").split(" / ")[0], "px": c[-1], "r90": round((c[-1] / c[0] - 1) * 100, 1),
                   "r30": round((c[-1] / c[-31] - 1) * 100, 1), "osc": round(dv * 100, 2), "ef": round((c[-1] / c[0] - 1) / (dv * 90 ** .5), 2), "vol": round(v)})
    it.sort(key=lambda x: -x["vol"])
    return {"ts": NOW, "n": len(it), "itens": it[:60]} if it else None


def main():
    out = {"ts": NOW, "precos": {}, "velas": {}, "ref": {}, "ind": IND, "falhas": FALHAS}
    pares = {"BTC": "btcusd", "ETH": "ethusd", "NEAR": "nearusd", "OURO": "paxgusd"}
    steps = {1: 60, 5: 300, 15: 900, 60: 3600, 240: 14400, 1440: 86400}
    tick = {}
    for a, pr in pares.items():
        t = get(f"https://www.bitstamp.net/api/v2/ticker/{pr}/")
        if t:
            last = float(t["last"]); chg = float(t.get("percent_change_24") or 0)
            tick[a] = t
            out["precos"][a] = {"p": last, "v24": chg, "ant": last / (1 + chg / 100) if chg > -99 else last}
        for tf, st in steps.items():
            k = ohlc(pr, st, 1000)
            if k: FULL[f"{a}|{tf}"] = [x[4] for x in k]
            if tf == 1440:
                wk = weekly(k)
                if wk: FULL[f"{a}|10080"] = [x[4] for x in wk]
                wk = wk[-150:]
                if wk: out["velas"][f"{a}|10080"] = [[x[0], x[1], x[2], x[3], x[4]] for x in wk]
                if a == "BTC": dbtc = k
                if a == "OURO": dgold = k
                if a == "ETH": deth = k
                k = k[-300:]
            if k: out["velas"][f"{a}|{tf}"] = [[x[0], x[1], x[2], x[3], x[4]] for x in k]
    if "BTC" not in out["precos"] or not locals().get("dbtc"):
        print("sem preço do Bitcoin: nada gravado"); sys.exit(1)
    p = out["precos"]["BTC"]["p"]

    # histórico diário longo: arquivo do repositório (2013+) + últimas velas da Bitstamp
    hist = {}
    try:
        j = json.load(open(os.path.join(ROOT, "data-btc-diario.json")))
        for i in range(len(j["c"])):
            hist[j["t0"] + i * 86400] = [j["t0"] + i * 86400, j["o"][i], j["h"][i], j["l"][i], j["c"][i], 0]
    except Exception as e:
        FALHAS.append("histórico local: %s" % e)
    for x in dbtc: hist[x[0]] = x
    D = [hist[k] for k in sorted(hist)]
    C = [x[4] for x in D]; W = weekly(D); WC = [x[4] for x in W]
    FULL["BTC|1440"] = C[-2000:]  # só a fase atual (cerca de 5 anos e meio): o Bitcoin de 2013 a 2020 se comportava de outro jeito
    FULL["BTC|10080"] = WC[:]
    try:
        cs = cesta()
        if cs: out["cesta"] = cs
    except Exception as e: FALHAS.append("cesta: %s" % str(e)[:60])
    out["regra"] = {}; out["regra_n"] = 0
    for key_, cl_ in FULL.items():
        if len(cl_) < 200 or int(key_.split("|")[1]) < 60: continue  # a leitura é de hora em hora: abaixo de 1h não dá para seguir a indicação
        out["regra_n"] += 1
        r_ = aprova(cl_)
        if r_: out["regra"][key_] = r_
    hoje = time.strftime("%d/%m", time.gmtime(NOW))

    # ----- Tendência -----
    ma200 = sma(C, 200); ma200w = sma(WC, 200); ath = max(x[2] for x in D)
    out["ref"].update({"ma200d": ma200, "ma200w": ma200w, "ath": ath, "d24": out["precos"]["BTC"]["ant"], "d7": C[-8]})
    ma50 = sma(C, 50)
    put("Cruzamento das médias de 50 e 200 dias", f"média de 50 ({kmil(ma50)}) {'acima' if ma50 > ma200 else 'abaixo'} da de 200 ({kmil(ma200)})", .6 if ma50 > ma200 else -.6,
        "Média curta abaixo da longa (a 'cruz da morte') indica tendência de baixa; acima, de alta.")
    m20w = sma(WC, 20)
    put("Média de 20 semanas", f"{kmil(p)} vs {kmil(m20w)} · {'acima' if p > m20w else 'abaixo'}", .6 if p > m20w else -.6, "Acima da média de 20 semanas o mercado costuma estar em fase de alta.")
    hi20 = max(x[2] for x in D[-21:-1]); lo20 = min(x[3] for x in D[-21:-1]); q = (p - lo20) / ((hi20 - lo20) or 1)
    put("Canal de Donchian de 20 dias", "rompeu a máxima de 20 dias" if q > 1 else "perdeu a mínima de 20 dias" if q < 0 else f"{nf(q * 100)}% da faixa de 20 dias ({kmil(lo20)} a {kmil(hi20)})", cl((q - .5) * 1.6),
        "Romper a máxima de 20 dias é sinal clássico de tendência de alta; perder a mínima, de baixa.")
    hi52 = max(x[2] for x in D[-365:]); lo52 = min(x[3] for x in D[-365:]); q52 = (p - lo52) / ((hi52 - lo52) or 1)
    put("Máxima e mínima de 52 semanas", f"{nf((p / lo52 - 1) * 100)}% acima da mínima e {nf((1 - p / hi52) * 100)}% abaixo da máxima do ano", cl((q52 - .5) * 1.2),
        "Perto da mínima do ano a tendência é de baixa; perto da máxima, de alta.")
    ma200_30 = sum(C[-230:-30]) / 200; inc = (ma200 / ma200_30 - 1) * 100
    put("Inclinação da média de 200 dias", f"{pct(inc)} em 30 dias", cl(inc / 4), "Média longa subindo confirma alta de fundo; caindo, baixa de fundo.")
    r12 = (p / C[-366] - 1) * 100
    put("Retorno de 12 meses", pct(r12), cl(r12 / 50), "O que subiu nos últimos 12 meses tende a continuar subindo, e o contrário (efeito momento).")
    ax, pdi, mdi = adx(D[-200:])
    put("ADX (força da tendência)", f"ADX {nf(ax)} · {'compradores' if pdi > mdi else 'vendedores'} no comando" if ax >= 20 else f"ADX {nf(ax)} · sem tendência forte", (0.6 if pdi > mdi else -0.6) if ax >= 25 else 0,
        "Acima de 25 há tendência forte; quem manda (compradores ou vendedores) define o lado.")
    def mid(n, off=0):
        w = D[len(D) - n - off:len(D) - off]; return (max(x[2] for x in w) + min(x[3] for x in w)) / 2
    sa = (mid(9, 26) + mid(26, 26)) / 2; sb = mid(52, 26); top, bot = max(sa, sb), min(sa, sb)
    put("Nuvem de Ichimoku diária", "preço acima da nuvem" if p > top else "preço abaixo da nuvem" if p < bot else "preço dentro da nuvem", .6 if p > top else -.6 if p < bot else 0,
        "Acima da nuvem, tendência de alta; abaixo, de baixa; dentro, indefinição.")
    stw = supertrend(W[-120:])
    put("Supertrend semanal", "tendência semanal de alta" if stw == 1 else "tendência semanal de baixa", .6 * stw, "Segue a tendência com base na oscilação: só vira quando o preço rompe a faixa.")
    e21 = ema(WC, 21)[-1]
    put("Média de 21 semanas exponencial", f"{kmil(p)} vs {kmil(e21)} · {'acima' if p > e21 else 'abaixo'}", .5 if p > e21 else -.5, "Com a média de 20 semanas, forma a 'faixa de suporte do mercado de alta'.")

    # ----- Momento -----
    if "ETH" in out["precos"]:
        v = out["precos"]["ETH"]["v24"]
        put("Ethereum em 24 horas (apetite a risco)", pct(v), cl(v / 8) * .6, "Quando as outras criptos também caem, falta apetite a risco; quando sobem juntas, sobra.")
    r = rsi(C[-250:])
    put("IFR de 14 dias", f"IFR {nf(r)}" + (" · sobrevendido" if r < 30 else " · sobrecomprado" if r > 70 else ""), cl((50 - r) / 25), "Abaixo de 30 o preço está esticado para baixo e costuma respirar; acima de 70, o contrário.")
    rw = rsi(WC[-250:])
    put("IFR semanal", f"IFR {nf(rw)}" + (" · sobrevendido" if rw < 30 else " · sobrecomprado" if rw > 70 else ""), cl((50 - rw) / 25), "IFR semanal abaixo de 30 é raro e, no histórico, apareceu perto de fundos de ciclo.")
    e12, e26 = ema(C[-300:], 12), ema(C[-300:], 26); mac = [a - b for a, b in zip(e12, e26)]; sg = ema(mac, 9); h = mac[-1] - sg[-1]
    put("MACD diário", "histograma positivo: força subindo" if h >= 0 else "histograma negativo: força caindo", .5 if h >= 0 else -.5, "Mostra se a força de curto prazo está acelerando para cima ou para baixo.")
    hi14 = max(x[2] for x in D[-14:]); lo14 = min(x[3] for x in D[-14:]); k = (p - lo14) / ((hi14 - lo14) or 1) * 100
    put("Estocástico", f"{nf(k)} de 100" + (" · fundo da faixa" if k < 20 else " · topo da faixa" if k > 80 else ""), cl((50 - k) / 40), "Onde o preço está dentro da faixa dos últimos 14 dias.")
    roc = (p / C[-31] - 1) * 100
    put("Taxa de mudança de 30 dias", pct(roc), cl(roc / 20), "Variação em 30 dias: mede a direção e a força do movimento recente.")
    if locals().get("dgold") and len(dgold) > 31 and "OURO" in out["precos"]:
        g = out["precos"]["OURO"]["p"]; rg = (g / dgold[-31][4] - 1) * 100
        put("Força relativa BTC vs ouro", f"Bitcoin {pct(roc)} vs ouro {pct(rg)} em 30 dias", cl((roc - rg) / 20) * .5, "Bitcoin perdendo do ouro indica fuga para segurança; ganhando, apetite a risco.")
        g7 = (g / dgold[-8][4] - 1) * 100
        put("Ouro", f"US$ {nf(g)} · {pct(g7)} em 7 dias (PAXG)", cl(g7 / 3) * .3, "Ouro caindo junto com tudo sugere falta de liquidez; subindo, busca por proteção.")

    # ----- Volatilidade -----
    a14 = atr(D[-100:])
    put("ATR de 14 dias", f"US$ {nf(a14)} por dia ({nf(a14 / p * 100, 1)}% do preço)", 0, "Tamanho médio do movimento diário. Serve para definir o stop e o tamanho da posição, não a direção.")
    lr = [math.log(C[i] / C[i - 1]) for i in range(len(C) - 30, len(C))]; rv = sd(lr) * math.sqrt(365) * 100
    put("Volatilidade realizada de 30 dias", f"{nf(rv)}% ao ano", 0, "Quanto o preço oscilou de fato nos últimos 30 dias.")
    w20 = C[-20:]; bw = 4 * sd(w20) / (sum(w20) / 20) * 100
    put("Largura das Bandas de Bollinger", f"{nf(bw, 1)}% do preço", 0, "Bandas apertadas costumam anteceder um movimento forte; largas mostram mercado já agitado.")
    dv = get(f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC&resolution=1D&start_timestamp={(NOW - 45 * 86400) * 1000}&end_timestamp={NOW * 1000}")
    try:
        dd = [x[4] for x in dv["result"]["data"]]; dvol = dd[-1]
        put("Volatilidade implícita (DVOL)", f"{nf(dvol)}% ao ano", 0, "Quanta oscilação o mercado de opções espera para os próximos 30 dias.")
        put("Prêmio de risco de variância", f"esperada {nf(dvol)}% vs realizada {nf(rv)}%", 0, "Se a esperada está muito acima da realizada, o mercado paga caro por proteção: sinal de medo.")
        ch = [dd[i] - dd[i - 1] for i in range(1, len(dd))]
        put("Volatilidade da volatilidade", f"DVOL varia {nf(sd(ch[-30:]), 1)} pontos por dia", 0, "Mede o quanto o próprio medo oscila.")
    except Exception:
        pass

    # ----- Derivativos (Deribit) -----
    bk = get("https://www.deribit.com/api/v2/public/get_book_summary_by_instrument?instrument_name=BTC-PERPETUAL")
    try:
        b = bk["result"][0]; f8 = b["funding_8h"] * 100; oi = b["open_interest"]
        put("Taxa de financiamento", f"{pct(f8, 3)} a cada 8 h · " + ("quem aposta na queda paga" if f8 < 0 else "quem aposta na alta paga"), cl(-f8 / 0.05) * .5,
            "Negativa: há excesso de apostas na queda (short), o que costuma anteceder repiques. Muito positiva: excesso de otimismo.")
        put("Interesse em aberto", f"US$ {nf(oi / 1e6)} mi no perpétuo da Deribit", 0, "Total de contratos abertos. Subindo com o preço confirma o movimento; muito alto aumenta o risco de liquidações.")
        bs = (b["mark_price"] / b["estimated_delivery_price"] - 1) * 100
        put("Base do contrato perpétuo", f"{pct(bs, 3)} sobre o preço à vista", cl(-bs / 0.1) * .3, "Perpétuo abaixo do à vista mostra pessimismo dos alavancados; acima, otimismo.")
    except Exception:
        pass
    op = get("https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option", t=40)
    try:
        puts = calls = vol = 0.0; exp = {}
        for o in op["result"]:
            nm = o["instrument_name"].split("-"); oi_ = o.get("open_interest") or 0
            if nm[-1] == "P": puts += oi_
            else: calls += oi_
            vol += o.get("volume_usd") or 0; exp[nm[1]] = exp.get(nm[1], 0) + oi_
        pc = puts / (calls or 1)
        put("Razão put/call", f"{nf(pc, 2)} · " + ("mais proteção contra queda" if pc > 1 else "mais apostas na alta"), cl((pc - .7) / .6) * .3,
            "Muitas puts (proteção contra queda) mostram medo; em excesso, costuma ser sinal contrário.")
        put("Volume de opções", f"US$ {nf(vol / 1e6)} mi em 24 h na Deribit", 0, "Volume alto de opções indica que o mercado espera movimento.")
        def exd(s):
            try: return time.mktime(time.strptime(s, "%d%b%y"))
            except Exception: return 9e18
        prox = sorted((exd(k_), k_, v_) for k_, v_ in exp.items() if exd(k_) > NOW - 86400)[:6]
        mx = max(prox, key=lambda x: x[2])
        put("Vencimentos de opções", f"maior vencimento próximo: {time.strftime('%d/%m', time.localtime(mx[0]))} com {nf(mx[2] / 1000, 1)} mil BTC em aberto", 0, "Vencimentos grandes costumam trazer oscilação perto da data.")
    except Exception:
        pass

    # ----- On-chain -----
    def bd(ep, key):
        j = get(f"https://bitcoin-data.com/v1/{ep}/last")
        try: return float(j[key]), j["d"][8:10] + "/" + j["d"][5:7]
        except Exception: return None, None
    v, d_ = bd("realized-price", "realizedPrice")
    if v: out["ref"]["mvrv"] = v; out["ref"]["mvrv_d"] = d_
    v, d_ = bd("lth-realized-price", "lthRealizedPrice")
    if v: out["ref"]["lth"] = v
    v, d_ = bd("sth-realized-price", "sthRealizedPrice")
    if v: out["ref"]["sth"] = v
    v, d_ = bd("nupl", "nupl")
    if v is not None:
        put("NUPL (lucro ou prejuízo latente)", f"{nf(v, 2)} · " + ("mercado no prejuízo" if v < 0 else "pouco lucro no mercado" if v < .25 else "lucro moderado" if v < .6 else "euforia"), .8 if v < 0 else .4 if v < .25 else -.6 if v > .6 else .1,
            "Mostra se o mercado como um todo está no lucro ou no prejuízo. Perto de zero ou negativo foi zona de fundo no histórico.", d_)
    for ep, key, nome in (("sopr", "sopr", "SOPR"), ("asopr", "asopr", "SOPR ajustado")):
        v, d_ = bd(ep, key)
        if v is not None:
            put(nome, f"{nf(v, 3)} · " + ("moedas vendidas no prejuízo" if v < 1 else "moedas vendidas no lucro"), .3 if v < 1 else -.1 if v > 1.05 else 0,
                "Abaixo de 1, quem vende está realizando prejuízo: típico de capitulação, que costuma vir perto de fundos.", d_)
    v, d_ = bd("puell-multiple", "puellMultiple")
    if v is not None:
        put("Múltiplo de Puell", f"{nf(v, 2)} · " + ("receita dos mineradores muito baixa" if v < .5 else "receita dos mineradores abaixo da média" if v < 1 else "acima da média"), .8 if v < .5 else .4 if v < .8 else -.6 if v > 2.5 else 0,
            "Compara a receita dos mineradores com a média do ano. Muito baixo coincidiu com fundos; muito alto, com topos.", d_)
    v, d_ = bd("reserve-risk", "reserveRisk")
    if v is not None:
        put("Reserve Risk", f"{nf(v * 1000, 2)} milésimos · " + ("zona historicamente boa para o longo prazo" if v < .0026 else "zona neutra" if v < .02 else "zona de risco"), .5 if v < .0026 else -.6 if v > .02 else 0,
            "Compara o preço com a convicção de quem guarda há muito tempo. Baixo = bom risco × retorno de longo prazo.", d_)
    v, d_ = bd("rhodl-ratio", "rhodlRatio")
    if v is not None:
        put("RHODL", nf(v), 0, "Compara moedas novas com antigas. Sem faixa calibrada no app: só informativo.", d_)
    v, d_ = bd("nvts", "nvts")
    if v is not None:
        put("NVT", f"{nf(v)} · " + ("rede barata pelo uso" if v < 45 else "rede cara pelo uso" if v > 150 else "faixa normal"), .4 if v < 45 else -.4 if v > 150 else 0,
            "Valor de mercado dividido pelo volume transferido na rede: uma espécie de preço/lucro do Bitcoin.", d_)
    hr = get("https://mempool.space/api/v1/mining/hashrate/3m")
    try:
        hs = [x["avgHashrate"] for x in hr["hashrates"]]; m30 = sum(hs[-30:]) / 30; m60 = sum(hs[-60:]) / 60
        put("Hash ribbons", f"poder de mineração: média de 30 dias {'abaixo' if m30 < m60 else 'acima'} da de 60 ({pct((m30 / m60 - 1) * 100)})", -.2 if m30 < m60 else .3,
            "Média curta abaixo da longa indica mineradores desligando máquinas (capitulação). A recuperação depois disso foi sinal de compra no histórico.")
    except Exception:
        pass
    da = get("https://mempool.space/api/v1/difficulty-adjustment")
    try:
        ch = da["difficultyChange"]
        put("Dificuldade de mineração", f"próximo ajuste estimado em {pct(ch)}", cl(ch / 10) * .3, "Dificuldade caindo mostra mineradores saindo da rede; subindo, confiança e investimento.")
    except Exception:
        pass
    ua = get("https://api.blockchain.info/charts/n-unique-addresses?timespan=60days&format=json")
    try:
        ys = [x["y"] for x in ua["values"]]; a7 = sum(ys[-7:]) / 7; a30 = sum(ys[-30:]) / 30
        put("Endereços ativos", f"{nf(a7 / 1000)} mil por dia · {pct((a7 / a30 - 1) * 100)} vs a média de 30 dias", cl((a7 / a30 - 1) * 5) * .4, "Mais endereços ativos indicam mais uso da rede.")
    except Exception:
        pass

    # ----- Fluxo / Sentimento (CoinGecko, Bitstamp, alternative.me) -----
    try:
        t = tick["BTC"]; v24 = float(t["volume"]); vavg = sum(x[5] for x in dbtc[-31:-1]) / 30; rel = v24 / (vavg or 1); chg = out["precos"]["BTC"]["v24"]
        put("Volume à vista", f"{nf(rel, 1)} vez(es) a média de 30 dias (Bitstamp)", cl((rel - 1) * (1 if chg > 0 else -1) * .5, -.4, .4), "Volume alto confirma o movimento do dia, para cima ou para baixo.")
    except Exception:
        pass
    ob = get("https://www.bitstamp.net/api/v2/order_book/btcusd/?group=1")
    try:
        bid = sum(float(q_) for pr_, q_ in ob["bids"] if float(pr_) >= p * .99); ask = sum(float(q_) for pr_, q_ in ob["asks"] if float(pr_) <= p * 1.01); im = (bid - ask) / ((bid + ask) or 1)
        put("Profundidade do livro de ofertas", f"{nf(bid)} BTC em compras vs {nf(ask)} BTC em vendas a até 1% do preço", cl(im) * .3, "Mais ordens de compra que de venda perto do preço dão sustentação de curto prazo.")
    except Exception:
        pass
    fg = get("https://api.alternative.me/fng/?limit=1")
    try:
        v = int(fg["data"][0]["value"]); nomes = "medo extremo" if v < 25 else "medo" if v < 45 else "neutro" if v <= 55 else "ganância" if v <= 75 else "ganância extrema"
        out["fg"] = v
        put("Medo e ganância", f"{v} de 100 · {nomes}", .3 if v < 25 else -.3 if v > 75 else 0,
            "Nos dados desde 2018, medo extremo não marcou fundo com segurança: um ano depois o Bitcoin subiu em 58% das vezes (mediana +31%), quase o mesmo que nos outros humores.")
    except Exception:
        pass
    gl = get("https://api.coingecko.com/api/v3/global")
    try:
        dom = gl["data"]["market_cap_percentage"]["btc"]
        put("Dominância do Bitcoin", f"{nf(dom, 1)}% do mercado cripto", 0, "Dominância subindo em queda mostra fuga das altcoins para o Bitcoin: mercado defensivo.")
    except Exception:
        pass
    time.sleep(2)
    mk = get("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=60&price_change_percentage=30d")
    try:
        ST = {"usdt", "usdc", "dai", "usde", "fdusd", "usds", "pyusd", "tusd", "usd1", "usdd", "busd"}
        btc = next(x for x in mk if x["symbol"] == "btc"); b30 = btc.get("price_change_percentage_30d_in_currency") or 0
        alts = [x for x in mk if x["symbol"] not in ST and x["symbol"] not in ("btc", "wbtc", "steth", "wsteth", "weth") and x.get("price_change_percentage_30d_in_currency") is not None][:50]
        beat = sum(1 for x in alts if x["price_change_percentage_30d_in_currency"] > b30) / (len(alts) or 1) * 100
        put("Índice de temporada das altcoins", f"{nf(beat)}% das maiores altcoins ganharam do Bitcoin em 30 dias", 0, "Acima de 75% é 'temporada das altcoins' (mercado eufórico); abaixo de 25%, 'temporada do Bitcoin'.")
        stc = sum(x["market_cap"] for x in mk if x["symbol"] in ST)
        put("Stablecoins nas corretoras (SSR)", f"valor do Bitcoin = {nf(btc['market_cap'] / stc, 1)} vezes o total de stablecoins", 0, "Quanto menor, maior o 'poder de compra' parado em dólares digitais esperando para entrar.")
    except Exception:
        pass
    time.sleep(2)
    us = get("https://api.coingecko.com/api/v3/coins/tether/market_chart?vs_currency=usd&days=30&interval=daily")
    try:
        mc = [x[1] for x in us["market_caps"]]; ch = (mc[-1] / mc[0] - 1) * 100
        put("Emissão de stablecoins", f"USDT {pct(ch)} em 30 dias (US$ {nf(mc[-1] / 1e9)} bi)", cl(ch / 3) * .5, "Stablecoins sendo emitidas indicam dinheiro novo entrando em cripto; encolhendo, dinheiro saindo.")
    except Exception:
        pass
    eu = ohlc("eurusd", 86400, 40)
    if len(eu) > 31:
        e = eu[-1][4]; c30 = (eu[-31][4] / e - 1) * 100  # dólar subindo = euro caindo
        put("Dólar (DXY)", f"dólar {pct(c30)} contra o euro em 30 dias (euro a US$ {nf(e, 3)})", cl(-c30 / 3) * .7, "Dólar forte costuma andar junto com Bitcoin fraco. Leitura pelo par euro/dólar, que é a maior parte do índice DXY.")


    # ----- Macro (FRED, dados públicos do Fed de St. Louis; diários saem com 1 a 3 dias de atraso) -----
    def fred(sid, dias=120):
        x = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={time.strftime('%Y-%m-%d', time.gmtime(NOW - dias * 86400))}", as_json=False, t=40, ua=None)
        r_ = []
        for ln in (x or "").splitlines()[1:]:
            a_ = ln.split(",")
            try: r_.append((a_[0], float(a_[1])))
            except Exception: pass
        if not r_ and x is not None: FALHAS.append("fred %s: sem dados" % sid)
        return r_
    dm = lambda d_: d_[8:10] + "/" + d_[5:7]
    def ago(r_, n): return r_[max(0, len(r_) - 1 - n)][1]
    r_ = fred("DGS10")
    if r_:
        v = r_[-1][1]; ch = v - ago(r_, 21)
        put("Treasury de 10 anos", f"{nf(v, 2)}% · {'+' if ch >= 0 else '−'}{nf(abs(ch), 2)} ponto em 1 mês", cl(-ch / .4) * .7, "Juro americano subindo tira dinheiro de ativos de risco como o Bitcoin; caindo, devolve.", dm(r_[-1][0]))
    r_ = fred("T10Y2Y")
    if r_:
        v = r_[-1][1]
        put("Curva de juros 2 e 10 anos", f"{'+' if v >= 0 else '−'}{nf(abs(v), 2)} ponto · " + ("invertida" if v < 0 else "normal"), 0, "Curva invertida (juro curto acima do longo) costuma anteceder recessões. Aqui é só informativa.", dm(r_[-1][0]))
    r_ = fred("VIXCLS")
    if r_:
        v = r_[-1][1]
        put("VIX", f"{nf(v, 1)} · " + ("bolsa calma" if v < 20 else "bolsa tensa" if v < 30 else "bolsa em pânico"), .2 if v < 20 else -.3 if v < 30 else -.6, "O 'índice do medo' das ações americanas. Acima de 30 o mercado inteiro corta risco.", dm(r_[-1][0]))
    r_ = fred("BAMLH0A0HYM2")
    if r_:
        v = r_[-1][1]; ch = v - ago(r_, 21)
        put("Spread de crédito high yield", f"{nf(v, 2)} pontos · {'+' if ch >= 0 else '−'}{nf(abs(ch), 2)} em 1 mês", cl(-ch / .8) * .6, "Quanto as empresas mais arriscadas pagam a mais para tomar dinheiro. Abrindo, o crédito está secando.", dm(r_[-1][0]))
    r_ = fred("WALCL", 200)
    if len(r_) > 13:
        v = r_[-1][1]; ch = (v / ago(r_, 13) - 1) * 100
        put("Balanço do Fed", f"US$ {nf(v / 1e6, 2)} tri · {pct(ch)} em 3 meses", cl(ch / 2) * .5, "Balanço crescendo é o Fed colocando dinheiro no sistema; encolhendo, tirando.", dm(r_[-1][0]))
    r_ = fred("M2SL", 500)
    if len(r_) > 12:
        v = r_[-1][1]; ch = (v / ago(r_, 12) - 1) * 100
        put("Liquidez global (M2)", f"M2 dos EUA {pct(ch)} em 12 meses", cl((ch - 3) / 5) * .6, "Mais dinheiro em circulação costuma chegar ao Bitcoin com alguns meses de atraso. Leitura só dos EUA, mensal.", r_[-1][0][5:7] + "/" + r_[-1][0][:4])
    r_ = fred("CPIAUCSL", 500)
    if len(r_) > 12:
        ch = (r_[-1][1] / ago(r_, 12) - 1) * 100
        put("Inflação (CPI)", f"{nf(ch, 1)}% em 12 meses", cl((3 - ch) / 2) * .5, "Inflação alta mantém os juros altos, o que pesa nos ativos de risco.", r_[-1][0][5:7] + "/" + r_[-1][0][:4])
    r_ = fred("NFCI", 200)
    if r_:
        v = r_[-1][1]
        put("Índice de condições financeiras", f"{nf(v, 2)} · " + ("condições frouxas" if v < 0 else "condições apertadas"), cl(-v / .6) * .5, "Índice do Fed de Chicago: abaixo de zero o dinheiro está fácil; acima, apertado.", dm(r_[-1][0]))
    r_ = fred("DFII10")
    if r_:
        v = r_[-1][1]; ch = v - ago(r_, 21)
        put("Juros reais", f"{nf(v, 2)}% · {'+' if ch >= 0 else '−'}{nf(abs(ch), 2)} ponto em 1 mês", cl(-ch / .4) * .6, "Juro acima da inflação. Quanto mais alto, menos atraente é guardar ativos que não pagam juros.", dm(r_[-1][0]))
    r_ = fred("DCOILWTICO")
    if r_:
        v = r_[-1][1]; ch = (v / ago(r_, 5) - 1) * 100
        put("Petróleo", f"US$ {nf(v, 2)} · {pct(ch)} em 1 semana (WTI)", cl(-ch / 10) * .4, "Petróleo disparando pressiona a inflação e os juros.", dm(r_[-1][0]))
    r_ = fred("DEXJPUS")
    if r_:
        v = r_[-1][1]
        put("Iene (USD/JPY)", f"{nf(v, 1)} ienes por dólar" + (" · zona de risco de intervenção" if v >= 158 else ""), -.4 if v >= 158 else 0, "Iene muito fraco aumenta o risco de intervenção do Japão, que costuma desmontar operações alavancadas no mundo todo.", dm(r_[-1][0]))
    r_ = fred("NASDAQCOM", 150)
    if len(r_) > 40:
        byd = {time.strftime('%Y-%m-%d', time.gmtime(x[0])): x[4] for x in D[-200:]}
        pr_ = [(v_, byd[d_]) for d_, v_ in r_ if d_ in byd]
        ra = [pr_[i][0] / pr_[i - 1][0] - 1 for i in range(1, len(pr_))][-30:]; rb = [pr_[i][1] / pr_[i - 1][1] - 1 for i in range(1, len(pr_))][-30:]
        ma_, mb_ = sum(ra) / len(ra), sum(rb) / len(rb)
        co = sum((a_ - ma_) * (b_ - mb_) for a_, b_ in zip(ra, rb)) / ((math.sqrt(sum((a_ - ma_) ** 2 for a_ in ra) * sum((b_ - mb_) ** 2 for b_ in rb))) or 1)
        put("Correlação com a Nasdaq", f"{nf(co, 2)} em 30 pregões · " + ("andam juntos" if co > .4 else "pouca ligação" if co > -.2 else "andam em sentidos opostos"), 0, "Perto de 1 o Bitcoin está se comportando como ação de tecnologia.", dm(r_[-1][0]))
        n30 = (pr_[-1][0] / pr_[-22][0] - 1) * 100; b30 = (pr_[-1][1] / pr_[-22][1] - 1) * 100
        put("Força relativa BTC vs ações", f"Bitcoin {pct(b30)} vs Nasdaq {pct(n30)} em 1 mês", cl((b30 - n30) / 20) * .4, "Bitcoin perdendo das ações mostra que o problema é específico de cripto; ganhando, que ele lidera.", dm(r_[-1][0]))
        put("Ações de inteligência artificial", f"Nasdaq {pct(n30)} em 1 mês", cl(n30 / 8) * .5, "O Bitcoin tem andado junto com as ações de tecnologia. Leitura pelo índice Nasdaq, onde elas pesam mais.", dm(r_[-1][0]))

    # ----- matérias: veículos que publicam o texto na própria lista (RSS), para a classificação ler a matéria e não só o título -----
    FEEDS = [("InfoMoney", "https://www.infomoney.com.br/feed/"), ("InfoMoney", "https://www.infomoney.com.br/tudo-sobre/bitcoin/feed/"), ("InfoMoney", "https://www.infomoney.com.br/tudo-sobre/criptomoedas/feed/"),
             ("Livecoins", "https://livecoins.com.br/feed/"), ("Portal do Bitcoin", "https://portaldobitcoin.uol.com.br/feed/"), ("Money Times", "https://www.moneytimes.com.br/feed/"),
             ("Money Times", "https://www.moneytimes.com.br/mercados/feed/"), ("g1 Economia", "https://g1.globo.com/rss/g1/economia/")]
    TEMA = re.compile(r"bitcoin|btc|cripto|ethereum|stablecoin|blockchain|binance|coinbase|strategy|etf|\bfed\b|federal reserve|juros|treasur|d[óo]lar|petr[óo]leo|infla[çc][ãa]o|payroll|nasdaq|wall street|bolsas|guerra|ormuz|tarifa|qu[âa]ntic|\bsec\b|recess", re.I)
    UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
    vistos = set(); man = []
    for fonte, u_ in FEEDS:
        x = get(u_, as_json=False, ua=UA)
        if not x: continue
        try:
            for it in ET.fromstring(x.encode("utf-8")).iter("item"):
                tt = (it.findtext("title") or "").strip(); lk = (it.findtext("link") or "").strip()
                corpo = it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or it.findtext("description") or ""
                txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", corpo, flags=re.S))).strip()
                try: ts = int(parsedate_to_datetime(it.findtext("pubDate")).timestamp())
                except Exception: continue
                key = tt.lower()[:60]
                if not tt or key in vistos or NOW - ts > 86400 or len(txt) < 400 or not TEMA.search(tt + " " + txt[:1500]): continue
                vistos.add(key); man.append({"i": hashlib.md5(tt.encode()).hexdigest()[:8], "t": tt, "fonte": fonte, "ts": ts, "link": lk, "texto": txt[:3500]})
        except Exception as e:
            FALHAS.append("rss %s: %s" % (fonte, str(e)[:60]))
    man.sort(key=lambda m: -m["ts"])
    json.dump({"ts": NOW, "manchetes": man[:40]}, open(os.path.join(HERE, "manchetes.json"), "w"), ensure_ascii=False, indent=0)
    # série ou indicador que falhou nesta rodada: reaproveita a última leitura boa (com no máximo 6 horas), em vez de deixar buraco
    try:
        old = json.load(open(os.path.join(ROOT, "live.json")))
        if NOW - old.get("ts", 0) < 6 * 3600:
            for k_, v_ in old.get("velas", {}).items(): out["velas"].setdefault(k_, v_)
            for k_, v_ in old.get("ind", {}).items():
                if k_ not in IND: IND[k_] = v_[:3] + [v_[3] or time.strftime("%d/%m %Hh", time.gmtime(old["ts"] - 3 * 3600))]
            for k_, v_ in old.get("ref", {}).items(): out["ref"].setdefault(k_, v_)
    except Exception:
        pass
    json.dump(out, open(os.path.join(ROOT, "live.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    try:
        import carteira
        cs = carteira.atualiza(out, os.path.join(ROOT, "carteira.json"), notas)
        print("carteira: patrimônio R$ %.2f · %d operações · %d leituras" % (cs["patrimonio"], len(cs["ops"]), len(cs["curva"])))
    except Exception as e:
        FALHAS.append("carteira: %s" % e)
    print(f"ok: BTC US$ {nf(p)} · {len(IND)} indicadores · {len(out['velas'])} séries · regra aprovada em {len(out['regra'])} de {out['regra_n']} · {len(man)} matérias · falhas: {len(FALHAS)}")
    for f in FALHAS: print("  falha:", f)


if __name__ == "__main__":
    main()
