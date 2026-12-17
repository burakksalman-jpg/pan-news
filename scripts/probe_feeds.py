import feedparser, urllib.request, urllib.parse, re, html, time, sys
sys.path.insert(0, "scripts")
from gemini import Text, UA
C = [
 # Türkçe bağımsız / muhalif
 ("T24","https://t24.com.tr/rss"),("Halk TV","https://halktv.com.tr/service/rss.php"),("Diken","https://www.diken.com.tr/feed/"),
 ("Evrensel","https://www.evrensel.net/rss/haber.xml"),("Artı Gerçek","https://artigercek.com/service/rss.php"),("Gazete Oksijen","https://gazeteoksijen.com/rss"),
 ("Karar","https://www.karar.com/service/rss.php"),("Serbestiyet","https://serbestiyet.com/feed/"),("Independent Türkçe","https://www.indyturk.com/rss.xml"),
 ("Medyascope","https://medyascope.tv/feed/"),("Kısa Dalga","https://kisadalga.net/rss"),("Gazete Duvar","https://www.gazeteduvar.com.tr/export/rss"),
 ("Bianet","https://bianet.org/rss/bianet"),("BirGün","https://www.birgun.net/rss/home"),("Cumhuriyet","https://www.cumhuriyet.com.tr/rss/son_dakika.xml"),
 ("Sözcü","https://www.sozcu.com.tr/feeds-rss-category-sozcu"),("BBC Türkçe","https://feeds.bbci.co.uk/turkce/rss.xml"),("DW Türkçe","https://rss.dw.com/rdf/rss-tur-all"),
 ("Euronews Türkçe","https://tr.euronews.com/rss"),("Sputnik? no","https://example.invalid"),
 # ekonomi
 ("Bloomberg HT","https://www.bloomberght.com/rss"),("Para Analiz","https://www.paraanaliz.com/feed/"),("Dünya","https://www.dunya.com/rss"),
 ("Ekonomim","https://www.ekonomim.com/export/rss"),("T24 Ekonomi","https://t24.com.tr/rss/haber/ekonomi"),
 # kültür
 ("Kültür Servisi","https://www.kulturservisi.com/feed"),("Cumhuriyet Kültür","https://www.cumhuriyet.com.tr/rss/kultur-sanat.xml"),("Bant Mag","https://bantmag.com/feed"),
 # spor
 ("Sözcü Spor","https://www.sozcu.com.tr/feeds-rss-category-spor"),("T24 Spor","https://t24.com.tr/rss/haber/spor"),("BirGün Spor","https://www.birgun.net/rss/kategori/spor"),
 ("Halk TV Spor","https://halktv.com.tr/service/rss.php?categoryId=7"),("BBC Sport Football","https://feeds.bbci.co.uk/sport/football/rss.xml"),("Ajansspor","https://ajansspor.com/rss"),
 ("Sporx","https://www.sporx.com/_xml/rss.php"),("BJK resmi","https://bjk.com.tr/tr/rss"),
 # dünya en
 ("Guardian World","https://www.theguardian.com/world/rss"),("Al Jazeera","https://www.aljazeera.com/xml/rss/all.xml"),("France24","https://www.france24.com/en/rss"),
 ("NPR World","https://feeds.npr.org/1004/rss.xml"),("Guardian Americas","https://www.theguardian.com/world/americas/rss"),("Guardian Europe","https://www.theguardian.com/world/europe-news/rss"),
 ("Guardian MidEast","https://www.theguardian.com/world/middleeast/rss"),("Guardian Asia","https://www.theguardian.com/world/asia/rss"),("Guardian Africa","https://www.theguardian.com/world/africa/rss"),
 ("Guardian Indonesia","https://www.theguardian.com/world/indonesia/rss"),("Buenos Aires Times","https://www.batimes.com.ar/feed"),("MercoPress","https://en.mercopress.com/rss"),
 ("CNA Asia","https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511"),("Politico Europe","https://www.politico.eu/feed/"),
 ("Middle East Eye","https://www.middleeasteye.net/rss"),("BBC World","https://feeds.bbci.co.uk/news/world/rss.xml"),
 # Endonezya
 ("Antara","https://en.antaranews.com/rss/news.xml"),("Bali Times","https://www.thebalitimes.com/feed/"),("BBC Indonesia","https://feeds.bbci.co.uk/indonesia/rss.xml"),
 ("Kompas","https://rss.kompas.com/api/feed/social?apikey=bc58c81819dff4b8d5c53540a2fc7ffd83e6314a"),("Detik","https://news.detik.com/berita/rss"),
 ("CNN Indonesia","https://www.cnnindonesia.com/nasional/rss"),("Tempo ID","https://rss.tempo.co/nasional"),("Jakarta Post GN","https://news.google.com/rss/search?q=site:thejakartapost.com+when:2d&hl=en-ID&gl=ID&ceid=ID:en"),
 # teknoloji / yz
 ("Webtekno","https://www.webtekno.com/rss.xml"),("Donanım Haber","https://www.donanimhaber.com/rss/tum/"),("Teknoblog","https://www.teknoblog.com/feed/"),
 ("Log","https://www.log.com.tr/feed/"),("The Verge","https://www.theverge.com/rss/index.xml"),("TechCrunch","https://techcrunch.com/feed/"),("Ars Technica","https://feeds.arstechnica.com/arstechnica/index"),
 ("OpenAI","https://openai.com/news/rss.xml"),("Anthropic","https://www.anthropic.com/rss.xml"),("Google AI","https://blog.google/technology/ai/rss/"),
 ("DeepMind","https://deepmind.google/blog/rss.xml"),("MIT TR AI","https://www.technologyreview.com/topic/artificial-intelligence/feed"),("Verge AI","https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
 # kripto / dünya ekonomi
 ("CoinDesk","https://www.coindesk.com/arc/outboundfeeds/rss/"),("Guardian Business","https://www.theguardian.com/business/rss"),("CNBC World","https://www.cnbc.com/id/100727362/device/rss/rss.html"),
 ("BBC Business","https://feeds.bbci.co.uk/news/business/rss.xml"),
]
def text_of(url):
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
