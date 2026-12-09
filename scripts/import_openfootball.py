#!/usr/bin/env python3
"""استيراد دوريات openfootball (ملك عام CC0) إلى api/openfootball مع ترتيب محسوب. لا يلمس أي ملف آخر.
التشغيل: python3 scripts/import_openfootball.py
"""
import json, os, re, sys, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/openfootball/football.json/master/"
LOCAL = os.environ.get("OFB_LOCAL")  # للاختبار دون شبكة
OUT = [os.path.join(ROOT, "api", "openfootball"), os.path.join(ROOT, "docs", "api", "openfootball")]
FILES = [("2026-27", f) for f in ("en.1", "en.2", "de.1", "es.1", "fr.1", "it.1", "nl.1", "pt.1")] + [("2026", "br.1")]
COUNTRY = {"en": "England", "de": "Germany", "es": "Spain", "fr": "France", "it": "Italy", "nl": "Netherlands",
           "pt": "Portugal", "br": "Brazil"}
ATTR = {"source": "openfootball", "url": "https://github.com/openfootball/football.json", "license": "CC0 1.0 (public domain)",
        "note": "Fixtures/results from openfootball; standings computed by Sii-Football."}


def fetch(season, code):
    if LOCAL:
        with open(os.path.join(LOCAL, season, code + ".json"), encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request("%s%s/%s.json" % (RAW, season, code), headers={"User-Agent": "Sii-Football/1.0"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "x"


def main():
    leagues, teams, matches, standings = [], {}, [], []
    for season, code in FILES:
        try:
            d = fetch(season, code)
        except Exception as exc:
            print("تخطي", season, code, str(exc)[:70]); continue
        lid = "ofb-" + code.replace(".", "-")
        leagues.append({"id": lid, "code": code, "name": d.get("name"), "season": season, "country": COUNTRY.get(code.split(".")[0]),
                        "sport": "football", "matches": len(d.get("matches") or [])})
        table = {}
        for i, m in enumerate(d.get("matches") or [], start=1):
            h, a = m.get("team1"), m.get("team2")
            if not h or not a:
                continue
            sc = m.get("score")
            ft = sc.get("ft") if isinstance(sc, dict) else None
            played = isinstance(ft, list) and len(ft) == 2
            unverified = isinstance(sc, list)  # صيغة غير موثوقة: لا نحسبها في الترتيب
            hid, aid = "%s-%s" % (lid, slug(h)), "%s-%s" % (lid, slug(a))
            teams.setdefault(hid, {"id": hid, "name": h, "league_id": lid, "country": COUNTRY.get(code.split(".")[0]), "logo": None, "logo_source": None})
            teams.setdefault(aid, {"id": aid, "name": a, "league_id": lid, "country": COUNTRY.get(code.split(".")[0]), "logo": None, "logo_source": None})
            matches.append({"match_id": "%s-%s-%d" % (lid, season, i), "league_id": lid, "season": season, "round": m.get("round"),
                            "date": m.get("date"), "time": m.get("time"), "home_team": h, "away_team": a,
                            "home_team_id": hid, "away_team_id": aid, "home_score": ft[0] if played else None,
                            "away_score": ft[1] if played else None, "status": "played" if played else ("unverified" if unverified else "scheduled")})
            if played:
                for tid, nm, gf, ga in ((hid, h, ft[0], ft[1]), (aid, a, ft[1], ft[0])):
                    r = table.setdefault(tid, {"team_id": tid, "team": nm, "played": 0, "won": 0, "drawn": 0, "lost": 0,
                                               "goals_for": 0, "goals_against": 0, "points": 0})
                    r["played"] += 1; r["goals_for"] += gf; r["goals_against"] += ga
                    if gf > ga: r["won"] += 1; r["points"] += 3
                    elif gf == ga: r["drawn"] += 1; r["points"] += 1
                    else: r["lost"] += 1
        rows = sorted(table.values(), key=lambda r: (-r["points"], -(r["goals_for"] - r["goals_against"]), -r["goals_for"], r["team"]))
        for rank, r in enumerate(rows, start=1):
            standings.append({"league_id": lid, "season": season, "rank": rank, **r, "goal_diff": r["goals_for"] - r["goals_against"]})
        print("دوري", lid, d.get("name"), len(d.get("matches") or []), "مباراة")
    if not leagues:
        sys.exit("لا بيانات؛ لم يتغير شيء.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    docs = {"leagues": leagues, "teams": list(teams.values()), "matches": matches, "standings": standings}
    for base in OUT:
        os.makedirs(base, exist_ok=True)
        for name, rows in docs.items():
            with open(os.path.join(base, name + ".json"), "w", encoding="utf-8") as f:
                json.dump({**ATTR, "updated_at": now, "count": len(rows), name: rows}, f, ensure_ascii=False)
        with open(os.path.join(base, "index.json"), "w", encoding="utf-8") as f:
            json.dump({**ATTR, "updated_at": now, "endpoints": {n: "/api/openfootball/%s.json" % n for n in docs},
                       "counts": {n: len(r) for n, r in docs.items()}}, f, ensure_ascii=False, indent=1)
    print("تم:", {n: len(r) for n, r in docs.items()})


main()
