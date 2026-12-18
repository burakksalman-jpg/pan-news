import feedparser, urllib.request, urllib.parse, re, html, time, sys
sys.path.insert(0, "scripts")
from gemini import Text, UA
C = [
 ("BirGün","https://www.birgun.net/rss/home"),("Sporx","https://www.sporx.com/_xml/rss.php"),("Donanım Haber","https://www.donanimhaber.com/rss/tum/"),
 ("Antara","https://en.antaranews.com/rss/news.xml"),("Bianet","https://bianet.org/rss/bianet"),("Cumhuriyet","https://www.cumhuriyet.com.tr/rss/son_dakika.xml"),
 ("Jakarta Post GN","https://news.google.com/rss/search?q=site:thejakartapost.com+when:2d&hl=en-ID&gl=ID&ceid=ID:en"),
 ("Anthropic GN","https://news.google.com/rss/search?q=site:anthropic.com/news&hl=en-US&gl=US&ceid=US:en"),
 ("DeepMind GN","https://news.google.com/rss/search?q=site:deepmind.google&hl=en-US&gl=US&ceid=US:en"),
 ("T24 a","https://t24.com.tr/rss/haber/son-dakika"),("T24 b","https://t24.com.tr/rss/haber/gundem"),
 ("Kronos","https://kronos34.news/feed/"),("Artı Gerçek b","https://www.artigercek.com/rss"),("Halk TV b","https://halktv.com.tr/rss"),
 ("Cointelegraph","https://cointelegraph.com/rss"),("Decrypt","https://decrypt.co/feed"),("CoinDesk","https://www.coindesk.com/arc/outboundfeeds/rss/"),
 ("Kültür Servisi","https://kulturservisi.com/feed/"),("Evrensel Spor","https://www.evrensel.net/rss/kategori/spor.xml"),("CNN Indonesia","https://www.cnnindonesia.com/nasional/rss"),
 ("CNN Indonesia ekonomi","https://www.cnnindonesia.com/ekonomi/rss"),("Al Jazeera Asia","https://www.aljazeera.com/xml/rss/all.xml"),
]
from gemini import article
def text_of(url):
    if "news.google.com" in url:
        from googlenewsdecoder import gnewsdecoder
        r = gnewsdecoder(url, interval=1); url = r.get("decoded_url") or url
    return len(article(url))
def _old(url):
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*~")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr,en"}), timeout=20) as r:
        raw = r.read(1_500_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    p = Text(); p.feed(raw); return sum(len(x) for x in p.ps)
now = time.time()
for n, u in C:
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r: raw = r.read()
        es = feedparser.parse(raw).entries
    except Exception as e:
        print(f"SONUÇ | {n} | akış HATA {str(e)[:40]}"); continue
    ts = [time.mktime(e.published_parsed) for e in es if e.get("published_parsed")]
    rec = sum(1 for t in ts if now - t < 86400)
    full = sum(1 for e in es[:10] if sum(len(c.get("value","")) for c in e.get("content",[]) or []) > 1500)
    pages = []
    for e in es[:2]:
        try: pages.append(text_of(e.link))
        except Exception as x: pages.append(str(x)[:18])
    print(f"SONUÇ | {n} | {len(es)} haber, 24s {rec}, akışta tam metin {full}/10, sayfa metni {pages}")
