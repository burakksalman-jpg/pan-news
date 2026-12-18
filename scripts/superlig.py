"""PAN news: Süper Lig fikstürü, skorlar ve puan durumu. Gemini/Claude kullanmaz.
Veri: TheSportsDB ücretsiz servisi (hafta hafta maçlar ve skorlar).
Puan durumu oynanmış maçların sonuçlarından hesaplanır (puan, averaj, atılan gol sırasıyla).
Saat başı çalışır; bitmiş haftaları tekrar indirmez."""
import json, time, urllib.request, datetime as dt
from common import DATA, TZ, load, save

LEAGUE, KEY = "4339", "123"
API = f"https://www.thesportsdb.com/api/v1/json/{KEY}"
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
ROUNDS = 34
NOW = dt.datetime.now(TZ)

def get(path):
    with urllib.request.urlopen(urllib.request.Request(f"{API}/{path}", headers={"User-Agent": UA}), timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def season_now():
    y = NOW.year if NOW.month >= 7 else NOW.year - 1
    return f"{y}-{y + 1}"

def num(x):
    try:
        return int(x)
    except Exception:
        return None

def match(e):
    ts = e.get("strTimestamp") or ""
    try:
        t = dt.datetime.fromisoformat(ts.replace("Z", "")).replace(tzinfo=dt.timezone.utc).astimezone(TZ)
    except Exception:
        t = None
    hs, as_ = num(e.get("intHomeScore")), num(e.get("intAwayScore"))
    st = (e.get("strStatus") or "").lower()
    done = hs is not None and as_ is not None and st not in ("ns", "not started", "postponed", "tbd")
    live = done and st not in ("ft", "match finished", "aet", "pen", "")
    return {"home": e.get("strHomeTeam", ""), "away": e.get("strAwayTeam", ""),
            "hs": hs if done else None, "as": as_ if done else None,
            "ts": int(t.timestamp()) if t else 0, "day": t.strftime("%Y-%m-%d") if t else "", "time": t.strftime("%H:%M") if t else "",
            "done": done and not live, "live": live, "postponed": "postpon" in st or e.get("strPostponed") == "yes"}

def table(rounds):
    T = {}
    for ms in rounds.values():
        for m in ms:
            for side in ("home", "away"):
                T.setdefault(m[side], {"team": m[side], "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0})
            if not m["done"]:
                continue
            h, a = T[m["home"]], T[m["away"]]
            for x, gf, ga in ((h, m["hs"], m["as"]), (a, m["as"], m["hs"])):
                x["p"] += 1; x["gf"] += gf; x["ga"] += ga
                if gf > ga: x["w"] += 1
                elif gf == ga: x["d"] += 1
                else: x["l"] += 1
    rows = []
    for x in T.values():
        x["gd"] = x["gf"] - x["ga"]; x["pts"] = 3 * x["w"] + x["d"]
        rows.append(x)
    rows.sort(key=lambda x: (-x["pts"], -x["gd"], -x["gf"], x["team"]))
    for i, x in enumerate(rows, 1):
        x["rank"] = i
    return rows

def main():
    season = season_now()
    old = load(DATA / "superlig.json", {})
    rounds = old.get("rounds", {}) if old.get("season") == season else {}
    nowts = NOW.timestamp()
    # Yeniden indirilecek haftalar: hiç indirilmemiş, ya da bitmemiş maçı olan ve tarihi geçmiş/yaklaşmış haftalar
    todo = []
    for r in range(1, ROUNDS + 1):
        ms = rounds.get(str(r))
        if not ms:
            todo.append(r)
        elif any(not m["done"] and not m["postponed"] and m["ts"] < nowts + 3 * 86400 for m in ms):
            todo.append(r)
    got = 0
    for r in todo[:10]:  # ücretsiz servis hızlı isteğe izin vermiyor; eksik haftalar sonraki saatlerde tamamlanır
        try:
            ev = get(f"eventsround.php?id={LEAGUE}&r={r}&s={season}").get("events") or []
        except Exception as e:
            print("Süper Lig hafta", r, "alınamadı:", str(e)[:60]); break
        if ev:
            rounds[str(r)] = sorted((match(e) for e in ev), key=lambda m: (m["ts"], m["home"]))
            got += 1
        time.sleep(5)  # ücretsiz servisin dakikalık sınırı
    if not rounds:
        print("Süper Lig verisi yok."); return
    # Güncel hafta: bitmemiş maçı olan ilk hafta (yoksa son hafta)
    cur = next((int(r) for r in sorted(rounds, key=int) if any(not m["done"] and not m["postponed"] for m in rounds[r])), max(map(int, rounds)))
    # Haftanın bütün maçları oynanmadan önce yeni haftaya geçme: önceki hafta henüz 2 günden yeniyse onu göster
    prev = rounds.get(str(cur - 1))
    if prev and any(m["done"] for m in rounds[str(cur)]) is False and max(m["ts"] for m in prev) > nowts - 2 * 86400:
        cur -= 1
    tbl = table(rounds)
    check = []
    try:  # servisin resmi sıralamasının ilk 5'iyle karşılaştır
        off = [x.get("strTeam") for x in (get(f"lookuptable.php?l={LEAGUE}&s={season}").get("table") or [])]
        check = off
        if off and off != [x["team"] for x in tbl[:len(off)]]:
            print("Not: hesaplanan ilk sıralar resmi tablodan farklı:", off, [x["team"] for x in tbl[:5]])
    except Exception:
        pass
    # Programı açıklanmamış hafta: kaynak bütün maçlara aynı geçici saati (pazar 15:00) yazıyor
    for ms in rounds.values():
        tbd = len(ms) > 3 and not any(m["done"] or m["live"] for m in ms) and len({m["ts"] for m in ms}) == 1
        for m in ms:
            m["tbd"] = tbd
    save(DATA / "superlig.json", {"season": season, "current": cur, "updated": NOW.strftime("%d.%m %H:%M"),
                                  "table": tbl, "rounds": rounds, "official_top": check})
    print(f"Süper Lig: {got} hafta güncellendi, güncel hafta {cur}, {len(tbl)} takım")

if __name__ == "__main__":
    main()
