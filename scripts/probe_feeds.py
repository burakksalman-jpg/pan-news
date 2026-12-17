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
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=25) as r:
                raw = r.read(); code = r.status
        except Exception as e:
            last = max((time.mktime(e.published_parsed) for e in es if e.get("published_parsed")), default=0)
        print(f"son: {time.strftime('%Y-%m-%d', time.gmtime(last)) if last else '-'}", end=" ")
        if "google" in u and es: print("ÖRN:", es[0].title[:70], es[0].get("source", {}).get("title"), es[0].link[:60], end=" ")
        print(f"{u[:55]:55} ua={'bot' if ua==UA else 'tar'} HATA {str(e)[:60]}"); continue
        f = feedparser.parse(raw); es = f.entries
        recent = sum(1 for e in es if e.get("published_parsed") and now - time.mktime(e.published_parsed) < 3*86400)
        img = sum(1 for e in es if e.get("media_content") or e.get("media_thumbnail") or "<img" in (e.get("summary","")+str(e.get("content",""))) or any(l.get("rel")=="enclosure" for l in e.get("links",[])))
        last = max((time.mktime(e.published_parsed) for e in es if e.get("published_parsed")), default=0)
        print(f"son: {time.strftime('%Y-%m-%d', time.gmtime(last)) if last else '-'}", end=" ")
        if "google" in u and es: print("ÖRN:", es[0].title[:70], es[0].get("source", {}).get("title"), es[0].link[:60], end=" ")
        print(f"{u[:55]:55} ua={'bot' if ua==UA else 'tar'} {code} {len(es):3} haber, son3gün {recent:3}, foto {img:3} | {es[0].title[:50] if es else raw[:60]!r}")
        if es: break
