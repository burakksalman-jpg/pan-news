"""PAN news: Google Gemini (ücretsiz katman) ile sabah işleri. Claude kullanmaz.
1) İngilizce BBC haberlerinin başlık ve kısa özetini Türkçeye çevirir.
2) Önemli 20 haberin sayfasını açıp 5-8 cümlelik Türkçe özet yazar.
3) "Günün öne çıkanları"nı yazar.
Ücretsiz sınır dolarsa ya da bir hata olursa sessizce durur; site kısa özetlerle çalışmaya devam eder."""
import json, os, re, html, time, pathlib, urllib.request, urllib.error, datetime as dt
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TZ = dt.timezone(dt.timedelta(hours=3))
NOW = dt.datetime.now(TZ)
TODAY = NOW.date().isoformat()
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
API = "https://generativelanguage.googleapis.com/v1beta"
UA = "Mozilla/5.0 (compatible; PAN-news-reader/1.0)"
PREFER = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-flash-lite-latest"]
GAP = 5  # istekler arası bekleme (saniye), dakikalık sınırı aşmamak için

PLAN = [  # (grup adı, bölümler, kaç haber)
    ("Türkiye", ["tr-siyaset", "tr-gundem", "tr-ekonomi"], 8),
    ("Dünya", ["kuzey-amerika", "avrupa", "ortadogu", "asya", "guney-amerika", "afrika", "endonezya", "ekonomi"], 6),
    ("Spor", ["besiktas", "spor"], 4),
    ("Teknoloji", ["yz", "teknoloji"], 2),
]

LIGHT = re.compile(r"(?<![0-9a-zçğıöşüâî])(tarif(?!e)|yemek tarif|pilav|tatlı tarif|çorba|mutfağ|sofra|magazin|ünlü çift|aşk yaşı|sevgili|boşan|evlen|nişanlan|düğün|"
                   r"burç|astroloji|horoskop|rüyada|vizyon|sinemalarda|fragman|dizisi|dizinin|yeni bölüm|reyting|konusu ne|oyuncuları kim|nereden izlen|ne zaman yayın|"
                   r"şarkıcı|albüm|moda|kombin|güzellik|makyaj|diyet|kilo ver|tüyo|püf noktası|hangi kanalda|saat kaçta|şifreli mi|çekiliş|indirim kodu|"
                   r"hava durumu|namaz vakti|en iyi yemeğ)")

def light(it):
    t = (it.get("title", "") + " " + it.get("url", "")).replace("İ", "i").replace("I", "ı").lower()
    return bool(LIGHT.search(t))

class Stop(Exception):
    """Ücretsiz sınır doldu ya da anahtar çalışmıyor: bugünlük dur."""

def load(p, d):
    try:
        return json.loads(p.read_text("utf-8"))
    except Exception:
        return d

def save(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), "utf-8")

def http(url, body=None, timeout=90):
    h = {"User-Agent": UA}
    if "googleapis" in url:
        h["x-goog-api-key"] = KEY
    if body is not None:
        h["Content-Type"] = "application/json"
        body = json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def pick_model():
    try:
        names = [m["name"].split("/")[-1] for m in http(f"{API}/models?pageSize=200").get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
    except urllib.error.HTTPError as e:
        raise Stop(f"Model listesi alınamadı (HTTP {e.code}) — anahtar geçersiz olabilir.")
    for p in PREFER:
        if p in names:
            return p
    lite = sorted([n for n in names if "flash-lite" in n and "preview" not in n], reverse=True)
    if lite:
        return lite[0]
    raise Stop("Uygun ücretsiz model bulunamadı. Mevcut: " + ", ".join(names[:15]))

MODEL = None
USED = 0

def ask(prompt, as_json=False, tokens=900):
    global USED
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": tokens}}
    if as_json:
        body["generationConfig"]["responseMimeType"] = "application/json"
    out = None
    for attempt in range(4):  # yoğunlukta (503) ya da dakikalık sınırda (429) bekleyip yeniden dene
        time.sleep(GAP if attempt == 0 else 30 * attempt)
        try:
            out = http(f"{API}/models/{MODEL}:generateContent", body)
            break
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            print(f"Gemini HTTP {e.code} (deneme {attempt + 1}): {msg[:120]}")
            if e.code in (401, 403) or (e.code == 429 and ("per day" in msg.lower() or "perday" in msg.lower().replace(" ", ""))):
                raise Stop(f"Gemini HTTP {e.code}: {msg[:160]}")
            if e.code not in (429, 500, 502, 503, 504):
                return None
            if e.code == 429 and attempt >= 1:
                raise Stop("Ücretsiz sınır doldu.")
        except Exception as e:
            print("Gemini bağlantı:", str(e)[:100])
    if out is None:
        return None
    USED += 1
    try:
        text = "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"]).strip()
    except Exception:
        return None
    if as_json:
        text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
        try:
            return json.loads(text)
        except Exception:
            print("Gemini JSON değil:", text[:120])
            return None
    return text

