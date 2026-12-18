"""PAN news: Google Gemini (ücretsiz katman) ile haber işleri. Claude kullanmaz.
Günde 4 kez (09:00, 13:00, 18:00, 23:30):
  1) Yeni haberlere önem puanı verir, aynı olayı anlatanları işaretler (gruplar halinde).
  2) Önemli haberlerin sayfasını açıp 3-5 cümlelik Türkçe özet yazar (5'erli gruplar halinde).
  3) Sabah ve akşam "Günün Özeti"ni yazar.
Ücretsiz sınır dolarsa ya da bir hata olursa durur; site o ana kadar hazır olanlarla çalışır."""
import json, os, re, html, sys, time, urllib.request, urllib.error, urllib.parse, datetime as dt
from html.parser import HTMLParser
from common import DATA, TZ, wanted as _wanted, load, save, detail_of, sec_of, SECTIONS, is_bali, interest_only, INTEREST_CAP, BLOCKED

def want(v, s):
    sec = sec_of(v, s)
    return _wanted(sec, s, sec == "endonezya" and is_bali(v))

NOW = dt.datetime.now(TZ)
TODAY = NOW.date().isoformat()
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
API = "https://generativelanguage.googleapis.com/v1beta"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PREFER = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-flash-lite-latest"]
GAP = 6                                          # istekler arası bekleme (saniye)
MAX_SUM = int(os.environ.get("MAX_SUM", "240"))   # bir çalışmada en fazla yazılacak özet
SCORE_BATCH, SUM_BATCH = 80, 8

SEC_NAME = {"tr-gundem": "Türkiye gündem", "tr-siyaset": "Türkiye siyaset", "tr-ekonomi": "Türkiye ekonomi", "tr-kultur": "Türkiye kültür",
            "kuzey-amerika": "Kuzey Amerika", "guney-amerika": "Güney Amerika", "avrupa": "Avrupa", "ortadogu": "Orta Doğu", "asya": "Asya",
            "afrika": "Afrika", "endonezya": "Endonezya", "ekonomi": "Dünya ekonomi", "besiktas": "Beşiktaş", "spor": "Spor",
            "teknoloji": "Teknoloji", "yz": "Yapay zekâ", "kripto": "Kripto"}
DIGEST_GROUPS = [("Gündem", ["tr-gundem"]), ("Siyaset", ["tr-siyaset"]), ("Türkiye ekonomisi", ["tr-ekonomi"]),
                 ("Dünya ekonomisi", ["ekonomi"]),
                 ("Dünya", ["kuzey-amerika", "guney-amerika", "avrupa", "ortadogu", "asya", "afrika", "endonezya"]),
                 ("Yapay zekâ", ["yz"]), ("Teknoloji", ["teknoloji"]), ("Spor", ["spor"]), ("Beşiktaş", ["besiktas"]),
                 ("Kültür ve sanat", ["tr-kultur"]), ("Kripto", ["kripto"])]

class Stop(Exception):
    """Ücretsiz sınır doldu ya da anahtar çalışmıyor: bu çalışmada dur."""

# ---------- Gemini ----------
def http(url, body=None, timeout=120):
    h = {"User-Agent": UA, "x-goog-api-key": KEY}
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
    raise Stop("Uygun ücretsiz model bulunamadı.")

MODEL, USED = None, 0

def count_use():
    global USED
    USED += 1
    u = load(DATA / "gemini-usage.json", {})
    u[TODAY] = u.get(TODAY, 0) + 1
    save(DATA / "gemini-usage.json", {k: v for k, v in sorted(u.items())[-14:]})

def ask(prompt, tokens=2000, timeout=120):
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": tokens, "responseMimeType": "application/json"}}
    out = None
    for attempt in range(4):  # yoğunlukta (503) ya da dakikalık sınırda (429) bekleyip yeniden dene
        time.sleep(GAP if attempt == 0 else 30 * attempt)
        try:
            out = http(f"{API}/models/{MODEL}:generateContent", body, timeout)
            break
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            print(f"Gemini HTTP {e.code} (deneme {attempt + 1}): {msg[:120]}")
            if e.code in (401, 403) or (e.code == 429 and "per day" in msg.lower().replace("perday", "per day")):
                raise Stop(f"Gemini HTTP {e.code}")
            if e.code not in (429, 500, 502, 503, 504):
                return None
            if e.code == 429 and attempt >= 1:
                raise Stop("Ücretsiz sınır doldu.")
        except Exception as e:
            print("Gemini bağlantı:", str(e)[:100])
    if out is None:
        return None
    count_use()
    try:
        text = "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"]).strip()
        text = re.sub(r"^```(?:json)?|```$", "", text).strip()
        return json.loads(text)
    except Exception:
        print("Gemini cevabı okunamadı.")
        return None

