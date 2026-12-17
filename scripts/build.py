"""PAN news: haber akışlarını toplar, konulara ayırır, son 3 günü data/ klasörüne yazar.
GitHub Actions saat başı çalıştırır. Claude kullanmaz."""
import json, re, html, hashlib, datetime as dt, pathlib, urllib.request
import feedparser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
TZ = dt.timezone(dt.timedelta(hours=3))  # Türkiye, yaz saati yok
NOW = dt.datetime.now(TZ)
KEEP_DAYS = 3
CAP = 30  # bir bölümde bir günde en fazla haber
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"

# kaynak adı, adres, tür. tür: tr (Türkiye gündemi), world (Türkçe dünya), eco, tech, sport, en:<bölge> (çeviri bekler)
FEEDS = [
    ("Medyascope", "https://medyascope.tv/feed/", "tr"),
        ("Sözcü", "https://www.sozcu.com.tr/feeds-rss-category-sozcu", "tr"),
    ("Cumhuriyet", "https://www.cumhuriyet.com.tr/rss/son_dakika.xml", "tr"),
    ("BirGün", "https://www.birgun.net/rss/home", "tr"),
    ("bianet", "https://bianet.org/rss/bianet", "tr"),
    ("BBC Türkçe", "https://feeds.bbci.co.uk/turkce/rss.xml", "world"),
    ("DW Türkçe", "https://rss.dw.com/rdf/rss-tur-all", "world"),
    ("Euronews Türkçe", "https://tr.euronews.com/rss", "world"),
    ("Bloomberg HT", "https://www.bloomberght.com/rss", "eco"),
    ("Webtekno", "https://www.webtekno.com/rss.xml", "tech"),
    ("ShiftDelete", "https://shiftdelete.net/feed", "tech"),
    ("Sözcü Spor", "https://www.sozcu.com.tr/feeds-rss-category-spor", "sport"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml", "en:kuzey-amerika"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/latin_america/rss.xml", "en:guney-amerika"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/europe/rss.xml", "en:avrupa"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml", "en:ortadogu"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/asia/rss.xml", "en:asya"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/africa/rss.xml", "en:afrika"),
]

EXACT = {"bali", "rio", "fas", "mali", "çad", "gana", "peru", "papa", "fed", "ons", "kongo", "nijer", "irak", "iran", "umman", "kore", "çin", "abd", "ab", "nato", "gpt", "btc", "coin", "film", "caz", "sahne", "zam", "kira", "altın", "euro", "dolar", "türk", "akp", "chp", "mhp", "bist"}

def kw(words):
    parts = []
    for w in words:
        w = w.strip().lower()
        parts.append(re.escape(w) + (r"(?![0-9a-zçğıöşüâî])" if w in EXACT else ""))
    return re.compile(r"(?<![0-9a-zçğıöşüâî])(?:" + "|".join(parts) + ")", re.I)