# ---------- makale metni ----------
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

# ---------- 1) çeviri ----------
def translate():
    queue = load(DATA / "en-queue.json", [])
    cache = load(DATA / "tr-cache.json", {})
    todo = [q for q in queue if q["link"] not in cache]
    done = 0
    for region_group in (False, True):
        group = [q for q in todo if (q.get("region") == "endonezya") == region_group]
        for i in range(0, len(group), 40):
            part = group[i:i + 40]
            items = [{"n": n, "title": q["title"], "summary": q.get("summary", "")} for n, q in enumerate(part)]
            fmt = '[{"n":0,"title":"...","summary":"..."}]'
            res = ask("Aşağıdaki haber başlıklarını ve kısa özetlerini doğal, sade Türkçeye çevir (zaten Türkçe olanları aynen bırak). "
                      "Başlık en fazla 14 kelime, özet 1-2 kısa cümle (özet boşsa boş bırak). Anlamı koru, tarafsız ol, bilgi ekleme. "
                      + "Marka, mekân, kişi ve yer adlarını çevirme. "
                      + "Sadece şu biçimde JSON dizi döndür: " + fmt + "\n\n"
                      + json.dumps(items, ensure_ascii=False), as_json=True, tokens=9000)
            if not isinstance(res, list):
                continue
            for r in res:
                try:
                    q = part[int(r["n"])]
                    if not r.get("title"):
                        continue
                    entry = {"title": str(r["title"]).strip(), "summary": str(r.get("summary", "")).strip()}
                    if region_group:
                        entry["id"] = True
                        entry.pop("judged", None)
                    cache[q["link"]] = entry
                    done += 1
                except Exception:
                    pass
            save(DATA / "tr-cache.json", cache)
    judge(cache)
    return done

JUDGE_V = 2
JUDGE = ("Bir Türk okur için Endonezya bölümü hazırlıyorsun. Aşağıdaki her haber için tek tek karar ver.\n"
         "k=0 (ELE): küçük kasaba, köy, ilçe ya da tek bir ildeki yerel haber (Bali hariç); 'bakan/bakanlık/kurum şunu açıkladı, hedefliyor, teşvik ediyor, "
         "çağrıda bulundu, destekliyor' türü sıradan resmi açıklama; toplantı, ziyaret, imza töreni, atama, protokol gibi önemsiz idari haber; "
         "şirket tanıtımı ya da basın bülteni; 'X hakkında son haberler / bilinmesi gerekenler' türü sayfalar; Endonezya ile ilgisi olmayan haber.\n"
         "k=1 (TUT): ülke çapında önemli siyaset, ekonomi, yasa, hukuk, afet, kaza, toplumsal tartışma, devlet başkanının önemli uluslararası görüşmeleri "
         "ve anlaşmaları; ilgi çekici kültür, yaşam, turizm, eğlence, sanat, festival ve etkinlik haberleri.\n"
         "b=1: haber Bali adasıyla ilgiliyse (Bali haberleri her zaman k=1).\n"
         "Sadece JSON dizi döndür, her haber için bir öğe: [{\"n\":0,\"k\":1,\"b\":0}, ...]")

