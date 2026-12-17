import urllib.request
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
def head(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=20) as r:
            return r.status, r.headers.get("Content-Type"), len(r.read())
    except Exception as e: return str(e)[:60]
for u in ["https://ichef.bbci.co.uk/ace/standard/240/cpsprodpb/e299/live/1f44b540-db7c-11f0-a49c-63a4c5ce0e9e.jpg",
          "https://ichef.bbci.co.uk/ace/standard/800/cpsprodpb/e299/live/1f44b540-db7c-11f0-a49c-63a4c5ce0e9e.jpg"]:
    print("BBC", u[35:60], head(u))
import feedparser, re
e = feedparser.parse("https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml", agent=UA).entries[0]
m = e.media_thumbnail[0]["url"]; print("BBC gerçek", head(m), head(m.replace("/240/", "/800/")))
e = feedparser.parse("https://en.antaranews.com/rss/news.xml", agent=UA).entries[0]
s = re.search(r'<img[^>]+src="([^"]+)"', e.get("summary", "")).group(1)
print("Antara", s, head(s)); b = re.sub(r"/cache/\d+x\d+/", "/cache/800x533/", s); print("Antara büyük", b, head(b))
