import feedparser, urllib.request, time, sys
sys.path.insert(0, "scripts")
from gemini import article, UA, real_url
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r: return r.status, r.read()
C=[("Aposto rss","https://aposto.com/rss"),("Aposto feed","https://aposto.com/feed"),("Aposto rss.xml","https://aposto.com/rss.xml"),
   ("Aposto GN","https://news.google.com/rss/search?q=site:aposto.com+when:3d&hl=tr&gl=TR&ceid=TR:tr"),
   ("T24 GN","https://news.google.com/rss/search?q=site:t24.com.tr+when:1d&hl=tr&gl=TR&ceid=TR:tr"),("T24 rss2","https://t24.com.tr/rss/haber/son-dakika"),
   ("Oksijen feed","https://gazeteoksijen.com/feed"),("Oksijen rss.xml","https://gazeteoksijen.com/rss.xml"),
   ("Oksijen GN","https://news.google.com/rss/search?q=site:gazeteoksijen.com+when:2d&hl=tr&gl=TR&ceid=TR:tr"),
   ("bptfinans.com","https://bptfinans.com"),("www.bptfinans.com","https://www.bptfinans.com"),("gloob.com.tr","https://gloob.com.tr"),("gloob.com","https://gloob.com"),("gloobnews","https://gloobnews.com")]
now=time.time()
for n,u in C:
    try: code,raw=get(u)
    except Exception as e: print(f"SONUÇ | {n} | HATA {str(e)[:50]}"); continue
    es=feedparser.parse(raw).entries
    if not es:
        import re; t=re.search(rb"<title>(.*?)</title>",raw,re.S); print(f"SONUÇ | {n} | {code} akış değil | başlık: {t.group(1)[:80] if t else ''}"); continue
    rec=sum(1 for e in es if e.get("published_parsed") and now-time.mktime(e.published_parsed)<86400)
    pg=[]
    for e in es[:3]:
        try:
            v={"url":e.link}; u2=real_url(v) or e.link; pg.append(len(article(u2)))
        except Exception as x: pg.append(str(x)[:18])
    print(f"SONUÇ | {n} | {len(es)} haber, 24s {rec}, sayfa metni {pg} | {es[0].title[:60]}")
