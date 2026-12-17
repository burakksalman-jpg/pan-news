import feedparser, urllib.request, re
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
from googlenewsdecoder import gnewsdecoder
for q in ("thejakartapost.com", "en.tempo.co"):
    es = feedparser.parse(f"https://news.google.com/rss/search?q=site:{q}+when:2d&hl=en-ID&gl=ID&ceid=ID:en").entries[:3]
    for e in es:
        try:
            r = gnewsdecoder(e.link, interval=1)
            u = r.get("decoded_url") if r.get("success") else None
            print("ÇÖZÜM", q, bool(u), (u or str(r))[:90])
            if u:
                try:
                    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=20) as x:
                        h = x.read().decode("utf-8", "replace")
                    ps = [p for p in re.findall(r"<p[^>]*>(.*?)</p>", h, re.S) if len(re.sub("<[^>]+>", "", p)) > 60]
                    print("   SAYFA", x.status, "paragraf", len(ps), "harf", sum(len(p) for p in ps))
                except Exception as ex:
                    print("   SAYFA HATA", str(ex)[:60])
        except Exception as ex:
            print("ÇÖZÜM HATA", q, str(ex)[:80])
