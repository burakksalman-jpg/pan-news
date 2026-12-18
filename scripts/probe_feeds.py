import urllib.request, json
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept":"application/json,text/html"}), timeout=25) as r: return r.status, r.read()
for n,u in [("truncgil","https://finans.truncgil.com/today.json"),("truncgil v4","https://finans.truncgil.com/v4/today.json"),
            ("coingecko","https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd,try&include_24hr_change=true"),
            ("frankfurter","https://api.frankfurter.app/latest?from=USD&to=TRY,EUR"),("er-api","https://open.er-api.com/v6/latest/USD"),
            ("gold-api","https://api.gold-api.com/price/XAU"),("binance","https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT"),
            ("accuweather ist","https://www.accuweather.com/tr/tr/istanbul/318251/weather-forecast/318251")]:
    try:
        c,raw=get(u); txt=raw.decode("utf-8","replace")
        if n=="truncgil" or n=="truncgil v4":
            d=json.loads(txt); ks=list(d.keys()); print(f"SONUÇ | {n} | {c} | anahtarlar {ks[:12]}"); 
            for k in ("Update_Date","USD","EUR","gram-altin","ceyrek-altin","GRA","CEYREKALTIN"):
                if k in d: print(f"SONUÇ | {n} {k} | {json.dumps(d[k],ensure_ascii=False)[:200]}")
        elif "accuweather" in n:
            import re; t=re.search(r"<title>(.*?)</title>",txt); print(f"SONUÇ | {n} | {c} | {t.group(1)[:90] if t else ''}")
        else: print(f"SONUÇ | {n} | {c} | {txt[:220]}")
    except Exception as e: print(f"SONUÇ | {n} | HATA {str(e)[:70]}")
