import urllib.request, re, feedparser, collections
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36","Accept":"text/html,application/xhtml+xml","Accept-Language":"tr-TR,tr;q=0.9"}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20); return r.status, r.read().decode('utf-8','ignore')
    except Exception as e: return str(e)[:80], ''
f=feedparser.parse(get("https://www.cnbce.com/rss")[1])
e=f.entries[0]; print("KEYS",list(e.keys()))
for e in f.entries[:3]:
    c=(e.get('content') or [{}])[0].get('value','') or e.get('summary','')
    print("FEEDTXT",len(re.sub('<[^>]+>','',c)), re.sub('<[^>]+>','',c)[:200])
print("TAGS",collections.Counter(t.term for e in f.entries for t in e.get('tags',[])).most_common(15))
print("DATES",f.entries[0].get('published'),f.entries[-1].get('published'))
for e in f.entries[:3]:
    st,t=get(e.link); ps=re.findall(r'<p[^>]*>(.*?)</p>',t,re.S)
    print("ART",st,len(t),len(ps), re.sub('<[^>]+>','',' '.join(ps))[:250])
for e in f.entries:
    if re.search('oscar|film|sinema|konser',e.title,re.I): print("KULTUR",e.title)
