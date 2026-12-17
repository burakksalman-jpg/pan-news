import feedparser, urllib.request, datetime as dt, time
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
BR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
C = ["https://news.google.com/rss/search?q=site:thejakartapost.com+when:2d&hl=en-ID&gl=ID&ceid=ID:en",
     "https://news.google.com/rss/search?q=site:en.tempo.co+when:2d&hl=en-ID&gl=ID&ceid=ID:en",
     "https://news.google.com/rss/search?q=bali+when:2d&hl=en-ID&gl=ID&ceid=ID:en",
     "https://www.benarnews.org/english/news/indonesian/rss.xml", "https://www.newmandala.org/feed/",
     "https://magdalene.co/feed/", "https://www.thebalitimes.com/feed/", "https://thebalisun.com/feed/",
     "https://www.kompas.id/rss", "https://go.kompas.com/rss", "https://en.vietnamplus.vn/rss/asia.rss",
     "https://www.straitstimes.com/news/asia/rss.xml", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511",
     "https://www.scmp.com/rss/318208/feed", "https://www.rnz.co.nz/rss/pacific.xml"]
now = time.time()
for u in C:
    for ua in (UA, BR):
        tag = "bot" if ua == UA else "tar"
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=25) as r:
                raw = r.read(); code = r.status
        except Exception as e:
            print(f"ua={tag} HATA {str(e)[:50]} | {u[:70]}"); continue
        es = feedparser.parse(raw).entries
        ts = [time.mktime(e.published_parsed) for e in es if e.get("published_parsed")]
        recent = sum(1 for t in ts if now - t < 3*86400)
        last = time.strftime('%Y-%m-%d', time.gmtime(max(ts))) if ts else "-"
        img = sum(1 for e in es if e.get("media_content") or e.get("media_thumbnail") or "<img" in (e.get("summary","")+str(e.get("content",""))))
        ex = (es[0].title[:60] + " / " + str(es[0].get("source", {}).get("title", ""))) if es else repr(raw[:50])
        print(f"ua={tag} {code} {len(es):3} haber, son3gün {recent:3}, son {last}, foto {img:3} | {u[:60]} | {ex}")
        if es: break
