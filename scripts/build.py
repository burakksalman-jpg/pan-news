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
# kaynak adı, adres, tür. tür: tr (Türkçe gündem), world (Türkçe dünya), eco, tech, sport, en:<bölüm> (yabancı dil, çevrilir).
# Bölüm burada sadece ilk tahmindir; asıl bölümü Gemini haberin içeriğine bakarak seçer.
# Kural: sayfası açılmayan ve hükümet yanlısı kaynak eklenmez (bkz. KURALLAR.md).
FEEDS = [
    # Türkçe bağımsız ve muhalif
    ("Sözcü", "https://www.sozcu.com.tr/feeds-rss-category-sozcu", "tr"),
    ("Cumhuriyet", "https://www.cumhuriyet.com.tr/rss/son_dakika.xml", "tr"),
    ("BirGün", "https://www.birgun.net/rss/home", "tr"),
    ("bianet", "https://bianet.org/rss/bianet", "tr"),
    ("Evrensel", "https://www.evrensel.net/rss/haber.xml", "tr"),
    ("Diken", "https://www.diken.com.tr/feed/", "tr"),
    ("Karar", "https://www.karar.com/service/rss.php", "tr"),
    ("Serbestiyet", "https://serbestiyet.com/feed/", "tr"),
    ("Kısa Dalga", "https://kisadalga.net/rss", "tr"),
    ("Kronos", "https://kronos34.news/feed/", "tr"),
    ("Independent Türkçe", "https://www.indyturk.com/rss.xml", "tr"),
    ("T24", "https://news.google.com/rss/search?q=site:t24.com.tr+when:1d&hl=tr&gl=TR&ceid=TR:tr", "tr"),
    ("Aposto", "https://news.google.com/rss/search?q=site:aposto.com+when:2d&hl=tr&gl=TR&ceid=TR:tr", "tr"),
    ("Cumhuriyet Kültür", "https://www.cumhuriyet.com.tr/rss/kultur-sanat.xml", "tr"),
    ("Sanatatak", "https://www.sanatatak.com/feed", "tr"),
    ("Arkitera", "https://www.arkitera.com/feed/", "tr"),
    ("Bant Mag", "https://bantmag.com/feed", "tr"),
    ("Google Haberler", "https://news.google.com/rss/search?q=%22Zorlu+PSM%22+OR+%C4%B0KSV+OR+%22Contemporary+Istanbul%22+OR+%22%C4%B0stanbul+Bienali%22+when:3d&hl=tr&gl=TR&ceid=TR:tr", "tr"),
    # dünyadan müzik ve sanat (rock, metal, sanat dünyası)
    ("Loudwire", "https://loudwire.com/feed/", "en:tr-kultur"),
    ("Blabbermouth", "https://blabbermouth.net/feed", "en:tr-kultur"),
    ("Artforum", "https://www.artforum.com/feed/", "en:tr-kultur"),
    # Türkçe yayın yapan uluslararası kurumlar (DW Almanya'dan yayın yapar)
    ("BBC Türkçe", "https://feeds.bbci.co.uk/turkce/rss.xml", "world"),
    ("DW Türkçe", "https://rss.dw.com/rdf/rss-tur-all", "world"),
    ("Euronews Türkçe", "https://tr.euronews.com/rss", "world"),
    # ekonomi
    ("Bloomberg HT", "https://www.bloomberght.com/rss", "eco"),
    # CNBC-e: sayfaları robota kapalı; haber, kaynağın listede verdiği kısa açıklamayla gösterilir
    ("CNBC-e", "https://www.cnbce.com/rss", "eco"),
    ("BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml", "en:ekonomi"),
    ("CNBC", "https://www.cnbc.com/id/100727362/device/rss/rss.html", "en:ekonomi"),
    ("The Guardian", "https://www.theguardian.com/business/rss", "en:ekonomi"),
    # spor
    ("Sözcü Spor", "https://www.sozcu.com.tr/feeds-rss-category-spor", "sport"),
    ("Cumhuriyet Spor", "https://www.cumhuriyet.com.tr/rss/spor.xml", "sport"),
    ("Ajansspor", "https://ajansspor.com/rss", "sport"),
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml", "en:spor"),
    # teknoloji
    ("Webtekno", "https://www.webtekno.com/rss.xml", "tech"),
    ("Teknoblog", "https://www.teknoblog.com/feed/", "tech"),
    ("LOG", "https://www.log.com.tr/feed/", "tech"),
    ("The Verge", "https://www.theverge.com/rss/index.xml", "en:teknoloji"),
    ("TechCrunch", "https://techcrunch.com/feed/", "en:teknoloji"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "en:teknoloji"),
    # yapay zekâ: şirketlerin kendi duyuruları ve uzman yayınlar
    ("OpenAI", "https://openai.com/news/rss.xml", "en:yz"),
    ("Anthropic", "https://news.google.com/rss/search?q=site:anthropic.com/news&hl=en-US&gl=US&ceid=US:en", "en:yz"),
    ("Google", "https://blog.google/technology/ai/rss/", "en:yz"),
    ("Google DeepMind", "https://news.google.com/rss/search?q=site:deepmind.google&hl=en-US&gl=US&ceid=US:en", "en:yz"),
    ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed", "en:yz"),
    ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "en:yz"),
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/", "en:yz"),
    ("Ars Technica", "https://arstechnica.com/ai/feed/", "en:yz"),
    ("The Decoder", "https://the-decoder.com/feed/", "en:yz"),
    ("Simon Willison", "https://simonwillison.net/atom/everything/", "en:yz"),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml", "en:yz"),
    ("Google Gemini", "https://blog.google/products/gemini/rss/", "en:yz"),
    ("Wired", "https://www.wired.com/feed/tag/ai/latest/rss", "en:yz"),
    ("Latent Space", "https://www.latent.space/feed", "en:yz"),
    ("Webrazzi", "https://webrazzi.com/kategori/yapay-zeka/feed/", "tech"),
    # dünya
    ("BBC News", "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml", "en:kuzey-amerika"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/latin_america/rss.xml", "en:guney-amerika"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/europe/rss.xml", "en:avrupa"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml", "en:ortadogu"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/asia/rss.xml", "en:asya"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/africa/rss.xml", "en:afrika"),
    ("The Guardian", "https://www.theguardian.com/world/americas/rss", "en:kuzey-amerika"),
    ("The Guardian", "https://www.theguardian.com/world/europe-news/rss", "en:avrupa"),
    ("The Guardian", "https://www.theguardian.com/world/middleeast/rss", "en:ortadogu"),
    ("The Guardian", "https://www.theguardian.com/world/asia/rss", "en:asya"),
    ("The Guardian", "https://www.theguardian.com/world/africa/rss", "en:afrika"),
    ("Africanews", "https://www.africanews.com/feed/rss", "en:afrika"),
    ("AllAfrica", "https://allafrica.com/tools/headlines/rdf/latest/headlines.rdf", "en:afrika"),
    ("NPR", "https://feeds.npr.org/1126/rss.xml", "en:afrika"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "en:ortadogu"),
    ("NPR", "https://feeds.npr.org/1004/rss.xml", "en:kuzey-amerika"),
    ("Politico Europe", "https://www.politico.eu/feed/", "en:avrupa"),
    ("CNA", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511", "en:asya"),
    ("Buenos Aires Times", "https://www.batimes.com.ar/feed", "en:guney-amerika"),
    ("MercoPress", "https://en.mercopress.com/rss", "en:guney-amerika"),
    # Endonezya ve Bali
    ("The Jakarta Post", "https://news.google.com/rss/search?q=site:thejakartapost.com+when:2d&hl=en-ID&gl=ID&ceid=ID:en", "en:endonezya"),
    ("CNN Indonesia", "https://www.cnnindonesia.com/nasional/rss", "en:endonezya"),
    ("BBC Indonesia", "https://feeds.bbci.co.uk/indonesia/rss.xml", "en:endonezya"),
    ("The Guardian", "https://www.theguardian.com/world/indonesia/rss", "en:endonezya"),
    ("The Bali Times", "https://www.thebalitimes.com/feed/", "en:endonezya"),
    # kripto (az)
    ("Cointelegraph", "https://cointelegraph.com/rss", "en:kripto"),
    ("Decrypt", "https://decrypt.co/feed", "en:kripto"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/.rss/full/", "en:kripto"),
]

from common import BLOCKED  # hükümet yanlısı kaynak engeli
# Google Haberler aramasından sadece bu güvenilir kaynakların haberleri alınır
GN_OK = {"Cumhuriyet", "BirGün", "Evrensel", "Diken", "Karar", "Serbestiyet", "Kısa Dalga", "Kronos", "bianet", "Bianet", "Sözcü", "T24",
         "Gazete Oksijen", "Oksijen", "Medyascope", "Bant Mag", "Sanatatak", "Arkitera", "Kültür Servisi", "Independent Türkçe", "Euronews Türkçe",
         "Euronews", "DW Türkçe", "DW", "BBC News Türkçe", "BBC Türkçe", "Bloomberg HT", "Halk TV", "Sözcü Gazetesi", "Cumhuriyet Gazetesi",
         "BirGün Gazetesi", "Evrensel Gazetesi", "Artful Living", "Andy Warhol Sanat", "Sanat Karavanı"}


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
BALI = re.compile(r"(?<![0-9a-zçğıöşüâî])(bali|denpasar|ubud|kuta|canggu|seminyak|sanur|nusa dua|nusa penida|uluwatu|jimbaran|gianyar|tabanan|buleleng|karangasem|klungkung|badung|ngurah rai)(?![0-9a-zçğıöşüâî])")
LIGHT = re.compile(r"(?<![0-9a-zçğıöşüâî])(tarif(?!e)|yemek tarif|pilav|tatlı tarif|mutfağ|sofra|magazin|ünlü çift|aşk yaşı|sevgili|boşan|evlen|nişanlan|düğün|"
                   r"burç|astroloji|horoskop|rüyada|vizyon|sinemalarda|fragman|dizisi|dizinin|yeni bölüm|reyting|konusu ne|oyuncuları kim|nereden izlen|ne zaman yayın|"
                   r"şarkıcı|albüm|kombin|makyaj|diyet|kilo ver|tüyo|püf noktası|hangi kanalda|saat kaçta|şifreli mi|çekiliş|indirim kodu|"
                   r"namaz vakti|en iyi yemeğ)")

def is_light(title, link=""):
    t = " " + low(title) + " " + link.lower()
    return bool(DROP.search(t) or LIGHT.search(t) or DROP_URL.search(link) or "/tv-rehberi/" in link or "/yemek" in link)

DROP_URL = re.compile(r"/(magazin|yasam/unlu|astroloji|burc|galeri/magazin|adv|sponsored|advertorial|partner-content)/", re.I)

def clean(text, limit=260):
    t = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: end + 1] if end > 80 else cut.rsplit(" ", 1)[0] + "…").strip()