# ---------- 1) önem puanı ve tekrar ----------
SCORE_V = 6
SCORE_RULES = (
    "Türkiye'de yaşayan bir okur için haber sitesi hazırlıyorsun. Ölçün şu: 'Bu haber, Özet Geç gibi günün en önemli haberlerini veren "
    "bir günlük özette yer alır mı?' Her yeni haber (N kodlu) için 1-10 arası puan ver.\n"
    "7-10 (gösterilir): günlük özette kesinlikle yer alacak haber: ülkeyi ya da dünyayı etkileyen siyasi gelişme, yasa ve yargı kararı, "
    "önemli dava ve gözaltı, ekonomi verisi ve faiz/kur/zam kararı, büyük afet ve çok can kaybı olan kaza, savaş ve önemli dış politika, "
    "büyük şirket ve teknoloji gelişmesi, büyük kulüplerin önemli maç sonuçları ve transferleri.\n"
    "1-4 (gösterilmez): protokol ziyaretleri, büyükelçi ve heyet kabulleri, nezaket ziyaretleri, hakem atamaları, toplantı ve tören haberleri, "
    "milletvekili ya da parti yöneticilerinin sıradan açıklamaları ve eleştirileri, sendika ve dernek açıklamaları, sıradan resmi duyurular ve niyet açıklamaları, "
    "yerel küçük olaylar (tek ilçe kazası, küçük yangın, sıradan asayiş), magazin, tarif, maç yayın saati, küçük maç skorları, antrenman haberleri, "
    "reklam ve şirket tanıtımı, 'bilinmesi gerekenler' türü içerikler. Emin değilsen 5 ver (gösterilmez).\n"
    "Spor: sadece büyük haberler 7+ (büyük kulüplerin önemli maç sonuçları, büyük turnuvalar, milli takım, büyük transferler, dünya sporunda çok büyük olaylar); "
    "sıradan maç önü haberleri, oyuncu demeçleri, küçük kulüpler, alt ligler, kadro tahminleri 1-4.\n"
    "Beşiktaş: maç sonucu, transfer, sakatlık, teknik direktör ve yönetim kararı gibi gerçek gelişmeler 6 ve üzeri; hakem, yayın, antrenman 1-3.\n"
    "Yapay zekâ (yz): okurun en sevdiği konu. OpenAI/ChatGPT, Anthropic/Claude, Google/Gemini, Meta, xAI/Grok, Mistral, DeepSeek, Apple, Microsoft ve benzerlerinin "
    "yeni model ve sürümleri, yeni özellikleri, fiyat ve kullanım değişiklikleri, önemli araştırmalar, şirket ve sektör gelişmeleri, yapay zekâ düzenlemeleri 7+. "
    "Rehber, 'en iyi 10 araç' listeleri, tanıtım ve reklam yazıları 1-3.\n"
    "Kripto: sadece piyasayı ya da düzenlemeyi derinden etkileyen çok büyük gelişmeler 8+; fiyat yorumları, coin tanıtımları, tahminler 1-3.\n"
    "Kültür ve sanat (tr-kultur): ölçü daha geniş. Önemli sergi, bienal, festival, konser, tiyatro-opera-bale prömiyeri, film ve müzik ödülleri, "
    "önemli sanatçı haberleri (ölüm, yeni albüm, dünya turnesi, İstanbul konseri) 6 ve üzeri. Okurun özel ilgisi: rock, metal, klasik ve elektronik müzik; "
    "Zorlu PSM, İKSV festivalleri (Caz, Film, Müzik, Tiyatro), İstanbul Bienali, Contemporary Istanbul gibi büyük sanat etkinlikleri. Bunlarla ilgili kayda değer "
    "haberlere +1 ver. Küçük, yerel ve sıradan etkinlik duyuruları, bilet satış ve tanıtım yazıları, klip ve tekli duyuruları, küçük grupların haberleri, "
    "kısa film önerileri, dizi ve magazin 1-3.\n"
    "İlginçlik (i): her haber için ayrıca 1-10 arası 'merak uyandırma' puanı ver. Önemli olmasa da insanların 'aa, bak şuna' diyeceği, sohbette anlatılacak "
    "iyi ya da kötü ilginç haberler 8+ (örnek: 'Türkiye'de en çok sipariş edilen yemek lahmacun oldu', ilginç bir araştırma sonucu, sıra dışı bir rekor, "
    "beklenmedik bir olay). Tarif, magazin, ünlü hayatı, maç yayın saati, reklam ve sıradan duyuru ilginç DEĞİLDİR (1-3).\n"
    "Endonezya: aynı ölçü geçerli (ülke çapında önemli ya da günlük özete girecek kadar ilgi çekici olanlar 7+).\n"
    "Bölüm (s): haberin İÇERİĞİNE bakarak, olay hangi ülkede/bölgede geçiyorsa ona göre şu kodlardan birini seç (yayınlandığı kaynak önemli değil; "
    "örneğin bir Endonezya gazetesindeki ABD haberi kuzey-amerika olur): "
    "tr-gundem (Türkiye genel), tr-siyaset (Türkiye siyaset ve yargı), tr-ekonomi (Türkiye ekonomisi), tr-kultur (kültür, sanat, müzik, sinema, etkinlik; Türkiye ve dünya), "
    "kuzey-amerika, guney-amerika, avrupa (Rusya-Ukrayna dahil), ortadogu (İran dahil), asya (Avustralya dahil), afrika, endonezya (Endonezya ve Bali), "
    "ekonomi (dünya ekonomisi ve piyasalar), besiktas, spor, teknoloji, yz (yapay zekâ), kripto.\n"
    "Tekrar: yeni haber, listedeki önceki bir haberle (K kodlu ya da kendinden önceki N kodlu) AYNI GELİŞMEYİ anlatıyorsa (farklı kaynak, farklı dil olsa bile) "
    "dup alanına o kodu yaz. Aynı konuda YENİ bir gelişme (yeni karar, yeni açıklama, sonuç, yeni olay) tekrar değildir; dup null olur.\n"
    "Sadece JSON dizi döndür, her N için bir öğe: [{\"n\":0,\"p\":7,\"i\":3,\"s\":\"tr-siyaset\",\"dup\":null}]")

