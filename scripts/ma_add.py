#!/usr/bin/env python3
"""إدارة الدوري المغربي للهواة - الدرجة 10 (Sii-Football). التشغيل من أي مكان:
  python scripts/ma_add.py list
  python scripts/ma_add.py team "اسم الفريق" [--logo ملف_أو_رابط]
  python scripts/ma_add.py team-edit المعرف [--name ..] [--logo ..]
  python scripts/ma_add.py match "المضيف" "الضيف" 2026-12-08 [--time 16:30] [--round "الجولة 3"] [--venue ..]
  python scripts/ma_add.py result معرف_المباراة 2 1
  python scripts/ma_add.py match-edit معرف_المباراة [--date ..] [--time ..] [--round ..] [--venue ..] [--status scheduled|played|postponed]
  python scripts/ma_add.py post "العنوان" "النص" [--image ملف_أو_رابط ...] [--video رابط] [--match معرف]
  python scripts/ma_add.py delete team|match|post المعرف
أضف --no-push لحفظ التعديل محلياً دون دفعه."""
import argparse, json, os, re, shutil, subprocess, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = "morocco-amateur-d10.json"
DIRS = [os.path.join(ROOT, "api", "manual"), os.path.join(ROOT, "docs", "api", "manual")]
BASE = "https://siiberram.github.io/Sii-Football/"
LOGO_DIR = os.path.join(ROOT, "docs", "assets", "logos", "morocco-amateur-d10")
MEDIA_DIR = os.path.join(ROOT, "docs", "assets", "media", "morocco-amateur-d10")


def slug(s):
    s = re.sub(r"\s+", "-", str(s).strip().lower())
    s = re.sub(r"[^\w\-]+", "", s, flags=re.U).strip("-_")
    return s or "x"


def load():
    with open(os.path.join(DIRS[1], FILE), encoding="utf-8") as f:
        d = json.load(f)
    d.setdefault("teams", []); d.setdefault("matches", []); d.setdefault("posts", [])
    return d


def save(d):
    d["updated_at"] = date.today().isoformat()
    for p in DIRS:
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, FILE), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)


def find_team(d, key):
    k = str(key).strip().lower()
    for t in d["teams"]:
        if k in (t["id"].lower(), str(t.get("name", "")).lower(), str(t.get("name_ar", "")).lower()):
            return t
    sys.exit("فريق غير موجود: %s (أضفه أولاً بأمر team)" % key)


def asset(src, folder, name):
    """رابط جاهز، أو نسخ ملف محلي إلى docs/assets وإرجاع رابطه العام."""
    if str(src).startswith(("http://", "https://")):
        return src
    if not os.path.isfile(src):
        sys.exit("ملف غير موجود: %s" % src)
    os.makedirs(folder, exist_ok=True)
    ext = os.path.splitext(src)[1].lower() or ".bin"
    out = slug(name) + ext
    shutil.copyfile(src, os.path.join(folder, out))
    return BASE + os.path.relpath(os.path.join(folder, out), os.path.join(ROOT, "docs")).replace(os.sep, "/")


def match_by_id(d, mid):
    for m in d["matches"]:
        if m["match_id"] == mid:
            return m
    sys.exit("مباراة غير موجودة: %s" % mid)


