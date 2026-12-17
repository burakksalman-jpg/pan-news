import feedparser, urllib.request
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
def head(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=20) as r:
            return r.status, r.headers.get("Content-Type"), len(r.read())
    except Exception as e: return str(e)[:60]
for name, u, a, b in [("MercoPress","https://en.mercopress.com/rss","/100x80/","/600x400/"),
                      ("Antara","https://en.antaranews.com/rss/news.xml","/255x170/","/800x533/"),
                      ("BBC","https://feeds.bbci.co.uk/news/world/asia/rss.xml","/240/","/800/")]:
    e = feedparser.parse(u, agent=UA).entries[0]
    m = (e.get("media_content") or e.get("media_thumbnail") or [{}])[0].get("url") or [l.get("href") for l in e.links if l.get("rel")=="enclosure"][0]
    print(name, "küçük", head(m)); print(name, "büyük", m.replace(a, b), head(m.replace(a, b)))
    print(name, "keys", [k for k in e.keys() if "media" in k or "enclos" in k])