def score(pool, scores):
    days = {v.get("day") for v in pool.values()}  # havuzda yalnızca son 3 gün var
    # Türkçe haberler yeni ölçüyle yeniden puanlanır; yabancı haberlerin önceki (4.) puanı geçerli kalır
    def need(k, v):
        sc = scores.get(k, {}); ver = sc.get("v")
        if ver == SCORE_V:
            return False
        if sc.get("s") == "tr-kultur":
            return True  # kültür haberleri en son kültür ölçüsüyle puanlanır
        return not (ver == 5 or (ver == 4 and v.get("lang") == "en"))
    new = [k for k, v in pool.items() if need(k, v)]
    new.sort(key=lambda k: pool[k]["ts"])
    done = 0
    for i in range(0, len(new), SCORE_BATCH):
        part = new[i:i + SCORE_BATCH]
        kept = [k for k, v in pool.items() if v.get("day") in days and scores.get(k, {}).get("v") == SCORE_V and want(v, scores.get(k))]
        kept.sort(key=lambda k: -scores[k].get("p", 0))
        kept = kept[:150]
        lines = ["Daha önce seçilmiş haberler:"] + [f"K{j}: {pool[k]['title']}" for j, k in enumerate(kept)]
        lines += ["", "Yeni haberler:"] + [f"N{j}: {pool[k]['title']}"
                                          + (f" — {pool[k]['summary'][:140]}" if pool[k].get("summary") else "") for j, k in enumerate(part)]
        res = ask(SCORE_RULES + "\n\n" + "\n".join(lines), tokens=4000)
        if not isinstance(res, list):
            continue
        got = {}
        for r in res:
            try:
                got[int(r["n"])] = r
            except Exception:
                pass
        if len(got) < len(part) * 0.8:
            print("Puan cevabı eksik geldi, bu grup sonraya kaldı."); continue
        for j, k in enumerate(part):
            r = got.get(j, {})
            dup, d = r.get("dup"), None
            if isinstance(dup, str) and dup[1:].isdigit():
                n = int(dup[1:])
                if dup[0] in "Kk" and n < len(kept):
                    d = kept[n]
                elif dup[0] in "Nn" and n < j:
                    d = part[n]
            try:
                p = max(1, min(10, int(r.get("p", 1))))
            except Exception:
                p = 1
            s = r.get("s") if r.get("s") in SECTIONS else pool[k]["sec"]
            try:
                i = max(1, min(10, int(r.get("i", 1))))
            except Exception:
                i = 1
            scores[k] = {"p": p, "i": i, "dup": d, "s": s, "v": SCORE_V}
            done += 1
        save(DATA / "score-cache.json", scores)
    return done