def image(e):
    """Kaynağın verdiği haber fotoğrafı; yoksa ya da çok küçükse boş."""
    u = None
    for k in ("media_content", "media_thumbnail"):
        for m in e.get(k, []) or []:
            if m.get("url") and not u:
                u = m["url"]
    if not u:
        for l in e.get("links", []) or []:
            if l.get("rel") == "enclosure" and str(l.get("type", "")).startswith("image"):
                u = l.get("href"); break
    if not u:
        m = re.search(r'<img[^>]+src=["\']([^"\']+)', (e.get("summary", "") or "") + str(e.get("content", "")))
        u = m.group(1) if m else None
    if not u or not u.startswith("http") or "youtube" in u or "/100x80/" in u:
        return ""
    u = u.replace("http://", "https://", 1)
    if "ichef.bbci.co.uk" in u:
        u = re.sub(r"/(standard|ws)/\d+/", r"/\1/800/", u)
    if "img.antaranews.com/cache/" in u:
        u = re.sub(r"/cache/\d+x\d+/", "/cache/800x533/", u)
    return u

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
    if is_light(title + " " + summary, link):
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
        return "tr-gundem" if TURKEY.search(text) else "avrupa"  # asıl bölümü Gemini seçer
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

WX_NAMES = {0: "Açık", 1: "Az bulutlu", 2: "Parçalı bulutlu", 3: "Kapalı", 45: "Sisli", 48: "Sisli", 51: "Çisenti", 53: "Çisenti", 55: "Çisenti",
             61: "Hafif yağmur", 63: "Yağmurlu", 65: "Kuvvetli yağmur", 66: "Donan yağmur", 67: "Donan yağmur", 71: "Hafif kar", 73: "Karlı", 75: "Yoğun kar",
             77: "Kar taneleri", 80: "Sağanak", 81: "Sağanak", 82: "Kuvvetli sağanak", 85: "Kar sağanağı", 86: "Kar sağanağı", 95: "Gök gürültülü", 96: "Dolu", 99: "Dolu"}