def push(msg):
    def g(*a):
        return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True)
    g("add", "api/manual", "docs/api/manual", "docs/assets")
    r = g("commit", "-qm", msg)
    if r.returncode:
        print("لا تغييرات للدفع."); return
    r = g("pull", "--rebase", "--autostash", "-q")
    if r.returncode:
        sys.exit("فشل pull: " + r.stderr.strip())
    r = g("push", "-q")
    print("تم الدفع." if r.returncode == 0 else "فشل الدفع: " + r.stderr.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-push", action="store_true")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("list")
    p = sp.add_parser("team"); p.add_argument("name"); p.add_argument("--logo"); p.add_argument("--id")
    p = sp.add_parser("team-edit"); p.add_argument("team"); p.add_argument("--name"); p.add_argument("--logo")
    p = sp.add_parser("match"); p.add_argument("home"); p.add_argument("away"); p.add_argument("date")
    p.add_argument("--time"); p.add_argument("--round"); p.add_argument("--venue")
    p = sp.add_parser("result"); p.add_argument("match_id"); p.add_argument("hg", type=int); p.add_argument("ag", type=int)
    p = sp.add_parser("match-edit"); p.add_argument("match_id")
    for o in ("date", "time", "round", "venue", "status"):
        p.add_argument("--" + o)
    p = sp.add_parser("post"); p.add_argument("title"); p.add_argument("text")
    p.add_argument("--image", action="append", default=[]); p.add_argument("--video"); p.add_argument("--match")
    p = sp.add_parser("delete"); p.add_argument("kind", choices=["team", "match", "post"]); p.add_argument("id")
    a = ap.parse_args()
    d = load()
    msg = None

    if a.cmd == "list":
        print("الفرق:")
        for t in d["teams"]:
            print("  %s | %s | شعار: %s" % (t["id"], t["name"], "نعم" if t.get("logo") else "لا"))
        print("المباريات:")
        for m in d["matches"]:
            sc = "%s-%s" % (m["home_score"], m["away_score"]) if m.get("home_score") is not None else "—"
            print("  %s | %s %s | %s %s %s | %s" % (m["match_id"], m["date"], m.get("time") or "", m["home_team"], sc, m["away_team"], m["status"]))
        print("المنشورات:")
        for x in d["posts"]:
            print("  %s | %s | %s" % (x["id"], x["date"], x["title"]))
        return

    if a.cmd == "team":
        tid = a.id or slug(a.name)
        if any(t["id"] == tid for t in d["teams"]):
            sys.exit("الفريق موجود: " + tid)
        t = {"id": tid, "name": a.name, "name_ar": a.name, "logo": asset(a.logo, LOGO_DIR, tid) if a.logo else None, "logo_source": "owner-permission" if a.logo else None}
        d["teams"].append(t); msg = "manual D10: add team " + tid
    elif a.cmd == "team-edit":
        t = find_team(d, a.team)
        if a.name:
            t["name"] = t["name_ar"] = a.name
        if a.logo:
            t["logo"] = asset(a.logo, LOGO_DIR, t["id"])
        for m in d["matches"]:  # تحديث الأسماء داخل المباريات
            if m["home_team_id"] == t["id"]: m["home_team"] = t["name"]
            if m["away_team_id"] == t["id"]: m["away_team"] = t["name"]
        msg = "manual D10: edit team " + t["id"]
    elif a.cmd == "match":
        h, w = find_team(d, a.home), find_team(d, a.away)
        mid = "ma-a10-%s-%s-%s" % (a.date, slug(h["id"]), slug(w["id"]))
        if any(m["match_id"] == mid for m in d["matches"]):
            sys.exit("المباراة موجودة: " + mid)
        d["matches"].append({"match_id": mid, "round": a.round, "league_id": d["league"]["id"], "date": a.date,
                             "time": a.time, "home_team": h["name"], "away_team": w["name"],
                             "home_team_id": h["id"], "away_team_id": w["id"], "home_score": None,
                             "away_score": None, "status": "scheduled", "venue": a.venue})
        msg = "manual D10: add match " + mid
        print("معرف المباراة:", mid)
    elif a.cmd == "result":
        m = match_by_id(d, a.match_id)
        m["home_score"], m["away_score"], m["status"] = a.hg, a.ag, "played"
        msg = "manual D10: result " + a.match_id
    elif a.cmd == "match-edit":
        m = match_by_id(d, a.match_id)
        for o in ("date", "time", "round", "venue", "status"):
            v = getattr(a, o)
            if v is not None: m[o] = v
        msg = "manual D10: edit match " + a.match_id
    elif a.cmd == "post":
        pid = "p%d-%s" % (len(d["posts"]) + 1, date.today().isoformat())
        imgs = [asset(s, MEDIA_DIR, "%s-%d" % (pid, i + 1)) for i, s in enumerate(a.image)]
        d["posts"].append({"id": pid, "date": date.today().isoformat(), "title": a.title, "text": a.text,
                           "images": imgs, "video_url": a.video, "match_id": a.match})
        msg = "manual D10: add post " + pid
    elif a.cmd == "delete":
        key = {"team": "teams", "match": "matches", "post": "posts"}[a.kind]
        idk = "match_id" if a.kind == "match" else "id"
        before = len(d[key]); d[key] = [x for x in d[key] if x[idk] != a.id]
        if len(d[key]) == before: sys.exit("غير موجود: " + a.id)
        msg = "manual D10: delete %s %s" % (a.kind, a.id)

    save(d)
    print("تم الحفظ.")
    if not a.no_push:
        push(msg)


main()