# ---------- 2) tam özetler ----------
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

def real_url(v):
    if "news.google.com" not in v["url"]:
        return v["url"]
    if v.get("real"):
        return v["real"]
    try:
        from googlenewsdecoder import gnewsdecoder
        r = gnewsdecoder(v["url"], interval=1)
        if r.get("success") and r.get("decoded_url"):
            v["real"] = r["decoded_url"]
            return v["real"]
    except Exception as e:
        print("Google bağlantısı çözülemedi:", str(e)[:60])
    return None

def article(url):
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*~")  # Türkçe karakterli adresler
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr,en"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read(1_500_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    p = Text(); p.feed(raw)
    seen, out = set(), []
    for t in p.ps:
        if t not in seen: seen.add(t); out.append(html.unescape(t))
    text = "\n".join(out)
    if len(text) < 600:  # bazı siteler metni sayfanın içindeki makale bilgisinde verir
        for m in re.finditer(r'"articleBody"\s*:\s*"((?:[^"\\]|\\.){300,})"', raw):
            try:
                body = json.loads('"' + m.group(1) + '"')
            except Exception:
                continue
            body = re.sub(r"<[^>]+>", " ", html.unescape(body))
            body = re.sub(r"\s+", " ", body).strip()
            if len(body) > len(text):
                text = body
    return text[:4500]

SUM_RULES = ("Aşağıda haber makaleleri var. Her biri için, okuyan kişi kaynağa hiç gitmeden olayın tamamını anlayacak şekilde 3-5 cümlelik Türkçe özet yaz. "
             "Ne oldu, kim, ne zaman, nerede, önemli rakamlar ve kararlar, kimin ne söylediği, sonrasında ne olacak (metin söylüyorsa). "
             "Kişi adlarını, unvanları, parti ve kurum adlarını SADECE metinde yazdığı gibi kullan, bildiğinden ekleme. Kendi cümlelerinle yaz, metinden cümle kopyalama, tarafsız ol, yorum ve tahmin ekleme, metinde olmayan bilgi ekleme; haber bir iddiaysa bunu belirt. "
             "Yalnızca haberi anlat: 'metinde bilgi yok', 'makalede belirtilmedi' gibi kendi notlarını ASLA yazma. "
             "Yabancı dildeki (İngilizce, Endonezce vb.) haberler için kısa, doğal bir Türkçe başlık da yaz (en fazla 14 kelime). Başlık ve özet TAMAMEN Türkçe olmalı; orijinal dilden kelime bırakma, başlığı kısaltıp aynen kopyalama. Marka, restoran, şirket, kişi ve yer adlarını çevirme, anlamını değiştirme (örnek: 'nüde Bali' bir restoranın adıdır, 'çıplak' diye çevrilmez). Türkçe haberlerde title boş kalsın. "
             "Metin bir reklam ya da tanıtım yazısıysa (sponsorlu içerik, bir işletmenin övgüsü) summary boş kalsın. "
             "Kişi, unvan ve parti adlarını metinde nasıl yazıyorsa aynen yaz; kısaltma açma, tahmin etme (YENİ Parti ile Yeniden Refah Partisi ayrı partilerdir); metinde kişinin partisi yazmıyorsa parti yazma. "
             "Metin bir haberi anlatmıyorsa (reklam, liste, boş sayfa) ya da 3 cümlelik özet çıkaracak kadar bilgi yoksa summary boş kalsın. "
             "Sadece JSON dizi döndür: [{\"n\":0,\"title\":\"\",\"summary\":\"...\"}]")