REGIONS = [  # sıra önemli: eşitlikte önce gelen kazanır
    ("endonezya", kw(["endonezya", "bali", "cakarta", "jakarta", "prabowo", "indonesia"])),
    ("ortadogu", kw(["israil", "israil", "gazze", "filistin", "hamas", "iran", "irak", "suriye", "lübnan", "hizbullah", "suudi", "yemen", "husi", "ürdün", "mısır", "katar", "körfez", "emirlik", "kuveyt", "umman", "bahreyn", "tahran", "netanyahu", "şam", "batı şeria", "kudüs"])),
    ("kuzey-amerika", kw(["abd", "amerika birleşik", "washington", "beyaz saray", "trump", "kanada", "meksika", "küba", "panama", "guatemala", "honduras", "nikaragua", "kosta rika", "haiti", "dominik", "jamaika", "porto riko", "el salvador", "new york", "kongre", "pentagon"])),
    ("guney-amerika", kw(["brezilya", "arjantin", "venezuela", "kolombiya", "şili", "peru", "ekvador", "bolivya", "uruguay", "paraguay", "guyana", "surinam", "latin amerika", "güney amerika", "maduro", "lula", "milei", "rio"])),
    ("avrupa", kw(["avrupa", "ab", "almanya", "fransa", "ingiltere", "birleşik krallık", "italya", "ispanya", "portekiz", "hollanda", "belçika", "yunanistan", "polonya", "ukrayna", "rusya", "kremlin", "putin", "zelenski", "macaristan", "avusturya", "isviçre", "isveç", "norveç", "danimarka", "finlandiya", "romanya", "bulgaristan", "sırbistan", "kosova", "bosna", "hırvatistan", "çekya", "slovakya", "moldova", "belarus", "nato", "brüksel", "paris", "berlin", "londra", "macron", "merz", "starmer", "vatikan", "papa"])),
    ("asya", kw(["çin", "japonya", "kore", "hindistan", "pakistan", "afganistan", "taliban", "bangladeş", "tayvan", "vietnam", "tayland", "filipinler", "malezya", "singapur", "myanmar", "kamboçya", "kazakistan", "özbekistan", "kırgızistan", "türkmenistan", "tacikistan", "azerbaycan", "moğolistan", "sri lanka", "nepal", "avustralya", "yeni zelanda", "pekin", "tokyo", "şi cinping", "modi"])),
    ("afrika", kw(["afrika", "nijerya", "kenya", "etiyopya", "somali", "sudan", "libya", "tunus", "cezayir", "fas", "senegal", "mali", "nijer", "çad", "kongo", "ruanda", "uganda", "tanzanya", "gana", "kamerun", "zimbabve", "mozambik", "angola", "burkina"])),
]
TURKEY = kw(["türkiye", "ankara", "istanbul", "izmir", "tbmm", "erdoğan", "chp", "akp", "ak parti", "mhp", "türk"])
TR_POL = kw(["chp", "akp", "ak parti", "mhp", "dem parti", "iyi parti", "yeniden refah", "zafer partisi", "tbmm", "meclis", "milletvekili", "seçim", "erdoğan", "bahçeli", "özgür özel", "imamoğlu", "mansur yavaş", "bakan", "kabine", "belediye başkan", "gözaltı", "tutuklan", "iddianame", "anayasa", "kayyum", "muhalefet", "iktidar", "cumhurbaşkan"])
TR_ECO = kw(["enflasyon", "faiz", "merkez bankası", "tcmb", "tüik", "asgari ücret", "emekli", "maaş", "zam", "dolar", "euro", "borsa", "bist", "vergi", "bütçe", "ihracat", "işsizlik", "kira", "akaryakıt", "benzin", "motorin", "altın", "ekonomi"])
TR_CUL = kw(["konser", "sergi", "festival", "tiyatro", "sinema", "film", "müze", "kitap", "opera", "bale", "etkinlik", "sahne", "albüm", "galeri", "bienal", "caz", "sanat", "oyuncu", "yönetmen", "ödül"])
WORLD_ECO = kw(["fed", "wall street", "nasdaq", "dow jones", "s&p", "avrupa merkez", "ecb", "petrol", "brent", "çin ekonomi", "abd ekonomi", "küresel", "ons"])
CRYPTO = kw(["bitcoin", "kripto", "ethereum", "btc", "blockchain", "binance", "coin"])
AI = kw(["yapay zeka", "yapay zekâ", "openai", "chatgpt", "gpt", "claude", "anthropic", "gemini", "deepmind", "büyük dil modeli", "copilot", "nvidia", "grok", "mistral", "deepseek"])
BJK = kw(["beşiktaş", "bjk", "kara kartal", "siyah-beyaz", "dolmabahçe"])
DROP = kw(["magazin", "ünlü çift", "aşk yaşıyor", "boşan", "burç", "astroloji", "dizi oyuncusu", "sevgili", "estetik"])
DROP_URL = re.compile(r"/(magazin|yasam/unlu|astroloji|burc|galeri/magazin)", re.I)

def clean(text, limit=260):
    t = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: end + 1] if end > 80 else cut.rsplit(" ", 1)[0] + "…").strip()

def when(e):
    for k in ("published_parsed", "updated_parsed"):
        v = e.get(k)
        if v:
            return dt.datetime(*v[:6], tzinfo=dt.timezone.utc).astimezone(TZ)
    return NOW

def region_of(text):
    best, score = None, 0
    for rid, rx in REGIONS:
        n = len(rx.findall(text))
        if n > score:
            best, score = rid, n
    return best

def low(s):
    return s.replace("İ", "i").replace("I", "ı").lower()

def classify(kind, title, summary, link):
    text = " " + low(title + " " + summary) + " "
    if DROP.search(text) or DROP_URL.search(link):
        return None
    if kind == "sport" or "/spor/" in link:
        return "besiktas" if BJK.search(text) else "spor"
    if kind == "tech":
        return "yz" if AI.search(text) else "teknoloji"
    if kind == "eco":
        if CRYPTO.search(text):
            return "kripto"
        return "ekonomi" if WORLD_ECO.search(text) and not TURKEY.search(text) else "tr-ekonomi"
    if kind == "world":
        r = region_of(text)
        if r:
            return r
        return "tr-gundem" if TURKEY.search(text) else None
    if kind == "tr":
        if AI.search(text):
            return "yz"
        if not TURKEY.search(text):
            r = region_of(text)
            if r:
                return r
        if TR_POL.search(text):
            return "tr-siyaset"
        if TR_ECO.search(text):
            return "tr-ekonomi"
        if TR_CUL.search(text):
            return "tr-kultur"
        if AI.search(text):
            return "yz"
        return "tr-gundem"
    return None

def norm(t):
    return re.sub(r"[^0-9a-zçğıöşü]+", " ", t.lower()).strip()[:70]

def load(path, default):
    try:
        return json.loads(path.read_text("utf-8"))
    except Exception:
        return default

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), "utf-8")