def judge(cache):
    urls = {i["url"] for f in DATA.glob("20??-??-??.json") for i in load(f, {}).get("sections", {}).get("endonezya", [])}
    keys = [k for k, v in cache.items() if (v.get("id") or "keep" in v or k in urls) and v.get("jv") != JUDGE_V]
    for i in range(0, len(keys), 30):
        part = keys[i:i + 30]
        res = ask(JUDGE + "\n\n" + "\n".join(f"{n}: {cache[k]['title']}" for n, k in enumerate(part)), as_json=True, tokens=1500)
        if not isinstance(res, list):
            continue
        got = {}
        for r in res:
            try:
                got[int(r["n"])] = (int(r.get("k", 1)), int(r.get("b", 0)))
            except Exception:
                pass
        if len(got) < len(part) * 0.8:
            print("Eleme cevabı eksik geldi, bu grup sonraya kaldı."); continue
        for n, k in enumerate(part):
            keepit, bali = got.get(n, (1, 0))
            v = cache[k]
            v["bali"] = bool(bali)
            v["keep"] = bool(bali) or bool(keepit)
            v["judged"] = True; v["jv"] = JUDGE_V; v["d"] = TODAY
        print(f"Endonezya eleme: {len(part)} haberden {sum(1 for k in part if not cache[k]['keep'])} elendi")
        print("  tutulan örnek:", [cache[k]["title"][:45] for k in part if cache[k]["keep"]][:4])
        print("  elenen örnek:", [cache[k]["title"][:45] for k in part if not cache[k]["keep"]][:4])
        save(DATA / "tr-cache.json", cache)

# ---------- 2) uzun özetler ----------
def day_items():
    d = load(DATA / f"{TODAY}.json", {})
    return d.get("sections", {})

def choose(sections, cache):
    """Her gruptan önemli haberleri Gemini'ye seçtirir; olmazsa en yenileri alır."""
    pools, lines = {}, []
    for g, secs, n in PLAN:
        pool = [i for s in secs for i in sections.get(s, []) if i["url"] not in cache and not light(i)]
        pool.sort(key=lambda i: (0 if i in sections.get("besiktas", []) else 1, -i["ts"]))
        pool = pool[:40]
        pools[g] = pool
        lines.append(f"## {g} ({n} seç)")
        lines += [f"{g[0]}{k}: {i['title']}" for k, i in enumerate(pool)]
    picked = {}
    res = ask("Türkiye'de yaşayan bir okur için bugünün en önemli haberlerini seç. Her gruptan parantezde yazan sayı kadar seç. "
              "Aynı olayı anlatan haberlerden yalnızca birini seç. Önemli haber; siyaset, ekonomi, toplum, hukuk, dünya olayları, büyük kazalar ve afetler, bilim ve teknoloji gelişmeleri, "
              "spor kulüplerinin önemli gelişmeleridir. Yemek tarifi, magazin, ünlü hayatı, sinema vizyonu, dizi, burç, alışveriş, tüyo, maç saati ve kanal bilgisi gibi hafif haberleri ASLA seçme. Spor grubunda Beşiktaş haberi varsa en az birini mutlaka seç. "
              "Sadece kodları JSON dizi olarak döndür, örnek: [\"T0\",\"D3\"]\n\n" + "\n".join(lines), as_json=True, tokens=400)
    codes = res if isinstance(res, list) else []
    for g, secs, n in PLAN:
        chosen = []
        for c in codes:
            c = str(c)
            if c[:1] == g[0] and c[1:].isdigit() and int(c[1:]) < len(pools[g]):
                it = pools[g][int(c[1:])]
                if it not in chosen: chosen.append(it)
        bjk = [i for i in pools[g] if i in sections.get("besiktas", [])]
        if g == "Spor" and bjk and not any(i in bjk for i in chosen):
            chosen.insert(0, bjk[0])
        for it in pools[g]:  # eksik kalırsa en yenilerle tamamla (sayfası açılmazsa yedek)
            if it not in chosen: chosen.append(it)
        picked[g] = (chosen, n)
    return picked

