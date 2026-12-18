import feedparser, urllib.request, json, time, sys
sys.path.insert(0, "scripts")
from gemini import article, UA
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r: return r.read()
C = [("Bant Mag","https://bantmag.com/feed"),("Argonotlar","https://www.argonotlar.com/feed/"),("Radyo Eksen","https://www.radyoeksen.com/feed"),
 ("Zorlu PSM","https://www.zorlupsm.com/feed"),("İKSV","https://www.iksv.org/tr/rss"),("İKSV b","https://www.iksv.org/tr/haberler/rss"),
 ("Loudwire","https://loudwire.com/feed/"),("Metal Injection","https://metalinjection.net/feed"),("Blabbermouth","https://blabbermouth.net/feed"),
 ("Kültür Servisi b","https://www.kulturservisi.com/feed/"),("Gazete Oksijen Kültür","https://gazeteoksijen.com/rss/kultur-sanat"),("Artforum","https://www.artforum.com/feed/"),
 ("Bianet b","https://bianet.org/rss/kultur-sanat"),("Cumhuriyet Kültür","https://www.cumhuriyet.com.tr/rss/kultur-sanat.xml"),("Sanatatak","https://www.sanatatak.com/feed")]
now=time.time()
for n,u in C:
    try: es=feedparser.parse(get(u)).entries
    except Exception as e: print(f"SONUÇ | {n} | akış HATA {str(e)[:40]}"); continue
    rec=sum(1 for e in es if e.get("published_parsed") and now-time.mktime(e.published_parsed)<7*86400)
    pg=[]
    for e in es[:2]:
        try: pg.append(len(article(e.link)))
        except Exception as x: pg.append(str(x)[:18])
    print(f"SONUÇ | {n} | {len(es)} haber, 7 gün {rec}, sayfa {pg} | {es[0].title[:50] if es else ''}")
# Süper Lig
for key in ("123","3"):
    for path in ("search_all_leagues.php?c=Turkey&s=Soccer","lookuptable.php?l=4339&s=2026-2027","eventsround.php?id=4339&r=16&s=2026-2027","eventsnextleague.php?id=4339","eventspastleague.php?id=4339"):
        u=f"https://www.thesportsdb.com/api/v1/json/{key}/{path}"
        try:
            d=json.loads(get(u)); k=list(d.keys())[0]; v=d[k]
            print(f"SONUÇ | SportsDB {key} {path} | {k}: {len(v) if v else v} | {json.dumps(v[0] if v else None, ensure_ascii=False)[:260]}")
        except Exception as e: print(f"SONUÇ | SportsDB {key} {path} | HATA {str(e)[:60]}")
for t in ("2026–27_Süper_Lig","2026-27 Süper Lig"):
    try:
        d=json.loads(get("https://en.wikipedia.org/w/api.php?action=parse&format=json&prop=wikitext&page="+urllib.request.quote(t)))
        w=d.get("parse",{}).get("wikitext",{}).get("*","")
        print(f"SONUÇ | Wikipedia {t} | {len(w)} harf | tablo {'{{#invoke:sports table' in w.lower()} | sonuç {'{{#invoke:sports results' in w.lower()}")
    except Exception as e: print(f"SONUÇ | Wikipedia {t} | HATA {str(e)[:60]}")
try:
    d=json.loads(get("https://tr.wikipedia.org/w/api.php?action=parse&format=json&prop=wikitext&page="+urllib.request.quote("2026-27 Süper Lig")))
    w=d.get("parse",{}).get("wikitext",{}).get("*","");print(f"SONUÇ | trWiki | {len(w)} harf")
except Exception as e: print("SONUÇ | trWiki HATA",str(e)[:60])
for u in ("https://www.tff.org/default.aspx?pageID=198","https://www.tff.org/Default.aspx?pageId=142"):
    try: print(f"SONUÇ | TFF {u[-12:]} | {len(get(u))} bayt")
    except Exception as e: print(f"SONUÇ | TFF | HATA {str(e)[:60]}")