META = re.compile(r"(metin|makale|haberde|kaynakta|özette|yazıda)[^.!?]{0,80}(yer alma|belirtil|açıklanma|bilgi (verilme|bulunma|yok)|değinilme|aktarılma)", re.I)

FOREIGN = re.compile(r"(?<![a-zçğıöşü'’])(yang|dan|hingga|usut|untuk|dengan|dari|akan|oleh|kejahatan|keuangan|korupsi|kereta|proyek|pekerja|polisi|warga|the|and|of|with|for|from|says|after)(?![a-zçğıöşü])")

INDO = re.compile(r"(?<![a-zçğıöşü'’])(yang|dan|hingga|usut|untuk|dengan|dari|akan|oleh|kejahatan|keuangan|korupsi|kereta|proyek|pekerja|warga|tersebut|adalah)(?![a-zçğıöşü])")

def foreign(title, orig):
    """Başlık çevrilmemiş mi? Yabancı kelime taşıyor ya da orijinal başlığın kelimelerini büyük ölçüde tekrar ediyorsa evet."""
    t = title.lower()
    turkce = bool(re.search(r"[çğıöşüİ]", title) or re.search(r"(?<![a-zçğıöşü])(yeni|ile|için|bir|ve|oldu|etti|açıkladı|yayınladı|duyurdu|olarak|sonra|kadar|gibi)(?![a-zçğıöşü])", t))
    if turkce:
        return False
    if len(FOREIGN.findall(t)) >= 1:
        return True
    if len(FOREIGN.findall(t)) >= 2:
        return True
    tw = [w for w in re.findall(r"[a-zçğıöşüâî]{4,}", t)]
    ow = set(re.findall(r"[a-zçğıöşüâî]{4,}", orig.lower()))
    return bool(tw) and sum(w in ow for w in tw) / len(tw) >= 0.5

