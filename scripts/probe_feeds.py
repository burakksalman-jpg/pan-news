import feedparser, urllib.request, time, sys
sys.path.insert(0, "scripts")
from gemini import article, UA, real_url
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r: return r.read()
C=[("TechCrunch AI","https://techcrunch.com/category/artificial-intelligence/feed/"),("VentureBeat AI","https://venturebeat.com/category/ai/feed/"),
   ("Ars Technica AI","https://arstechnica.com/ai/feed/"),("The Decoder","https://the-decoder.com/feed/"),("Simon Willison","https://simonwillison.net/atom/everything/"),
   ("Hugging Face","https://huggingface.co/blog/feed.xml"),("Google Gemini blog","https://blog.google/products/gemini/rss/"),("Wired AI","https://www.wired.com/feed/tag/ai/latest/rss"),
   ("Microsoft AI","https://blogs.microsoft.com/ai/feed/"),("NVIDIA blog","https://blogs.nvidia.com/feed/"),("Meta AI GN","https://news.google.com/rss/search?q=site:ai.meta.com/blog&hl=en-US&gl=US&ceid=US:en"),
   ("Anthropic GN","https://news.google.com/rss/search?q=site:anthropic.com/news&hl=en-US&gl=US&ceid=US:en"),("OpenAI","https://openai.com/news/rss.xml"),
   ("The Verge AI","https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),("MIT TR AI","https://www.technologyreview.com/topic/artificial-intelligence/feed"),
   ("Import AI","https://importai.substack.com/feed"),("Latent Space","https://www.latent.space/feed"),("AI News (Webrazzi YZ)","https://webrazzi.com/kategori/yapay-zeka/feed/")]
now=time.time()
for n,u in C:
    try: es=feedparser.parse(get(u)).entries
    except Exception as e: print(f"SONUÇ | {n} | akış HATA {str(e)[:40]}"); continue
    rec=sum(1 for e in es if e.get("published_parsed") and now-time.mktime(e.published_parsed)<3*86400)
    pg=[]
    for e in es[:2]:
        try: pg.append(len(article(real_url({"url":e.link}) or e.link)))
        except Exception as x: pg.append(str(x)[:18])
    print(f"SONUÇ | {n} | {len(es)} haber, 3 gün {rec}, sayfa {pg} | {es[0].title[:55] if es else ''}")
