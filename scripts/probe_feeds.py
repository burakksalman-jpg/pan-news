import urllib.request, re, feedparser
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20); return r.status, r.read().decode('utf-8','ignore')
    except Exception as e: return str(e)[:80], ''
st,h=get("https://www.cnbce.com/")
print("HOME",st,len(h)); print(sorted(set(re.findall(r'href="([^"]*(?:rss|feed|xml)[^"]*)"',h)))[:20])
for u in ["https://www.cnbce.com/rss","https://www.cnbce.com/rss.xml","https://www.cnbce.com/feed","https://www.cnbce.com/rss/haberler","https://www.cnbce.com/sitemap/news.xml","https://www.cnbce.com/news-sitemap.xml"]:
    st,t=get(u); f=feedparser.parse(t) if t else None
    print(u,st,len(t), len(f.entries) if f else 0, [ (e.title[:60], e.link) for e in (f.entries[:3] if f else [])])
links=[l for l in re.findall(r'href="(/[^"]*-v\d+)"',h)][:3]
for l in links:
    st,t=get("https://www.cnbce.com"+l); ps=re.findall(r'<p[^>]*>(.*?)</p>',t,re.S)
    print("ART",l,st,len(t),len(ps), re.sub('<[^>]+>','',' '.join(ps))[:300])