def tidy(s):
    sents = [x for x in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", s.strip())) if x and not META.search(x)]
    return " ".join(sents), len(sents)

def matches(orig, text):
    """Çevrilen başlık özetle aynı haberi mi anlatıyor? Başlıktaki uzun kelimelerden biri özette geçmeli."""
    low = lambda s: s.replace("İ", "i").replace("I", "ı").lower()
    words = [w for w in re.findall(r"[\wçğıöşüâî'-]+", low(orig)) if len(w) >= 5]
    tl = low(text)
    return not words or any(w[:6] in tl for w in words)

SHORT = {"CNBC-e"}

def summaries(pool, scores, details):
    fails = load(DATA / "detail-fail.json", {})
    todo = [k for k, v in pool.items() if want(v, scores.get(k)) and not detail_of(details.get(k)).get("text") and fails.get(k, 0) < 2]
    fun = {}
    for k in [k for k in todo if interest_only(sec_of(pool[k], scores[k]), scores[k])]:
        fun.setdefault((pool[k]["day"], sec_of(pool[k], scores[k])), []).append(k)
    drop = set()
    for ks in fun.values():  # ilginç haberlerden gün ve bölüm başına sadece en ilginç 5'inin özeti yazılır
        ks.sort(key=lambda k: -scores[k].get("i", 0))
        drop.update(ks[INTEREST_CAP:])
    todo = [k for k in todo if k not in drop]
    # Sayfası robota kapalı kaynaklar (CNBC-e): özet yerine kaynağın kendi kısa açıklaması kullanılır, Gemini'ye gitmez
    for k in [k for k in todo if pool[k].get("source") in SHORT]:
        s = pool[k].get("summary", "").strip()
        if len(s) >= 120:
            details[k] = {"text": s}
        else:
            fails[k] = 9
    todo = [k for k in todo if pool[k].get("source") not in SHORT]
    todo.sort(key=lambda k: (pool[k]["day"] == TODAY, scores[k].get("p", 0), pool[k]["ts"]), reverse=True)
    todo = todo[:MAX_SUM]
    done = 0

    def flush(batch):
        nonlocal done
        if not batch:
            return
        body = "\n\n".join(f"### n={j} ({'yabancı dil' if pool[k]['lang'] == 'en' else 'Türkçe'})\nBaşlık: {pool[k]['title']}\nMetin:\n{text}"
                           for j, (k, text) in enumerate(batch))
        res = ask(SUM_RULES + "\n\n" + body, tokens=6500)
        got = {}
        for r in res if isinstance(res, list) else []:
            try:
                got[int(r["n"])] = r
            except Exception:
                pass
        for j, (k, _) in enumerate(batch):
            r = got.get(j, {})
            text, n = tidy(str(r.get("summary", "")))
            title = str(r.get("title", "")).strip()
            orig = pool[k]["title"]
            if pool[k]["lang"] == "en" and title and (title.lower()[:25] == orig.lower()[:25] or foreign(title, orig)):
                title = ""  # başlık çevrilmemiş
            if len(INDO.findall(text.lower())) >= 3:
                text = ""  # özet de çevrilmemiş
            if n >= 3 and len(text) >= 180 and (pool[k]["lang"] != "en" or title) and (not title or matches(title, text)):
                details[k] = {"text": text, **({"title": title} if pool[k]["lang"] == "en" else {})}
                done += 1
            else:
                fails[k] = fails.get(k, 0) + 1
        save(DATA / "detail-cache.json", details)
        save(DATA / "detail-fail.json", fails)

    batch = []
    for k in todo:
        v = pool[k]
        u, text = real_url(v), ""
        if u and re.search(r"/(adv|sponsored|advertorial|partner-content)/", u, re.I):
            fails[k] = 9; continue  # reklam / tanıtım yazısı
        if u and BLOCKED.search(u):
            fails[k] = 9; continue  # Google Haberler üzerinden hükümet yanlısı kaynak geldiyse kullanılmaz
        if u:
            try:
                text = article(u)
            except Exception as e:
                print("Sayfa açılmadı:", u[:70], str(e)[:40])
        if len(text) < 400 and len(v.get("full", "")) >= 400:
            text = v["full"]  # sayfa açılmadı: kaynağın akışındaki tam metin
        if len(text) < 400 and len(v.get("summary", "")) >= 200:
            text = v["summary"]  # o da yoksa akıştaki kısa metin
        if len(text) < 200:
            fails[k] = fails.get(k, 0) + 2  # sayfa okunamıyor: bu haber gösterilmeyecek
            continue
        batch.append((k, text))
        if len(batch) == SUM_BATCH:
            flush(batch); batch = []
    flush(batch)
    save(DATA / "detail-cache.json", details)
    save(DATA / "pool.json", pool)
    save(DATA / "detail-fail.json", fails)
    return done

# ---------- 3) Günün Özeti ----------
DIGEST_RULES = (
    "Aşağıda Pan News'te yayınlanan haberler var; her satırın başında köşeli parantez içinde kimliği yazıyor (örnek: [h12]). "
    "Bunlardan 'Özet Geç' tarzında bir günün özeti hazırla: okuyan, Pan News'in neredeyse tamamını okumuş olsun. "
    "Listedeki HER haberi bir maddeye bağla; sadece aynı olayı anlatan haberleri tek maddede birleştir ve o maddeye hepsinin kimliğini yaz. Haber atlama. "
    "Her madde: ids = kimlikler, t = kısa başlık (en fazla 8 kelime), d = tek kısa açıklama cümlesi (en fazla 20 kelime). "
    "Açıklama sığ olmasın: kim, nerede, ne kadar, ne sonuç gibi asıl bilgiyi versin "
    "(örnek: t='Benzine zam', d='Benzinin litresine bu geceden itibaren 3 lira zam geldi; İstanbul'da litre 52 lira oldu.' / "
    "t='Suç örgütüne operasyon', d='İstanbul merkezli Daltonlar çetesine 12 ilde operasyon yapıldı, 39 kişi gözaltına alındı.'). "
    "Tarafsız ol, yorum ekleme, verilen metinde olmayan bilgi ekleme; kişi, unvan ve parti adlarını sadece metindeki gibi yaz. Parti adını metinde nasıl yazıyorsa aynen yaz; kısaltma açma, tahmin etme (YENİ Parti ile Yeniden Refah Partisi ayrı partilerdir); metinde kişinin partisi yazmıyorsa parti yazma. "
    "Sadece JSON döndür: {\"items\":[{\"ids\":[\"h1\"],\"t\":\"...\",\"d\":\"...\"}]}")

def digest(pool, scores, details, mode):
    if mode == "aksam":
        day = TODAY if NOW.hour >= 4 else (NOW.date() - dt.timedelta(days=1)).isoformat()
        start = dt.datetime.fromisoformat(day + "T00:00:00+03:00").timestamp()
        end = start + 86400
        label = "Günün tamamı"
    else:
        day = TODAY
        start = NOW.timestamp() - 86400
        end = NOW.timestamp() + 60
        label = "Son 24 saat"
    group_of = {s: g for g, secs in DIGEST_GROUPS for s in secs}
    cand = [k for k, v in pool.items() if start <= v["ts"] < end and want(v, scores.get(k)) and detail_of(details.get(k)).get("text")]
    cand.sort(key=lambda k: (-scores[k]["p"], -pool[k]["ts"]))
    cand = cand[:550]
    if len(cand) < 5:
        print("Özet için yeterli haber yok."); return False
    order = [g for g, _ in DIGEST_GROUPS]
    gk = {k: group_of.get(sec_of(pool[k], scores.get(k))) for k in cand}
    cand = [k for k in cand if gk[k]]
    cand.sort(key=lambda k: (order.index(gk[k]), -scores[k]["p"], -pool[k]["ts"]))
    hid = {f"h{n}": k for n, k in enumerate(cand, 1)}
    lines = [f"[{h}] {detail_of(details[k]).get('title') or pool[k]['title']}: {detail_of(details[k])['text'][:280]}" for h, k in hid.items()]
    res = ask(DIGEST_RULES + "\n\n" + "\n".join(lines), tokens=60000, timeout=600)
    if not isinstance(res, dict) or not res.get("items"):
        print("Özet cevabı yarım geldi, daha kısa metinle yeniden deneniyor.")
        res = ask(DIGEST_RULES + "\n\n" + "\n".join(ln[:200] for ln in lines), tokens=60000, timeout=600)
    if not isinstance(res, dict) or not res.get("items"):
        return False
    groups, used = {g: [] for g in order}, set()
    for i in res["items"]:
        if not isinstance(i, dict):
            continue
        ids = [h for h in (i.get("ids") or []) if h in hid and h not in used]
        t, d = tidy(str(i.get("t", "")))[0], tidy(str(i.get("d", "")))[0]
        if not ids or not t:
            continue
        used.update(ids)
        groups[gk[hid[ids[0]]]].append({"t": t, "d": d})
    missed = [h for h in hid if h not in used]
    for h in missed:  # Gemini'nin atladığı haberler de özette olsun: kendi başlığı ve ilk cümlesiyle
        k = hid[h]; det = detail_of(details[k])
        first = re.split(r"(?<=[.!?])\s", det["text"].strip(), 1)[0][:200]
        groups[gk[k]].append({"t": det.get("title") or pool[k]["title"], "d": first})
    print(f"Gemini'nin atlayıp eklenen haber: {len(missed)}")
    secs = [{"title": g, "items": groups[g]} for g in order if groups[g]]
    out = {"date": day, "time": NOW.strftime("%H:%M"), "label": label, "at": NOW.isoformat(timespec="minutes"), "sections": secs}
    save(DATA / f"digest-{day}.json", out)
    print(f"Günün Özeti ({label}): {sum(len(s['items']) for s in secs)} madde")
    return True

def main(mode):
    global MODEL
    if not KEY:
        print("GEMINI_API_KEY bulunamadı; bu çalışmada yeni özet yazılmadı."); return
    pool = load(DATA / "pool.json", {})
    scores = load(DATA / "score-cache.json", {})
    details = load(DATA / "detail-cache.json", {})
    try:
        MODEL = pick_model(); print("Model:", MODEL)
        if mode != "ozet":
            print("Puanlanan haber:", score(pool, scores))
            print("Yazılan özet:", summaries(pool, scores, details))
        if mode in ("sabah", "aksam", "ozet"):
            digest(pool, scores, details, "sabah" if mode == "ozet" else mode)
    except Stop as e:
        print("Durduruldu:", e)
    print(f"Bu çalışmada Gemini isteği: {USED} · bugün toplam: {load(DATA / 'gemini-usage.json', {}).get(TODAY, 0)}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ara")
