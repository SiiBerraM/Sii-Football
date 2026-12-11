#!/usr/bin/env python3
"""استيراد دوريات العالم من openfootball (ملك عام CC0) بصيغة Football.TXT إلى api/openfootball-world.
يستنسخ المستودعات إلى ~/.ofdata (أول مرة) ثم يحلل أحدث موسم لكل دوري. لا يلمس أي ملف آخر.
التشغيل: python3 scripts/import_openfootball_world.py
"""
import json, os, re, shutil, subprocess, sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get("OFB_SRC") or os.path.expanduser("~/.ofdata")
SEASON_REPOS = {"england": "england", "espana": "spain", "austria": "austria", "deutschland": "germany"}  # مستودعات بتخطيط موسم/ملف
SKIP_TOP = {"england", "espana", "deutschland"}  # الدرجة الأولى موجودة في openfootball (الدوريات الكبرى)
SKIP_CODES = {"bundesliga2", "liga3", "de.1"}  # مكررة أو أقدم من ملفات de.2/de.3 الأحدث
REPOS = ["world", "south-america", "europe"] + list(SEASON_REPOS)
OUT = [os.path.join(ROOT, "docs", "api", "openfootball-world")]  # المجلد المنشور فقط (حجم كبير)
ATTR = {"source": "openfootball", "url": "https://github.com/openfootball", "license": "CC0 1.0 (public domain)",
        "note": "Fixtures/results from openfootball (Football.TXT); standings computed by Sii-Football."}
MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), start=1)}
DATE = re.compile(r"^\s*(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*[ ,]+)?(?:(\d{1,2})[ .]+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[ .]+(\d{1,2}))(?:[ ,]+(\d{4}))?\s*$")
SCORE = r"(\d+)\s*-\s*(\d+)(?:\s*\([^)]*\))?"
STYLE_A = re.compile(r"^\s*(?:(\d{1,2}[.:]\d{2})\s+)?(.+?)\s+v\s+(.+?)(?:\s+" + SCORE + r"(?:\s+[A-Za-z.]+)*)?\s*$")
STYLE_B = re.compile(r"^\s*(?:(\d{1,2}[.:]\d{2})\s+)?(.+?)\s{2,}" + SCORE + r"(?:\s+[A-Za-z.]+)*\s{2,}(.+?)\s*$")
STYLE_B0 = re.compile(r"^\s*(?:(\d{1,2}[.:]\d{2})\s+)?(.+?)\s{2,}(?:-|v)\s{2,}(.+?)\s*$")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "x"


def parse(path):
    title, rnd, cur, year, last_m = None, None, None, None, 0
    out, bad, in_goals = [], 0, False
    for raw in open(path, encoding="utf-8", errors="replace"):
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if in_goals:  # أسطر الهدافين المتعددة الأسطر: (..... حتى سطر ينتهي بـ )
            in_goals = not line.rstrip().endswith(")")
            continue
        if title is None and line.startswith("="):
            title = line.lstrip("= ").strip(); continue
        if line.lstrip()[:1] in ("▪", "»"):
            rnd = line.lstrip()[1:].strip(); continue
        if line.lstrip().startswith(("(", "[")) or line.lstrip().startswith("--"):
            in_goals = line.lstrip().startswith("(") and not line.rstrip().endswith(")")
            continue
        m = DATE.match(line)
        if m:
            wd = m.group(1); day = int(m.group(2) or m.group(5)); mon = MON[m.group(3) or m.group(4)]
            if m.group(6):
                year = int(m.group(6))
            elif year is not None:
                pick = None
                if wd:  # نختار السنة التي يطابق فيها اليوم الأسبوعي، الأقرب لآخر تاريخ
                    cands = []
                    for y in (year - 1, year, year + 1):
                        try:
                            dt = datetime(y, mon, day)
                        except ValueError:
                            continue
                        if dt.strftime("%a") == wd:
                            cands.append((abs((dt - datetime(year, last_m or mon, 15)).days), y))
                    if cands:
                        pick = min(cands)[1]
                if pick is None:
                    pick = year + 1 if last_m and mon < last_m - 6 else year
                year = pick
            last_m = mon
            if year:
                cur = "%04d-%02d-%02d" % (year, mon, day)
            continue
        mt = STYLE_A.match(line)
        if mt:
            t, h, a, hs, as_ = mt.group(1), mt.group(2), mt.group(3), mt.group(4), mt.group(5)
        else:
            mt = STYLE_B.match(line)
            if mt:
                t, h, hs, as_, a = mt.group(1), mt.group(2), mt.group(3), mt.group(4), mt.group(5)
            else:
                mt = STYLE_B0.match(line)
                if mt:
                    t, h, a = mt.group(1), mt.group(2), mt.group(3); hs = as_ = None
                else:
                    bad += 1; continue
        if not cur:
            bad += 1; continue
        if not h.strip() or not a.strip() or re.search(r"\d+'", h + " " + a):  # سطر هدافين وليس مباراة
            continue
        out.append({"round": rnd, "date": cur, "time": t.replace(".", ":") if t else None, "home_team": h.strip(),
                    "away_team": a.strip(), "hs": int(hs) if hs is not None else None, "as": int(as_) if as_ is not None else None})
    return title, out, bad


