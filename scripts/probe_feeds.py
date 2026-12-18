import feedparser, urllib.request, time, sys
sys.path.insert(0, "scripts")
from gemini import article, UA
C = [("Ajansspor","https://ajansspor.com/rss"),("Duhuliye","https://www.duhuliye.com/feed"),("Goal TR","https://www.goal.com/feeds/tr/news"),
 ("Cumhuriyet Spor","https://www.cumhuriyet.com.tr/rss/spor.xml"),("Mackolik","https://www.mackolik.com/rss"),("Sporx","https://www.sporx.com/_xml/rss.php"),
 ("BBC Sport TR? Euronews spor","https://tr.euronews.com/rss?level=vertical&name=sport"),("Kartal Yuvası","https://www.kartalyuvasi.com.tr/feed"),
 ("Africanews","https://www.africanews.com/feed/rss"),("NPR Africa","https://feeds.npr.org/1126/rss.xml"),("AllAfrica","https://allafrica.com/tools/headlines/rdf/latest/headlines.rdf"),
 ("Cointelegraph TR","https://tr.cointelegraph.com/rss"),("Bitcoin Magazine","https://bitcoinmagazine.com/.rss/full/"),("The Block","https://www.theblock.co/rss.xml"),
 ("Evrensel Kültür","https://www.evrensel.net/rss/kategori/kultur-sanat.xml"),("Sanatatak","https://www.sanatatak.com/feed"),("Kültür Servisi","https://www.kulturservisi.com/rss"),
 ("Bianet Kültür","https://bianet.org/rss/kultur"),("Independent TR Kültür","https://www.indyturk.com/rss/kultur-sanat.xml"),("BBC Türkçe Kültür? DW Kültür","https://rss.dw.com/rdf/rss-tur-cul"),
 ("Arkitera","https://www.arkitera.com/feed/"),("Artful","https://www.artfulliving.com.tr/rss")]
now=time.time()
for n,u in C:
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r: es=feedparser.parse(r.read()).entries
    except Exception as e: print(f"SONUÇ | {n} | akış HATA {str(e)[:40]}"); continue
    rec=sum(1 for e in es if e.get("published_parsed") and now-time.mktime(e.published_parsed)<86400)
    pg=[]
    for e in es[:2]:
        try: pg.append(len(article(e.link)))
        except Exception as x: pg.append(str(x)[:18])
    print(f"SONUÇ | {n} | {len(es)} haber, 24s {rec}, sayfa {pg}")
