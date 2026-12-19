"""Saat: GitHub'ın kendi zamanlayıcısı saatleri sık sık atladığı için işleri bu tetikler.
Yaklaşık 5,5 saat çalışır; saat başı haberleri toplatır, belirlenen saatlerde Gemini'yi çalıştırır,
kaçırılan saati hemen telafi eder, sonra kendini yeniden başlatır. Claude kullanılmaz."""
import json, os, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo

REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GITHUB_TOKEN"]
TZ = ZoneInfo("Europe/Istanbul")
SLOTS = [((8, 41), "sabah"), ((12, 41), "ara"), ((17, 41), "ara"), ((23, 6), "aksam")]
RUN_FOR = dt.timedelta(hours=5, minutes=30)

def api(method, path, body=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read()
        return json.loads(t) if t else {}

def last_run(wf):
    runs = api("GET", f"actions/workflows/{wf}/runs?per_page=1").get("workflow_runs", [])
    return dt.datetime.fromisoformat(runs[0]["created_at"].replace("Z", "+00:00")) if runs else None

def dispatch(wf, inputs=None):
    api("POST", f"actions/workflows/{wf}/dispatches", {"ref": "main", **({"inputs": inputs} if inputs else {})})
    print(dt.datetime.now(TZ).strftime("%H:%M"), "başlatıldı:", wf, inputs or "", flush=True)

def due_slot(now):
    best = None
    for back in (0, 1):
        day = (now - dt.timedelta(days=back)).date()
        for (h, m), mode in SLOTS:
            t = dt.datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)
            if t <= now and (best is None or t > best[0]):
                best = (t, mode)
    return best

def match_on(now):
    """Şu an oynanan (ya da yeni biten) bir Süper Lig maçı var mı?"""
    try:
        sl = json.load(open("data/superlig.json"))
    except Exception:
        return False
    t = now.timestamp()
    return any(m.get("ts") and not m.get("tbd") and m["ts"] - 300 <= t <= m["ts"] + 2.5 * 3600
               for ms in sl.get("rounds", {}).values() for m in ms)

start = dt.datetime.now(TZ)
wait = {"u": start, "g": start}
while dt.datetime.now(TZ) - start < RUN_FOR:
    now = dt.datetime.now(TZ)
    try:
        lu = last_run("update.yml")
        if (lu is None or now - lu > dt.timedelta(minutes=60)) and now >= wait["u"]:
            dispatch("update.yml"); wait["u"] = now + dt.timedelta(minutes=10)
        slot, mode = due_slot(now)
        lg = last_run("gemini.yml")
        if (lg is None or lg < slot - dt.timedelta(minutes=15)) and now - slot < dt.timedelta(hours=4) and now >= wait["g"]:
            dispatch("gemini.yml", {"mode": mode}); wait["g"] = now + dt.timedelta(minutes=20)
        # Maç oynanıyorsa skorları 3 dakikada bir güncelle
        if match_on(now) and now >= wait.get("c", start):
            dispatch("canli.yml"); wait["c"] = now + dt.timedelta(minutes=3)
    except Exception as e:
        print("hata:", e, flush=True)
    time.sleep(60)
dispatch("saat.yml")
