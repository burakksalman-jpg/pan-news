"""PAN news: piyasa şeridi (dolar, euro, gram altın, çeyrek altın, bitcoin). Gemini/Claude kullanmaz.
Döviz ve altın: Truncgil (Kapalıçarşı satış fiyatları). Bitcoin: CoinGecko. Saat başı güncellenir."""
import json, time, urllib.request, datetime as dt
from common import DATA, TZ, load, save

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

def get(u, tries=3):
    for i in range(tries):  # servis ara sıra bağlantıyı kesiyor: birkaç kez dene
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(4)

def tr(x, dec=2):
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def main():
    old = load(DATA / "markets.json", {})
    items = {i["key"]: i for i in old.get("items", [])}
    try:
        d = get("https://finans.truncgil.com/v4/today.json")
        for key, label, src, dec in (("usd", "Dolar", "USD", 2), ("eur", "Euro", "EUR", 2), ("gram", "Gram altın", "GRA", 0), ("ceyrek", "Çeyrek altın", "CEYREKALTIN", 0)):
            v = d.get(src) or {}
            if v.get("Selling"):
                items[key] = {"key": key, "label": label, "value": tr(float(v["Selling"]), dec) + " ₺", "change": float(v.get("Change") or 0)}
    except Exception as e:
        print("Döviz/altın alınamadı:", str(e)[:80])
    try:
        b = get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd&include_24hr_change=true")["bitcoin"]
        items["btc"] = {"key": "btc", "label": "Bitcoin", "value": "$" + tr(float(b["usd"]), 0), "change": round(float(b.get("usd_24h_change") or 0), 2)}
    except Exception as e:
        print("Bitcoin alınamadı:", str(e)[:80])
    order = ["usd", "eur", "gram", "ceyrek", "btc"]
    out = [items[k] for k in order if k in items]
    if out:
        save(DATA / "markets.json", {"at": dt.datetime.now(TZ).strftime("%H:%M"), "items": out})
        print("Piyasa:", ", ".join(f"{i['label']} {i['value']}" for i in out))

if __name__ == "__main__":
    main()
