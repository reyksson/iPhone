"""Baixa velas de 5 minutos do BTC/USD na Bitstamp (cerca de 3 anos) para o estudo de 5 e 15 minutos (CURTO.md)."""
import json, urllib.request, time, os
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "estudo"}), timeout=30))
        except Exception: time.sleep(2 * (i + 1))
    raise SystemExit("falhou " + u)
os.makedirs("dados", exist_ok=True)
out = {}; end = int(time.time()); alvo = 3 * 365 * 288
while len(out) < alvo:
    d = get(f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=300&limit=1000&end={end}")["data"]["ohlc"]
    if not d: break
    n0 = len(out)
    for x in d: out[int(x["timestamp"])] = [int(x["timestamp"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x["volume"])]
    if len(out) == n0: break
    end = min(out) - 1; time.sleep(.15)
    if len(out) % 50000 < 1000: print(len(out), flush=True)
K = [out[k] for k in sorted(out)]
json.dump(K, open("dados/BTC_5.json", "w"))
print("BTC 5m", len(K), time.strftime("%Y-%m-%d", time.gmtime(K[0][0])), "a", time.strftime("%Y-%m-%d", time.gmtime(K[-1][0])))
