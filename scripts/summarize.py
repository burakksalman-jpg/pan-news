"""PAN news: özetsiz haberleri GitHub Models ile (ücretsiz, Claude kotası harcamaz) Türkçe özetler.
Her çalışmada sınırlı sayıda haber işler; ücretsiz sınır dolarsa durur, bir sonraki saatte devam eder."""
import json, os, re, html, time, pathlib, urllib.request, urllib.error, datetime as dt
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TZ = dt.timezone(dt.timedelta(hours=3))
TODAY = dt.datetime.now(TZ).date().isoformat()
PER_RUN = int(os.environ.get("PER_RUN", "12"))
MODELS = ["openai/gpt-4.1-mini", "openai/gpt-4o-mini"]
TOKEN = os.environ.get("GITHUB_TOKEN", "")
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
ORDER = ["besiktas", "tr-siyaset", "tr-gundem", "tr-ekonomi", "kuzey-amerika", "avrupa", "ortadogu", "asya",
         "guney-amerika", "afrika", "endonezya", "ekonomi", "spor", "yz", "teknoloji", "tr-kultur", "kripto"]

PROMPT = ("Aşağıda bir haber makalesinin metni var. Bu haberi, okuyan kişi kaynağa hiç gitmeden tüm olayı anlayacak şekilde "
          "Türkçe özetle. Kurallar: 5-8 cümle (yaklaşık 90-150 kelime), 2-3 kısa paragraf, paragraflar arasında boş satır. "
          "Kendi cümlelerinle yaz, makaleden cümle kopyalama. Ne oldu, kim, ne zaman, nerede, önemli rakamlar ve açıklamalar "
          "(kimin söylediğini belirt), sonrasında ne olacak (makale söylüyorsa). Tarafsız dil, yorum ve tahmin yok, metinde "
          "olmayan bilgi ekleme. Haber bir iddiaysa bunu açıkça belirt. Sadece özeti yaz, başlık ya da giriş cümlesi yazma.")

class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.ps, self.cur, self.depth, self.skip = [], [], 0, 0
    def handle_starttag(self, tag, a):
        if tag in ("script", "style", "nav", "footer", "aside", "form"): self.skip += 1
        if tag == "p": self.depth += 1; self.cur = []
    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "aside", "form") and self.skip: self.skip -= 1
        if tag == "p" and self.depth:
            self.depth -= 1; t = re.sub(r"\s+", " ", "".join(self.cur)).strip()
            if len(t) > 40: self.ps.append(t)
    def handle_data(self, d):
        if self.depth and not self.skip: self.cur.append(d)

def article(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr,en"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read(1_500_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    p = Text(); p.feed(raw)
    seen, out = set(), []
    for t in p.ps:
        if t not in seen: seen.add(t); out.append(html.unescape(t))
    return "\n".join(out)[:7000]

class Limit(Exception): pass

def ask(title, text):
    body = {"messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": f"Başlık: {title}\n\nMetin:\n{text}"}],
            "temperature": 0.2, "max_tokens": 600}
    for m in MODELS:
        req = urllib.request.Request("https://models.github.ai/inference/chat/completions", data=json.dumps({**body, "model": m}).encode(),
                                     headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.load(r)["choices"][0]["message"]["content"].strip()
                return re.sub(r"\n{2,}", "\n", out)
        except urllib.error.HTTPError as e:
            if e.code == 429: raise Limit()
            if e.code in (400, 404): continue
            raise
    return None

def main():
    path = DATA / f"{TODAY}.json"
    if not TOKEN or not path.exists(): return
    day = json.loads(path.read_text("utf-8"))
    cache = json.loads((DATA / "detail-cache.json").read_text("utf-8")) if (DATA / "detail-cache.json").exists() else {}
    failp = DATA / "detail-fail.json"
    fail = json.loads(failp.read_text("utf-8")) if failp.exists() else {}
    queues = [[i for i in day["sections"].get(s, []) if i["url"] not in cache and fail.get(i["url"], 0) < 2] for s in ORDER]
    todo = []
    while any(queues) and len(todo) < PER_RUN:  # bölümler arasında sırayla dağıt
        for q in queues:
            if q and len(todo) < PER_RUN: todo.append(q.pop(0))
    done = 0
    for it in todo:
        try:
            text = article(it["url"])
            if len(text) < 300: fail[it["url"]] = fail.get(it["url"], 0) + 1; continue
            s = ask(it["title"], text)
            if s: cache[it["url"]] = s; done += 1
            else: fail[it["url"]] = fail.get(it["url"], 0) + 1
        except Limit:
            print("Ücretsiz sınır doldu, sonraki çalışmada devam."); break
        except Exception as e:
            print("Atlandı:", it["url"], str(e)[:100]); fail[it["url"]] = fail.get(it["url"], 0) + 1
        time.sleep(4)
    (DATA / "detail-cache.json").write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), "utf-8")
    failp.write_text(json.dumps({k: v for k, v in fail.items() if k not in cache}, ensure_ascii=False), "utf-8")
    print("Özetlenen:", done)

if __name__ == "__main__":
    main()
