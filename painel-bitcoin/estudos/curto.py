"""Estudo: regras para operar BTC em 5 e 15 minutos (ver CURTO.md).
Posição decidida no fechamento da vela i e mantida até o fechamento seguinte. Taxa cobrada a cada troca de posição.
Escolha dos parâmetros nos primeiros 70% das velas; validação nos 30% finais, sem mexer em nada."""
import json, sys, itertools
import numpy as np

K5 = np.array(json.load(open("dados/BTC_5.json")))

def agrega(K, n):
    m = len(K) // n * n; K = K[:m].reshape(-1, n, 6)
    return np.column_stack([K[:, 0, 0], K[:, 0, 1], K[:, :, 2].max(1), K[:, :, 3].min(1), K[:, -1, 4], K[:, :, 5].sum(1)])

def sma(x, n):
    c = np.cumsum(np.insert(x, 0, 0)); o = np.full(len(x), np.nan); o[n - 1:] = (c[n:] - c[:-n]) / n; return o

def sd(x, n):
    m = sma(x, n); m2 = sma(x * x, n); return np.sqrt(np.maximum(m2 - m * m, 0))

def rsi(c, n):
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0); dn = np.where(d < 0, -d, 0)
    a = 1 / n; ru = np.zeros_like(c); rd = np.zeros_like(c)
    for i in range(1, len(c)): ru[i] = ru[i - 1] + a * (up[i] - ru[i - 1]); rd[i] = rd[i - 1] + a * (dn[i] - rd[i - 1])
    return 100 - 100 / (1 + ru / np.maximum(rd, 1e-12))

def roll_max(x, n):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    o = np.full(len(x), np.nan); o[n - 1:] = sw(x, n).max(1); return o

def roll_min(x, n):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    o = np.full(len(x), np.nan); o[n - 1:] = sw(x, n).min(1); return o

def estado(ent_l, ent_s, sai_l, sai_s):
    """Máquina de estados: entra comprado/vendido no sinal, sai na condição de saída."""
    p = np.zeros(len(ent_l)); s = 0
    for i in range(len(p)):
        if s == 1 and sai_l[i]: s = 0
        elif s == -1 and sai_s[i]: s = 0
        if s == 0:
            if ent_l[i]: s = 1
            elif ent_s[i]: s = -1
        p[i] = s
    return p

