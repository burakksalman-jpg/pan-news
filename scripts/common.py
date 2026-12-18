"""PAN news: build.py ve gemini.py'nin ortak ayarları."""
import json, re, pathlib, datetime as dt

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TZ = dt.timezone(dt.timedelta(hours=3))  # Türkiye

# Bir haberin bölümde gösterilmesi için gereken en düşük önem puanı (1-10)
MIN_SCORE = {"besiktas": 6, "kripto": 8}
DEFAULT_MIN = 7

SECTIONS = ["tr-gundem", "tr-siyaset", "tr-ekonomi", "tr-kultur", "kuzey-amerika", "guney-amerika", "avrupa", "ortadogu", "asya",
            "afrika", "endonezya", "ekonomi", "besiktas", "spor", "teknoloji", "yz", "kripto"]

def sec_of(v, s):
    """Haberin bölümü: Gemini içeriğe bakıp seçtiyse o, yoksa kaynağa göre olan."""
    x = (s or {}).get("s")
    return x if x in SECTIONS else v["sec"]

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
    return s.get("p", 0) >= MIN_SCORE.get(sec, DEFAULT_MIN)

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