def collect():
    best = {}
    for repo in REPOS:
        base = os.path.join(SRC, repo)
        for dp, _, fs in os.walk(base):
            for f in fs:
                m = re.match(r"^(\d{4})(?:-(\d{2}))?_([a-z0-9.]+)\.txt$", f)
                if not m or f.lower().startswith("readme") or (repo in SEASON_REPOS and m.group(3) in SKIP_CODES):
                    continue
                key = (os.path.relpath(dp, base), m.group(3))
                if key not in best or int(m.group(1)) > best[key][0]:
                    best[key] = (int(m.group(1)), os.path.join(dp, f), f[:f.index("_")], repo)
    for repo, country in SEASON_REPOS.items():
        base = os.path.join(SRC, repo)
        if not os.path.isdir(base):
            continue
        for sd in sorted(os.listdir(base)):
            m = re.match(r"^(\d{4})-(\d{2})$", sd)
            if not m or not os.path.isdir(os.path.join(base, sd)):
                continue
            for f in sorted(os.listdir(os.path.join(base, sd))):
                n = re.match(r"^(\d)-([a-z0-9-]+)\.txt$", f)
                if not n or f.endswith("-full.txt") or n.group(2) in SKIP_CODES or (repo in SKIP_TOP and n.group(1) == "1"):
                    continue
                key = (country, n.group(2))
                if key not in best or int(m.group(1)) > best[key][0]:
                    best[key] = (int(m.group(1)), os.path.join(base, sd, f), sd, repo)
    return best


def main():
    os.makedirs(SRC, exist_ok=True)
    for repo in REPOS:
        d = os.path.join(SRC, repo)
        if os.path.isdir(os.path.join(d, ".git")):
            subprocess.run(["git", "-C", d, "pull", "-q", "--ff-only"], check=False)
        else:
            subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/openfootball/%s.git" % repo, d], check=True)
    best = collect()
    leagues, files, stats = [], {}, {"bad": 0}
    for (rel, code), (_, path, season, repo) in sorted(best.items()):
        title, ms, bad = parse(path)
        stats["bad"] += bad if ms else 0
        if not ms:
            continue
        parts = [p for p in rel.replace("\\", "/").split("/") if p and p != "."]
        lid = "ofbw-" + slug("-".join(parts + [code]))
        is_league = bool(re.search(r"\d$", code)) or (repo in SEASON_REPOS and "cup" not in code)
        teams, table, matches = {}, {}, []
        for i, m in enumerate(ms, start=1):
            hid, aid = "%s-%s" % (lid, slug(m["home_team"])), "%s-%s" % (lid, slug(m["away_team"]))
            teams.setdefault(hid, {"id": hid, "name": m["home_team"], "league_id": lid, "logo": None, "logo_source": None})
            teams.setdefault(aid, {"id": aid, "name": m["away_team"], "league_id": lid, "logo": None, "logo_source": None})
            played = m["hs"] is not None
            matches.append({"match_id": "%s-%d" % (lid, i), "league_id": lid, "season": season, "round": m["round"], "date": m["date"],
                            "time": m["time"], "home_team": m["home_team"], "away_team": m["away_team"], "home_team_id": hid,
                            "away_team_id": aid, "home_score": m["hs"], "away_score": m["as"], "status": "played" if played else "scheduled"})
            if played and is_league:
                for tid, nm, gf, ga in ((hid, m["home_team"], m["hs"], m["as"]), (aid, m["away_team"], m["as"], m["hs"])):
                    r = table.setdefault(tid, {"team_id": tid, "team": nm, "played": 0, "won": 0, "drawn": 0, "lost": 0, "goals_for": 0, "goals_against": 0, "points": 0})
                    r["played"] += 1; r["goals_for"] += gf; r["goals_against"] += ga
                    if gf > ga: r["won"] += 1; r["points"] += 3
                    elif gf == ga: r["drawn"] += 1; r["points"] += 1
                    else: r["lost"] += 1
        rows = sorted(table.values(), key=lambda r: (-r["points"], -(r["goals_for"] - r["goals_against"]), -r["goals_for"], r["team"]))
        standings = [{"league_id": lid, "season": season, "rank": k, **r, "goal_diff": r["goals_for"] - r["goals_against"]} for k, r in enumerate(rows, start=1)]
        last = max(m["date"] for m in ms)
        region = parts[0] if repo == "world" and parts else ("europe" if repo in SEASON_REPOS else repo)
        country = parts[1] if repo == "world" and len(parts) > 1 else (parts[0] if parts else None)
        leagues.append({"id": lid, "name": title, "region": region, "country": country, "code": code, "season": season,
                        "type": "league" if is_league else "cup", "teams": len(teams), "matches": len(ms),
                        "played": sum(1 for m in matches if m["status"] == "played"), "last_match_date": last,
                        "stale": last < "2025-07-01", "url": "/api/openfootball-world/leagues/%s.json" % lid})
        files[lid] = {"league": leagues[-1], "teams": list(teams.values()), "matches": matches, "standings": standings}
    if not leagues:
        sys.exit("لا بيانات؛ لم يتغير شيء.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for base in OUT:
        shutil.rmtree(os.path.join(base, "leagues"), ignore_errors=True)
        os.makedirs(os.path.join(base, "leagues"), exist_ok=True)
        for lid, doc in files.items():
            with open(os.path.join(base, "leagues", lid + ".json"), "w", encoding="utf-8") as f:
                json.dump({**ATTR, "updated_at": now, **doc}, f, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(base, "leagues.json"), "w", encoding="utf-8") as f:
            json.dump({**ATTR, "updated_at": now, "count": len(leagues), "leagues": leagues}, f, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(base, "index.json"), "w", encoding="utf-8") as f:
            json.dump({**ATTR, "updated_at": now, "endpoints": {"leagues": "/api/openfootball-world/leagues.json", "league": "/api/openfootball-world/leagues/{id}.json"},
                       "counts": {"leagues": len(leagues), "matches": sum(l["matches"] for l in leagues)}}, f, ensure_ascii=False, indent=1)
    print("تم:", len(leagues), "دوري،", sum(l["matches"] for l in leagues), "مباراة، أسطر غير مفهومة:", stats["bad"])


main()