# ---------- regras ----------
def regras(K, tf):
    t, o, h, l, c, v = K.T; R = {}
    hora = ((t // 3600) % 24).astype(int); dia = t // 86400
    # 1h para o filtro de tempo maior (média de 50 velas de 1 hora, só com velas já fechadas)
    passo = 3600 // (tf * 60); c1 = c[passo - 1::passo]; m1 = sma(c1, 50)
    f1 = np.full(len(c), np.nan); idx = np.arange(len(c)) // passo - 1; ok = idx >= 0
    f1[ok] = np.sign(c1[idx[ok]] - m1[idx[ok]])
    for n in (20, 50, 100, 200):
        m = sma(c, n); R[f"media {n} (L/S)"] = np.nan_to_num(np.sign(c - m))
        R[f"media {n} só compra"] = np.nan_to_num((c > m).astype(float))
        R[f"media {n} + filtro 1h"] = np.nan_to_num(np.where(np.sign(c - m) == f1, f1, 0))
    for n in (20, 50, 100):
        hi = roll_max(h, n); lo = roll_min(l, n); hi2 = roll_max(h, n // 2); lo2 = roll_min(l, n // 2)
        hp = np.roll(hi, 1); lp = np.roll(lo, 1); h2p = np.roll(hi2, 1); l2p = np.roll(lo2, 1)
        R[f"rompimento {n} (L/S)"] = estado(c > hp, c < lp, c < l2p, c > h2p)
        va = sma(v, n); vol = v > 1.5 * np.roll(va, 1)
        R[f"rompimento {n} + volume"] = estado((c > hp) & vol, (c < lp) & vol, c < l2p, c > h2p)
    for n in (20, 50):
        m = sma(c, n); z = (c - m) / np.maximum(sd(c, n), 1e-9)
        for k in (2.0, 2.5, 3.0):
            R[f"reversão z{n} k{k}"] = estado(z < -k, z > k, z >= 0, z <= 0)
            R[f"reversão z{n} k{k} a favor do 1h"] = estado((z < -k) & (f1 > 0), (z > k) & (f1 < 0), z >= 0, z <= 0)
    r2 = rsi(c, 2); m200 = sma(c, 200); m5 = sma(c, 5)
    for lim in (5, 10):
        R[f"IFR2<{lim} com tendência (Connors)"] = estado((r2 < lim) & (c > m200), (r2 > 100 - lim) & (c < m200), c > m5, c < m5)
    for L in (12, 24, 48):  # momentum intradiário: sinal do retorno das últimas L velas, mantido L velas
        rl = c / np.roll(c, L) - 1; s = np.zeros(len(c)); s[L::L] = np.sign(rl[L::L])
        p = np.zeros(len(c)); cur = 0
        for i in range(len(c)):
            if i % L == 0 and i >= L: cur = s[i]
            p[i] = cur
        R[f"momentum {L} velas"] = p
    # VWAP da sessão (dia UTC)
    tp = (h + l + c) / 3; pv = tp * v; vw = np.zeros(len(c)); a = b = 0; d0 = None
    for i in range(len(c)):
        if dia[i] != d0: a = b = 0; d0 = dia[i]
        a += pv[i]; b += v[i]; vw[i] = a / b if b else c[i]
    R["VWAP do dia (L/S)"] = np.sign(c - vw)
    return R, hora

def resultado(p, c, taxa, ini, fim):
    r = np.zeros(len(c)); r[1:] = c[1:] / c[:-1] - 1
    pr = np.roll(p, 1); pr[0] = 0           # posição que vale durante a vela i (decidida no fechamento i-1)
    tr = np.abs(np.diff(p, prepend=0))      # troca de posição no fechamento i
    g = pr * r - taxa * tr
    g = g[ini:fim]; nt = int((tr[ini:fim] > 0).sum())
    eq = np.cumprod(1 + g); dd = (1 - eq / np.maximum.accumulate(eq)).max()
    bruto = pr[ini:fim] * r[ini:fim]
    return eq[-1] - 1, nt, dd, bruto.sum() / max(nt / 2, 1)

TAXAS = (0.001, 0.0005, 0.0002, 0.0)
for tf in (5, 15):
    K = K5 if tf == 5 else agrega(K5, 3)
    R, hora = regras(K, tf); c = K[:, 4]; n = len(c); cut = int(n * .7)
    print(f"\n===== {tf} minutos: {n} velas, escolha até {np.datetime64(int(K[cut,0]),'s')} =====")
    bh_e = c[cut] / c[250] - 1; bh_v = c[-1] / c[cut] - 1
    print(f"comprar e segurar: escolha {bh_e:+.1%} · validação {bh_v:+.1%}")
    print("regra | trocas/dia (val) | ganho bruto médio por operação | escolha a 0,1% / 0,05% / 0,02% / 0 | validação a 0,1% / 0,05% / 0,02% / 0 | queda máx. val 0,02%")
    linhas = []
    for nome, p in R.items():
        e = [resultado(p, c, tx, 250, cut) for tx in TAXAS]; va = [resultado(p, c, tx, cut, n) for tx in TAXAS]
        dias = (K[-1, 0] - K[cut, 0]) / 86400
        linhas.append((nome, va[0][1] / dias, va[3][3], [x[0] for x in e], [x[0] for x in va], va[2][2], e[3][3]))
    for L in sorted(linhas, key=lambda x: -x[3][2]):
        print(f"{L[0]:38s} | {L[1]:6.1f} | {L[6]*1e4:+6.1f} / {L[2]*1e4:+6.1f} pb | " + " ".join(f"{x:+8.0%}" for x in L[3]) + " | " + " ".join(f"{x:+8.0%}" for x in L[4]) + f" | {L[5]:.0%}")
