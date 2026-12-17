import feedparser, re
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
def img(e):
    for k in ("media_content", "media_thumbnail"):
        for m in e.get(k, []) or []:
            if m.get("url"): return m["url"]
    for l in e.get("links", []) or []:
        if l.get("rel") == "enclosure" and str(l.get("type", "")).startswith("image"): return l.get("href")
    m = re.search(r'<img[^>]+src="([^"]+)"', e.get("summary", "") + str(e.get("content", "")))
    return m.group(1) if m else None
C = [("Antara EN","https://en.antaranews.com/rss/news.xml"),("Jakarta Globe","https://jakartaglobe.id/rss"),("Bali Sun","https://thebalisun.com/feed/"),
     ("Jakarta Post","https://www.thejakartapost.com/feed"),("Tempo EN","https://en.tempo.co/rss"),
     ("MercoPress","https://en.mercopress.com/rss"),("Buenos Aires Times","https://www.batimes.com.ar/feed"),("Rio Times","https://www.riotimesonline.com/feed/"),
     ("Al Jazeera","https://www.aljazeera.com/xml/rss/all.xml")]
import json, pathlib
for n,u,*_ in C + [(x[0],x[1]) for x in __import__("build").FEEDS]:
    try:
        f = feedparser.parse(u, agent=UA); es = f.entries[:40]
        im = sum(1 for e in es if img(e)); ex = next((img(e) for e in es if img(e)), "")
        print(f"{n:20} {len(es):3} haber, {im:3} fotolu | {es[0].title[:60] if es else f.get('bozo_exception','')} | {str(ex)[:70]}")
    except Exception as x: print(n, "HATA", str(x)[:80])
