#!/usr/bin/env python3
"""استيراد بيانات TheSportsDB (مفتاح الاختبار المجاني) إلى api/thesportsdb. لا يلمس أي ملف آخر.
التشغيل: python3 scripts/import_thesportsdb.py
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get("TSDB_KEY", "123")
BASE = "https://www.thesportsdb.com/api/v1/json/%s/" % KEY
OUT = [os.path.join(ROOT, "api", "thesportsdb"), os.path.join(ROOT, "docs", "api", "thesportsdb")]
GAP = 4.5  # الحد المجاني أقل مما يُعلن؛ نبطئ الطلبات
ATTR = {"source": "TheSportsDB", "url": "https://www.thesportsdb.com",
        "note": "Data from TheSportsDB (free test key). Subject to TheSportsDB terms; attribution required."}
_last = [0.0]


def get(path):
    wait = GAP - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    for attempt in range(3):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "Sii-Football/1.0"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        except Exception as exc:
            print("  تعذر %s (%s)" % (path, str(exc)[:60]))
            time.sleep(65 if getattr(exc, "code", None) == 429 else 5 * (attempt + 1))
    return {}


def lst(d, key):
    v = (d or {}).get(key)
    return v if isinstance(v, list) else []


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def merge_old(name, new, key):
    """يدمج مع ما جُلب سابقاً: الجديد يغلب القديم، وما فشل جلبه يبقى كما كان."""
    try:
        with open(os.path.join(OUT[0], name + ".json"), encoding="utf-8") as f:
            old = json.load(f).get(name) or []
    except Exception:
        old = []
    merged = {key(r): r for r in old}
    merged.update({key(r): r for r in new})
    return list(merged.values())


def main():
    leagues, teams, matches, standings = [], {}, {}, []
    all_l = [x for x in lst(get("all_leagues.php"), "leagues") if x.get("strSport") == "Soccer"]
    if not all_l:
        sys.exit("لا بيانات من TheSportsDB؛ لم يتغير شيء.")
    for item in all_l:
        lid = str(item.get("idLeague"))
        print("دوري", lid, item.get("strLeague"))
        info = (lst(get("lookupleague.php?id=" + lid), "leagues") or [{}])[0]
        season = info.get("strCurrentSeason")
        leagues.append({"id": "tsdb-" + lid, "tsdb_id": lid, "name": info.get("strLeague") or item.get("strLeague"),
                        "alt_name": info.get("strLeagueAlternate"), "country": info.get("strCountry"),
                        "gender": info.get("strGender"), "formed_year": num(info.get("intFormedYear")),
                        "season": season, "badge": info.get("strBadge"), "website": info.get("strWebsite"),
                        "sport": "football"})
        for t in lst(get("lookup_all_teams.php?id=" + lid), "teams"):
            tid = str(t.get("idTeam"))
            teams[tid] = {"id": "tsdb-" + tid, "tsdb_id": tid, "name": t.get("strTeam"), "short": t.get("strTeamShort"),
                          "alt_name": t.get("strTeamAlternate"), "league_id": "tsdb-" + lid, "country": t.get("strCountry"),
                          "formed_year": num(t.get("intFormedYear")), "stadium": t.get("strStadium"),
                          "stadium_capacity": num(t.get("intStadiumCapacity")), "logo": t.get("strBadge") or t.get("strTeamBadge"), "logo_source": "thesportsdb",
                          "website": t.get("strWebsite")}
        for ep in ("eventspastleague.php?id=", "eventsnextleague.php?id="):
            for e in lst(get(ep + lid), "events"):
                hs, as_ = num(e.get("intHomeScore")), num(e.get("intAwayScore"))
                matches[str(e.get("idEvent"))] = {
                    "match_id": "tsdb-" + str(e.get("idEvent")), "league_id": "tsdb-" + lid, "season": e.get("strSeason"),
                    "date": e.get("dateEvent"), "time": e.get("strTime"), "home_team": e.get("strHomeTeam"),
                    "away_team": e.get("strAwayTeam"), "home_score": hs, "away_score": as_,
                    "status": "played" if hs is not None and as_ is not None else "scheduled",
                    "venue": e.get("strVenue"), "home_logo": e.get("strHomeTeamBadge"), "away_logo": e.get("strAwayTeamBadge")}
        if season:
            for r in lst(get("lookuptable.php?l=%s&s=%s" % (lid, season)), "table"):
                standings.append({"league_id": "tsdb-" + lid, "season": season, "rank": num(r.get("intRank")),
                                  "team": r.get("strTeam"), "team_id": "tsdb-" + str(r.get("idTeam")), "logo": r.get("strBadge"),
                                  "played": num(r.get("intPlayed")), "won": num(r.get("intWin")), "drawn": num(r.get("intDraw")),
                                  "lost": num(r.get("intLoss")), "goals_for": num(r.get("intGoalsFor")),
                                  "goals_against": num(r.get("intGoalsAgainst")), "points": num(r.get("intPoints")),
                                  "form": r.get("strForm")})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    docs = {"leagues": merge_old("leagues", leagues, lambda r: r["id"]),
            "teams": merge_old("teams", list(teams.values()), lambda r: r["id"]),
            "matches": merge_old("matches", list(matches.values()), lambda r: r["match_id"]),
            "standings": merge_old("standings", standings, lambda r: (r["league_id"], r["team_id"]))}
    for base in OUT:
        os.makedirs(base, exist_ok=True)
        for name, rows in docs.items():
            with open(os.path.join(base, name + ".json"), "w", encoding="utf-8") as f:
                json.dump({**ATTR, "updated_at": now, "count": len(rows), name: rows}, f, ensure_ascii=False, indent=1)
        with open(os.path.join(base, "index.json"), "w", encoding="utf-8") as f:
            json.dump({**ATTR, "updated_at": now, "endpoints": {n: "/api/thesportsdb/%s.json" % n for n in docs},
                       "counts": {n: len(r) for n, r in docs.items()}}, f, ensure_ascii=False, indent=1)
    print("تم:", {n: len(r) for n, r in docs.items()})


main()
