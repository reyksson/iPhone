import json, math, itertools, time
j = json.load(open("/home/user/iPhone/painel-bitcoin/data-btc-diario.json"))
O, H, L, C = j["o"], j["h"], j["l"], j["c"]; N = len(C); t0 = j["t0"]
cache = {}
def ser(ind, n):
    k = (ind, n)
    if k in cache: return cache[k]
    a = [math.nan] * N
    if ind == "preco": a = list(C)
    elif ind == "sma":
        s = 0
        for i in range(N):
            s += C[i]
            if i >= n: s -= C[i - n]
            if i >= n - 1: a[i] = s / n
    elif ind == "ema":
        k2 = 2 / (n + 1); e = C[0]
        for i in range(N):
            e = C[i] * k2 + e * (1 - k2) if i else C[0]
            if i >= n - 1: a[i] = e
    elif ind in ("max_n", "min_n"):
        src = H if ind == "max_n" else L
        for i in range(n, N): a[i] = (max if ind == "max_n" else min)(src[i - n:i])
    elif ind == "rsi":
        g = l = 0
        for i in range(1, N):
            d = C[i] - C[i - 1]; up, dn = max(d, 0), max(-d, 0)
            if i <= n: g += up / n; l += dn / n
            else: g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n
            if i >= n: a[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    cache[k] = a; return a
def test(cd, i):
    A = ser(cd[0], cd[1]); B = ser(*cd[3]) if isinstance(cd[3], tuple) else None
    b = (lambda j: B[j]) if B else (lambda j: cd[3]); a, bv = A[i], b(i)
    if math.isnan(a) or math.isnan(bv): return False
    if cd[2] == "<": return a < bv
    if cd[2] == ">": return a > bv
    a0, b0 = A[i - 1], b(i - 1)
    if math.isnan(a0) or math.isnan(b0): return False
    return (a > bv and a0 <= b0) if cd[2] == "ca" else (a < bv and a0 >= b0)
def bt(ent, sai, stop, alvo, anos=3, s=None, e=None):
    need = max([c[1] for c in ent + sai] + [c[3][1] for c in ent + sai if isinstance(c[3], tuple)]) + 2
    s = s if s is not None else max(need, N - 1 - round(365.25 * anos)); e = e if e is not None else N - 1; T = []; p = None
    for i in range(s, e + 1):
        if p:
            x = None
            if stop:
                sp = p[1] * (1 - stop / 100)
                if L[i] <= sp: x = min(O[i], sp)
            if x is None and alvo:
                ap = p[1] * (1 + alvo / 100)
                if H[i] >= ap: x = max(O[i], ap)
            if x is None and any(test(c, i) for c in sai): x = C[i]
            if x is not None: T.append((p[0], i, x / p[1] - 1 - .002)); p = None; continue
        elif all(test(c, i) for c in ent): p = (i, C[i])
    return T
if __name__ == "__main__":
    MA = [(m, n) for m in ("sma", "ema") for n in (5, 8, 9, 10, 12, 13, 20, 21, 26, 30, 34, 50, 55, 89, 100, 200)]
    ents = [[("preco", 1, op, ma)] for ma in MA for op in ("ca", ">")] + [[("preco", 1, ">", ("max_n", n))] for n in (5, 10, 20, 30, 55)]
    sais = [[]] + [[("preco", 1, op, ma)] for ma in MA for op in ("cb", "<")] + [[("preco", 1, "<", ("min_n", n))] for n in (5, 10, 20)]
    stops = [None, 1, 1.5, 2, 2.5, 3, 4, 5]
    for en, sa, st in itertools.product(ents, sais, stops):
        T = bt(en, sa, st, None)
        W = [t for t in T if t[2] > 0]
        if len(T) in (34, 35) and len(W) == 8:
            gm = sum(t[2] for t in W) / 8 * 100; lm = sum(t[2] for t in T if t[2] <= 0) / (len(T) - 8) * 100
            print(en, sa, st, len(T), round(gm, 2), round(lm, 2), round(max(t[2] for t in T) * 100, 2), time.strftime("%d/%m/%Y", time.gmtime(t0 + max(T, key=lambda t: t[2])[0] * 86400)))
