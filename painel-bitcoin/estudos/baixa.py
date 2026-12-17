import json, urllib.request, time, sys
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"estudo"}), timeout=30))
        except Exception as e: time.sleep(2*(i+1))
    raise SystemExit("falhou "+u)
pares={"BTC":"btcusd","ETH":"ethusd","NEAR":"nearusd"}
steps={"60":3600,"240":14400,"720":43200,"1440":86400}
alvo={"60":30000,"240":14000,"720":8000,"1440":5000}
for a,p in pares.items():
  for tf,st in steps.items():
    out={}; end=int(time.time())
    while len(out)<alvo[tf]:
        j=get(f"https://www.bitstamp.net/api/v2/ohlc/{p}/?step={st}&limit=1000&end={end}")
        d=j["data"]["ohlc"]
        if not d: break
        n0=len(out)
        for x in d: out[int(x["timestamp"])]=[int(x["timestamp"]),float(x["open"]),float(x["high"]),float(x["low"]),float(x["close"]),float(x["volume"])]
        if len(out)==n0: break
        end=min(out)-1; time.sleep(.3)
    K=[out[k] for k in sorted(out)]
    K=[x for x in K if x[5]>0 or True]
    json.dump(K,open(f"dados/{a}_{tf}.json","w"))
    print(a,tf,len(K),time.strftime("%Y-%m-%d",time.gmtime(K[0][0])),flush=True)
