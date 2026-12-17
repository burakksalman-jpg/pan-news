"""PAN news: build.py ve gemini.py'nin ortak ayarları."""
import json, pathlib, datetime as dt

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TZ = dt.timezone(dt.timedelta(hours=3))  # Türkiye

# Bir haberin bölümde gösterilmesi için gereken en düşük önem puanı (1-10)
MIN_SCORE = {"besiktas": 5}
DEFAULT_MIN = 7

SECTIONS = ["tr-gundem", "tr-siyaset", "tr-ekonomi", "tr-kultur", "kuzey-amerika", "guney-amerika", "avrupa", "ortadogu", "asya",
            "afrika", "endonezya", "ekonomi", "besiktas", "spor", "teknoloji", "yz", "kripto"]

def sec_of(v, s):
    """Haberin bölümü: Gemini içeriğe bakıp seçtiyse o, yoksa kaynağa göre olan."""
    x = (s or {}).get("s")
    return x if x in SECTIONS else v["sec"]

def wanted(sec, s):
    """Gemini'nin puanına göre haber bölümde gösterilsin mi?"""
    if not s or s.get("dup"):
        return False
    if sec == "endonezya" and s.get("bali"):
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