def weather_bali():
    url = ("https://api.open-meteo.com/v1/forecast?latitude=-8.65&longitude=115.22"
           "&current=temperature_2m,weather_code&timezone=Asia%2FMakassar&forecast_days=1")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            c = json.load(r)["current"]
        return {"temp": f"{round(c['temperature_2m'])}°", "code": c["weather_code"]}
    except Exception:
        return None

def weather():
    url = ("https://api.open-meteo.com/v1/forecast?latitude=41.01&longitude=28.98"
           "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=Europe%2FIstanbul&forecast_days=1")
    names = WX_NAMES
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            d = json.load(r)
        c = d["current"]
        return {"city": "İstanbul", "temp": f"{round(c['temperature_2m'])}°", "desc": names.get(c["weather_code"], ""),
                "range": f"En düşük {round(d['daily']['temperature_2m_min'][0])}° · En yüksek {round(d['daily']['temperature_2m_max'][0])}°"}
    except Exception:
        return None

def main():
    from common import wanted, detail_of, sec_of, is_bali, interest_only, INTEREST_CAP
    keep = {(NOW.date() - dt.timedelta(days=i)).isoformat() for i in range(KEEP_DAYS)}
    pool = load(DATA / "pool.json", None)
    if pool is None:  # ilk kez: mevcut günlerdeki haberleri havuza al
        pool = {}
        for f in DATA.glob("20??-??-??.json"):
            for sec, its in load(f, {}).get("sections", {}).items():
                for i in its:
                    pool[i["url"]] = {**{k: v for k, v in i.items() if k not in ("detail",)}, "sec": sec, "day": f.stem, "lang": "tr"}
    scores = load(DATA / "score-cache.json", {})
    details = load(DATA / "detail-cache.json", {})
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
            if BLOCKED.search(link):
                continue
            t = when(e)
            day = t.date().isoformat()
            if day not in keep:
                continue
            title, summary = clean(e.get("title", ""), 200), clean(e.get("summary", "") or e.get("description", ""), 1200)
            if re.search(r"(latest news (about|on)|news and updates|^news about |berita terbaru)", title, re.I):
                continue
            gsrc = None
            if "news.google.com" in url:
                m = re.search(r"\s+-\s+([^-]{2,40})$", title)
                gsrc = m.group(1).strip() if m else None
                title = re.sub(r"\s+-\s+[^-]{2,40}$", "", title)
                summary = ""
                if not gsrc or BLOCKED.search(gsrc.replace(" ", "").lower()) or (name == "Google Haberler" and gsrc not in GN_OK):
                    continue
            if summary.lower().startswith(title.lower()[:40]):
                summary = summary[len(title):].strip(" .-–:") if len(summary) > len(title) + 20 else ""
            body = ""
            for c in e.get("content", []) or []:
                body = c.get("value", "") or body
            body = clean(body, 4500)
            if link in pool:
                pic = image(e)
                if pic and not pool[link].get("img"):
                    pool[link]["img"] = pic
                if len(body) > len(summary) + 200 and not pool[link].get("full"):
                    pool[link]["full"] = body
                continue
            if kind.startswith("en:"):
                sec, src, lang = kind[3:], f"{name} (çeviri)", "en"
                if is_light(title, link):
                    continue
            else:
                sec, src, lang = classify(kind, title, summary, link), (gsrc if name == "Google Haberler" and gsrc else name), "tr"
                if name == "Google Haberler":
                    sec = "tr-kultur"
            if not sec:
                continue
            key = norm(title)
            if any(v.get("day") == day and norm(v["title"]) == key for v in pool.values()):
                continue
            it = {"id": hashlib.md5(link.encode()).hexdigest()[:10], "title": title, "summary": summary, "source": src,
                  "url": link, "time": t.strftime("%H:%M"), "ts": int(t.timestamp()), "sec": sec, "day": day, "lang": lang}
            pic = image(e)
            if pic:
                it["img"] = pic
            if len(body) > len(summary) + 200:
                it["full"] = body  # akış haberin tamamını veriyorsa, sayfa açılmazsa özet bundan yazılır
            if sec == "endonezya" and BALI.search(" " + low(title + " " + summary) + " "):
                it["bali"] = True
            pool[link] = it

    names = {n for n, _, _ in FEEDS} | GN_OK
    pool = {k: v for k, v in pool.items() if v.get("day") in keep and not is_light(v["title"], v["url"])
            and v.get("source", "").replace(" (çeviri)", "") in names and not BLOCKED.search(v.get("real") or k)}

    # Gösterilecekler: Gemini'nin önemli bulduğu, tekrar olmayan ve tam özeti yazılmış haberler
    shown = []
    for k, v in pool.items():
        s = scores.get(k)
        dd = detail_of(details.get(k))
        sec = sec_of(v, s)
        bali = sec == "endonezya" and is_bali(v, dd.get("title", ""))
        if not wanted(sec, s, bali) or not dd.get("text"):
            continue
        if v.get("lang") == "en" and (not dd.get("title") or dd["title"].lower()[:25] == v["title"].lower()[:25]):
            continue  # yabancı dildeki haberin Türkçe başlığı yoksa gösterilmez
        it = {x: v[x] for x in ("id", "source", "time", "ts") if x in v}
        it["title"] = dd.get("title") or v["title"]
        it["url"] = v.get("real") or v["url"]
        it["detail"] = dd["text"]
        it["p"] = s.get("p", 0)
        if v.get("img"):
            it["img"] = v["img"]
        if bali:
            it["bali"] = True
        if interest_only(sec, s):
            it["ilginc"] = True
            it["i"] = s.get("i", 0)
        shown.append((v["day"], sec, it))

    def words(t):
        return {w[:5] for w in re.findall(r"[0-9a-zçğıöşüâî]+", low(t)) if len(w) >= 4}

    def same(a, b):
        A, B = words(a["title"]), words(b["title"])
        return bool(A and B) and len(A & B) / min(len(A), len(B)) >= 0.6

    def arrange(sections):
        for sec, items in sections.items():
            kept = []
            for it in sorted(items, key=lambda i: (-i["p"], -i["ts"])):  # aynı gelişme bir kez: önemlisi kalır
                if not any(same(it, k) for k in kept):
                    kept.append(it)
            items[:] = kept
            if sec == "endonezya":
                items.sort(key=lambda i: (bool(i.get("bali")), i["ts"]), reverse=True)  # Bali en üstte
            else:
                items.sort(key=lambda i: i["ts"], reverse=True)
            fun = [i for i in items if i.get("ilginc")]
            if len(fun) > INTEREST_CAP:  # ilginç haberler günde en fazla 5
                keepf = {id(i) for i in sorted(fun, key=lambda i: (-i["i"], -i["ts"]))[:INTEREST_CAP]}
                items[:] = [i for i in items if not i.get("ilginc") or id(i) in keepf]
            cap = {"kripto": 4, "spor": 10, "tr-kultur": 12}.get(sec)  # kripto az; sporda ve kültürde sadece en büyükler
            if cap:
                sections[sec] = sorted(sorted(items, key=lambda i: (-i["p"], -i["ts"]))[:cap], key=lambda i: -i["ts"])
        return sections

    w = weather()
    wb = weather_bali()
    if wb:
        wb["desc"] = WX_NAMES.get(wb.pop("code"), "")
    for f in DATA.glob("20??-??-??.json"):
        if f.stem not in keep:
            f.unlink()
    for pre in ("highlights-", "digest-"):
        for f in DATA.glob(pre + "*.json"):
            if pre == "highlights-" or f.stem.replace(pre, "") not in keep:
                f.unlink()
    digests = {d: load(DATA / f"digest-{d}.json", None) for d in keep}
    latest = max((g for g in digests.values() if g), key=lambda g: g.get("at", ""), default=None)
    stamp = NOW.strftime("%H:%M")

    for day in sorted(keep):
        d = {"date": day, "sections": {}, "updated": stamp}
        for dday, sec, it in shown:
            if dday == day:
                d["sections"].setdefault(sec, []).append(dict(it))
        arrange(d["sections"])
        if day == NOW.date().isoformat() and w:
            d["weather"] = w
            if wb:
                d["bali"] = wb
        if digests.get(day):
            d["digest"] = digests[day]
        save(DATA / f"{day}.json", d)

    # Son 24 saat: site her saatte dolu açılsın
    cut = NOW.timestamp() - 86400
    last = {"date": "son24", "sections": {}, "updated": stamp}
    for dday, sec, it in shown:
        if it["ts"] >= cut:
            last["sections"].setdefault(sec, []).append(dict(it))
    arrange(last["sections"])
    if w:
        last["weather"] = w
    if wb:
        last["bali"] = wb
    if latest:
        last["digest"] = latest
    save(DATA / "son24.json", last)
    save(ROOT / "days.json", {"days": sorted(keep), "updated": NOW.isoformat(timespec="minutes")})

    save(DATA / "pool.json", pool)
    save(DATA / "score-cache.json", {k: v for k, v in scores.items() if k in pool})
    save(DATA / "detail-cache.json", {k: v for k, v in details.items() if k in pool})
    fails = load(DATA / "detail-fail.json", {})
    save(DATA / "detail-fail.json", {k: v for k, v in fails.items() if k in pool})
    for old in ("en-queue.json", "tr-cache.json"):
        (DATA / old).unlink(missing_ok=True)
    save(DATA / "status.json", {"at": NOW.isoformat(timespec="minutes"), "feeds": status})

if __name__ == "__main__":
    main()