def weather():
    url = ("https://api.open-meteo.com/v1/forecast?latitude=41.01&longitude=28.98"
           "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=Europe%2FIstanbul&forecast_days=1")
    names = {0: "Açık", 1: "Az bulutlu", 2: "Parçalı bulutlu", 3: "Kapalı", 45: "Sisli", 48: "Sisli", 51: "Çisenti", 53: "Çisenti", 55: "Çisenti",
             61: "Hafif yağmur", 63: "Yağmurlu", 65: "Kuvvetli yağmur", 66: "Donan yağmur", 67: "Donan yağmur", 71: "Hafif kar", 73: "Karlı", 75: "Yoğun kar",
             77: "Kar taneleri", 80: "Sağanak", 81: "Sağanak", 82: "Kuvvetli sağanak", 85: "Kar sağanağı", 86: "Kar sağanağı", 95: "Gök gürültülü", 96: "Dolu", 99: "Dolu"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            d = json.load(r)
        c = d["current"]
        return {"city": "İstanbul", "temp": f"{round(c['temperature_2m'])}°", "desc": names.get(c["weather_code"], ""),
                "range": f"En düşük {round(d['daily']['temperature_2m_min'][0])}° · En yüksek {round(d['daily']['temperature_2m_max'][0])}°"}
    except Exception:
        return None

def main():
    days = {}
    for f in DATA.glob("20??-??-??.json"):
        days[f.stem] = load(f, {})
    keep = {(NOW.date() - dt.timedelta(days=i)).isoformat() for i in range(KEEP_DAYS)}
    tr_cache = load(DATA / "tr-cache.json", {})
    details = load(DATA / "detail-cache.json", {})
    queue = {q["link"]: q for q in load(DATA / "en-queue.json", [])}
    status = {}

    for name, url, kind in FEEDS:
        try:
            feed = feedparser.parse(url, agent=UA, request_headers={"Accept-Language": "tr,en"})
            entries = feed.entries[:60]
            status[url] = {"name": name, "ok": bool(entries), "items": len(entries), "error": str(feed.get("bozo_exception", ""))[:120] if not entries else ""}
        except Exception as ex:
            status[url] = {"name": name, "ok": False, "items": 0, "error": str(ex)[:120]}
            continue
        for e in entries:
            link = e.get("link", "")
            if not link.startswith("http"):
                continue
            link = link.replace("http://", "https://", 1)
            t = when(e)
            day = t.date().isoformat()
            if day not in keep:
                continue
            title, summary = clean(e.get("title", ""), 200), clean(e.get("summary", "") or e.get("description", ""), 1200)
            if summary.lower().startswith(title.lower()[:40]):
                summary = summary[len(title):].strip(" .-–:") if len(summary) > len(title) + 20 else ""
            if kind.startswith("en:"):
                region = kind[3:]
                tr = tr_cache.get(link)
                if not tr:
                    if link not in queue:
                        queue[link] = {"link": link, "title": title, "summary": summary, "region": region, "day": day}
                    continue
                sec, title, summary, src = region, tr["title"], tr.get("summary", ""), "BBC News (çeviri)"
            else:
                sec, src = classify(kind, title, summary, link), name
            if not sec:
                continue
            d = days.setdefault(day, {"date": day, "sections": {}})
            items = d["sections"].setdefault(sec, [])
            key = norm(title)
            if any(i["url"] == link or norm(i["title"]) == key for i in items):
                continue
            items.append({"id": hashlib.md5(link.encode()).hexdigest()[:10], "title": title, "summary": summary,
                          "source": src, "url": link, "time": t.strftime("%H:%M"), "ts": int(t.timestamp())})

    w = weather()
    for day in list(days):
        if day not in keep:
            (DATA / f"{day}.json").unlink(missing_ok=True)
            del days[day]
            continue
        d = days[day]
        for sec, items in d["sections"].items():
            items.sort(key=lambda i: i["ts"], reverse=True)
            d["sections"][sec] = items[:CAP]
        for items in d["sections"].values():
            for i in items:
                if i["url"] in details:
                    i["detail"] = details[i["url"]]
        d["updated"] = NOW.strftime("%H:%M")
        if day == NOW.date().isoformat() and w:
            d["weather"] = w
        dg = load(DATA / f"digest-{day}.json", None)
        if dg:
            d["digest"] = dg
        hl = load(DATA / f"highlights-{day}.json", None)
        if hl:
            d["highlights"] = hl.get("items", [])
            if hl.get("markets"):
                d["markets"] = hl["markets"]
        save(DATA / f"{day}.json", d)
    for pre in ("highlights-", "digest-"):
        for f in DATA.glob(pre + "*.json"):
            if f.stem.replace(pre, "") not in keep:
                f.unlink()

    save(DATA / "en-queue.json", [q for q in queue.values() if q["link"] not in tr_cache and q.get("day") in keep])
    save(DATA / "tr-cache.json", {k: v for k, v in tr_cache.items() if any(k == i["url"] for d in days.values() for s in d["sections"].values() for i in s) or k in queue})
    live = {i["url"] for d in days.values() for sec in d["sections"].values() for i in sec}
    save(DATA / "detail-cache.json", {k: v for k, v in details.items() if k in live})
    save(ROOT / "days.json", {"days": sorted(days), "updated": NOW.isoformat(timespec="minutes")})
    save(DATA / "status.json", {"at": NOW.isoformat(timespec="minutes"), "feeds": status})

if __name__ == "__main__":
    main()