SUM = ("Aşağıda bir haber makalesinin metni var. Bu haberi, okuyan kişi kaynağa hiç gitmeden tüm olayı anlayacak şekilde Türkçe özetle. "
       "Kurallar: 5-8 cümle (yaklaşık 90-150 kelime), 2-3 kısa paragraf, paragraflar arasında boş satır. Kendi cümlelerinle yaz, makaleden cümle kopyalama. "
       "Ne oldu, kim, ne zaman, nerede, önemli rakamlar ve açıklamalar (kimin söylediğini belirt), sonrasında ne olacak (makale söylüyorsa). "
       "Tarafsız dil, yorum ve tahmin yok, metinde olmayan bilgi ekleme. Haber bir iddiaysa bunu açıkça belirt. Sadece özeti yaz, başlık yazma. "
       "Yalnızca haberi anlat: metinde olmayan bir şeyden hiç söz etme; 'metinde bilgi yer almadı', 'makalede belirtilmedi', 'haberde açıklanmadı', "
       "'bu özet' gibi kendi notlarını ya da metin, makale, kaynak hakkında yorumlarını ASLA yazma.")

META = re.compile(r"(metin|makale|haber metni|haberde|kaynakta|özette|yazıda)[^.!?]{0,80}(yer alma|belirtil|açıklanma|bilgi (verilme|bulunma|yok)|değinilme|aktarılma)", re.I)

def clean_summary(s):
    """Gemini kendi notunu yazarsa o cümleyi çıkarır."""
    paras = []
    for para in re.split(r"\n+", s.strip()):
        sents = re.split(r"(?<=[.!?])\s+", para.strip())
        keep = [x for x in sents if x and not META.search(x)]
        if keep: paras.append(" ".join(keep))
    return "\n".join(paras)

def details():
    cache = load(DATA / "detail-cache.json", {})
    sections = day_items()
    if not sections:
        return 0
    done = 0
    for g, (cands, n) in choose(sections, cache).items():
        got = 0
        for it in cands:
            if got >= n:
                break
            try:
                text = article(it["url"])
            except Exception as e:
                print("Sayfa açılmadı:", it["url"][:80], str(e)[:60]); continue
            if len(text) < 300:
                continue
            s = ask(f"{SUM}\n\nBaşlık: {it['title']}\n\nMetin:\n{text}", tokens=700)
            if s:
                s = clean_summary(s)
                if len(s) < 150: continue
                cache[it["url"]] = s
                got += 1; done += 1
                save(DATA / "detail-cache.json", cache)
    return done

# ---------- 3) öne çıkanlar ----------
def highlights():
    sections = day_items()
    titles = [i["title"] for s in ("tr-siyaset", "tr-gundem", "tr-ekonomi", "kuzey-amerika", "avrupa", "ortadogu", "asya", "ekonomi", "besiktas")
              for i in sections.get(s, [])[:12]]
    if not titles:
        return False
    res = ask("Aşağıdaki bugünkü haber başlıklarından Türkiye'deki bir okur için en önemli 3 gelişmeyi seç. Her birini tek, kısa, tarafsız, "
              "eksiksiz bir Türkçe cümleyle yaz; başlıklarda olmayan bilgi ekleme. Aynı olayı iki kez yazma. "
              "Sadece JSON dizi döndür: [\"...\",\"...\",\"...\"]\n\n" + "\n".join("- " + t for t in titles), as_json=True, tokens=500)
    if isinstance(res, list) and res:
        save(DATA / f"highlights-{TODAY}.json", {"items": [str(x).strip() for x in res[:3]]})
        return True
    return False

def main(stage):
    global MODEL
    if not KEY:
        print("GEMINI_API_KEY bulunamadı; bugün yalnızca kısa özetler görünecek."); return
    stop = DATA / ".gemini-stop"
    if stage == "translate":
        stop.unlink(missing_ok=True)
    elif stop.exists():
        print("Ücretsiz sınır bu sabah doldu; uzun özet atlandı."); return
    try:
        MODEL = pick_model(); print("Model:", MODEL)
        if stage == "translate":
            print("Çevrilen:", translate())
        else:
            print("Uzun özet:", details())
            print("Öne çıkanlar:", "yazıldı" if highlights() else "yazılamadı")
    except Stop as e:
        print("Durduruldu:", e); stop.write_text("1")
    print("Gemini isteği:", USED)

if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "rest")
