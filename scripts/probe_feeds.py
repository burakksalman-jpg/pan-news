import feedparser, urllib.request, datetime as dt, time
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
BR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
C = ["https://en.tempo.co/rss", "https://en.tempo.co/rss/terkini", "https://rss.tempo.co/en", "https://en.tempo.co/feed",
     "https://www.thejakartapost.com/rss", "https://www.thejakartapost.com/feed", "https://www.thejakartapost.com/rss/latest",
     "https://jakartaglobe.id/rss", "https://jakartaglobe.id/rss/news",
     "https://thebalisun.com/feed/", "https://www.indonesiaexpat.id/feed/", "https://coconuts.co/bali/feed/",
     "https://en.antaranews.com/rss/culture-tourism.xml", "https://en.antaranews.com/rss/features.xml", "https://en.antaranews.com/rss/entertainment.xml",
     "https://www.balidiscovery.com/feed/", "https://news.mongabay.com/list/indonesia/feed/", "https://www.thebalitimes.com/feed/",
     "https://jakartaglobe.id/rss/lifestyle", "https://en.tempo.co/rss/arts-culture"]
now = time.time()
for u in C:
    for ua in (UA, BR):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=25) as r:
                raw = r.read(); code = r.status
        except Exception as e:
            print(f"{u:55} ua={'bot' if ua==UA else 'tar'} HATA {str(e)[:60]}"); continue
        f = feedparser.parse(raw); es = f.entries
        recent = sum(1 for e in es if e.get("published_parsed") and now - time.mktime(e.published_parsed) < 3*86400)
        img = sum(1 for e in es if e.get("media_content") or e.get("media_thumbnail") or "<img" in (e.get("summary","")+str(e.get("content",""))) or any(l.get("rel")=="enclosure" for l in e.get("links",[])))
        print(f"{u:55} ua={'bot' if ua==UA else 'tar'} {code} {len(es):3} haber, son3gün {recent:3}, foto {img:3} | {es[0].title[:50] if es else raw[:60]!r}")
        if es: break
