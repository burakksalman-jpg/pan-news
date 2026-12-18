"""PAN news: build.py ve gemini.py'nin ortak ayarları."""
import json, re, pathlib, datetime as dt

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TZ = dt.timezone(dt.timedelta(hours=3))  # Türkiye

# Bir haberin bölümde gösterilmesi için gereken en düşük önem puanı (1-10)
MIN_SCORE = {"besiktas": 6, "kripto": 8, "tr-kultur": 6, "yz": 6}  # yapay zekâ: okurun en sevdiği konu
INTEREST = {"tr-gundem", "tr-kultur"}  # bu bölümlere ilginç ("tatlı") haberler de girer
INTEREST_MIN, INTEREST_CAP = 8, 5     # ilginçlik puanı en az 8, günde en fazla 5 tane
DEFAULT_MIN = 7

SECTIONS = ["tr-gundem", "tr-siyaset", "tr-ekonomi", "tr-kultur", "kuzey-amerika", "guney-amerika", "avrupa", "ortadogu", "asya",
            "afrika", "endonezya", "ekonomi", "besiktas", "spor", "teknoloji", "yz", "kripto"]

AI_RE = re.compile(r"(yapay zek|artificial intelligence|(?<![a-z])ai(?![a-z])|openai|chatgpt|claude|anthropic|amodei|altman|gemini|deepmind|llm|copilot|grok|mistral|deepseek)")

def sec_of(v, s):
    """Haberin bölümü: Gemini içeriğe bakıp seçtiyse o, yoksa kaynağa göre olan."""
    x = (s or {}).get("s")
    x = x if x in SECTIONS else v["sec"]
    if x == "teknoloji" and AI_RE.search(" " + v.get("title", "").lower() + " "):
        return "yz"  # yapay zekâ şirketleri ve ürünleri her zaman Yapay zekâ bölümüne
    return x

BALI = re.compile(r"(?<![0-9a-zçğıöşüâî])(bali|denpasar|ubud|kuta|canggu|seminyak|sanur|nusa dua|nusa penida|uluwatu|jimbaran|legian|gianyar|"
                  r"tabanan|buleleng|karangasem|klungkung|ngurah rai)(?![0-9a-zçğıöşüâî])")

def is_bali(v, extra=""):
    """Haberin başlığında ya da metninde Bali veya Bali'deki bir yer adı geçiyor mu?"""
    t = " ".join([v.get("title", ""), v.get("summary", ""), v.get("full", "")[:1500], extra])
    return bool(BALI.search(t.replace("İ", "i").replace("I", "ı").lower()))

def wanted(sec, s, bali=False):
    """Gemini'nin puanına göre haber bölümde gösterilsin mi?"""
    if not s or s.get("dup"):
        return False
    if sec == "endonezya" and bali:
        return True  # Bali haberleri hiç elenmez
    return s.get("p", 0) >= MIN_SCORE.get(sec, DEFAULT_MIN) or interest_only(sec, s)

def interest_only(sec, s):
    """Önemli değil ama ilginç, merak uyandıran haber mi? (sadece Gündem ve Kültür)"""
    return bool(s) and sec in INTEREST and s.get("p", 0) < MIN_SCORE.get(sec, DEFAULT_MIN) and s.get("i", 0) >= INTEREST_MIN

# Hükümet yanlısı kaynaklar: hiçbir yoldan (ör. Google Haberler) gelmesin. Liste KURALLAR.md'dedir.
BLOCKED = re.compile(r"(hurriyet|milliyet|posta\.com|fanatik|cnnturk|sabah\.com|takvim|ahaber|atv\.com|aspor|fotomac|yenisafak|turkiyegazetesi|"
                     r"iha\.com|aksam\.com|haberturk|ntv\.com|ntvspor|trthaber|trt\.net|aa\.com\.tr|yeniakit|star\.com\.tr)", re.I)

def load(p, d):
    try:
        return json.loads(p.read_text("utf-8"))
    except Exception:
        return d

def save(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), "utf-8")

def detail_of(v):
    """Özet kaydı eski düz yazı ya da yeni {title, text} olabilir."""
    if isinstance(v, str):
        return {"text": v}
    return v or {}
