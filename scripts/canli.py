"""Canlı skor: Süper Lig skorlarını ESPN'in ücretsiz skor tablosundan alır ve superlig.json'u düzeltir.
Asıl kaynağımız (TheSportsDB) maç sırasında saatlerce geride kalabiliyor; canlı ve yeni biten maçlar buradan gelir."""
import json, re, unicodedata, urllib.request, datetime as dt
from common import DATA, TZ, load, save
from superlig import table

URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/tur.1/scoreboard?dates={}"
DROP = {"istanbul", "caykur", "corendon", "tumosan", "rams", "zecorner", "arca", "hesap", "com", "fk", "sk", "as", "bb", "jk"}

def norm(s):
    s = s.replace("ı", "i").replace("İ", "i")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return [w for w in re.findall(r"[a-z]+", s) if w not in DROP]

def same(ours, espn):
    o = norm(ours)
    return bool(o) and any(w.startswith(o[0][:4]) for w in norm(espn))

def main():
    sl = load(DATA / "superlig.json", {})
    if not sl.get("rounds"):
        return
    now = dt.datetime.now(TZ)
    events = []
    for d in {now - dt.timedelta(days=1), now}:
        try:
            req = urllib.request.Request(URL.format(d.strftime("%Y%m%d")), headers={"User-Agent": "Mozilla/5.0"})
            events += json.loads(urllib.request.urlopen(req, timeout=20).read()).get("events", [])
        except Exception as e:
            print("ESPN alınamadı:", e)
    changed = 0
    for e in events:
        c = e["competitions"][0]
        side = {x["homeAway"]: x for x in c["competitors"]}
        if "home" not in side or "away" not in side:
            continue
        day = dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(TZ).strftime("%Y-%m-%d")
        st = e["status"]["type"]
        state = st.get("state")  # pre / in / post
        for ms in sl["rounds"].values():
            for m in ms:
                if m["day"] != day or not same(m["home"], side["home"]["team"]["displayName"]) or not same(m["away"], side["away"]["team"]["displayName"]):
                    continue
                new = dict(m)
                if state in ("in", "post"):
                    new["hs"], new["as"] = int(side["home"]["score"]), int(side["away"]["score"])
                    new["live"] = state == "in"
                    new["done"] = state == "post" and st.get("completed", True)
                    new["min"] = e["status"].get("displayClock", "") if state == "in" else ""
                    if "HALFTIME" in st.get("name", ""):
                        new["min"] = "İY"
                if "POSTPONED" in st.get("name", ""):
                    new["postponed"] = True
                if new != m:
                    m.clear(); m.update(new); changed += 1
    if changed:
        sl["table"] = table(sl["rounds"])
        sl["updated"] = now.strftime("%d.%m %H:%M")
        save(DATA / "superlig.json", sl)
    print(f"Canlı skor: {len(events)} maç bakıldı, {changed} güncellendi")

if __name__ == "__main__":
    main()
