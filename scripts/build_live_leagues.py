#!/usr/bin/env python3
"""يبني ملفات خفيفة لكل دوري حيّ في docs/api/live/ من بيانات football-data.org (ترتيب + هدافون + مباريات)."""
import json, os
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "api", "live")
LEAGUES = {  # code: (slug في matches.json, الاسم العربي, الدولة/المنطقة)
    "PL": ("premier-league", "الدوري الإنجليزي الممتاز", "England"), "ELC": ("championship", "تشامبيونشيب الإنجليزي", "England"),
    "PD": ("la-liga", "الدوري الإسباني", "Spain"), "SA": ("serie-a", "الدوري الإيطالي", "Italy"),
    "BL1": ("bundesliga", "الدوري الألماني", "Germany"), "FL1": ("ligue-1", "الدوري الفرنسي", "France"),
    "DED": ("eredivisie", "الدوري الهولندي", "Netherlands"), "PPL": ("primeira-liga", "الدوري البرتغالي", "Portugal"),
    "BSA": ("brasileirao-serie-a", "الدوري البرازيلي", "Brazil"), "CL": ("champions-league", "دوري أبطال أوروبا", "Europe"),
    "WC": ("world-cup", "كأس العالم", "World"),
}
KEEP = 12


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    st = load("api/football/standings.json")["competitions"]
    sc = load("api/football/scorers.json")["competitions"]
    matches = load("api/matches.json")["matches"]
    crest = {t["name"]: t.get("crest") for t in load("api/teams.json")["teams"] if t.get("crest")}
    os.makedirs(OUT, exist_ok=True)
    index = []
    for code, (slug, name_ar, country) in LEAGUES.items():
        s = st.get(code)
        if not s:
            continue
        season = s.get("season") or {}
        a, b = (season.get("startDate") or "0000")[:10], (season.get("endDate") or "9999")[:10]
        tables, played = [], 0
        for t in s.get("tables") or []:
            if t.get("type") != "TOTAL":
                continue
            rows = []
            for r in t.get("table") or []:
                tm = r.get("team") or {}
                played = max(played, r.get("playedGames") or 0)
                rows.append({"position": r["position"], "team": tm.get("name"), "short": tm.get("shortName") or tm.get("name"), "tla": tm.get("tla"),
                             "crest": tm.get("crest"), "played": r.get("playedGames"), "won": r.get("won"), "drawn": r.get("draw"), "lost": r.get("lost"),
                             "gf": r.get("goalsFor"), "ga": r.get("goalsAgainst"), "gd": r.get("goalDifference"), "points": r.get("points")})
            tables.append({"group": t.get("group") if (t.get("group") or "").startswith("Group") else None, "rows": rows})
        ms = [m for m in matches if m.get("source_name") == "football-data.org" and m.get("competition") == slug and a <= (m.get("date_utc") or "")[:10] <= b]

        def row(m):
            return {"date_utc": m["date_utc"], "home": m["home_team"], "away": m["away_team"], "home_crest": crest.get(m["home_team"]),
                    "away_crest": crest.get(m["away_team"]), "home_score": m.get("home_score"), "away_score": m.get("away_score"), "status": m["status"]}
        fin = sorted((m for m in ms if m["status"] == "finished"), key=lambda m: m["date_utc"], reverse=True)[:KEEP]
        up = sorted((m for m in ms if m["status"] == "scheduled"), key=lambda m: m["date_utc"])[:KEEP]
        scorers = [{"player": x["player"]["name"], "team": x["team"].get("shortName") or x["team"].get("name"), "crest": x["team"].get("crest"),
                    "goals": x.get("goals"), "assists": x.get("assists"), "played": x.get("playedMatches")}
                   for x in (sc.get(code, {}).get("scorers") or [])[:10]]
        doc = {"code": code, "name": s.get("competition"), "name_ar": name_ar, "country": country,
               "season": {"start": a, "end": b}, "matches_played_by_leaders": played,
               "tables": tables, "recent": [row(m) for m in fin], "upcoming": [row(m) for m in up], "scorers": scorers,
               "source": "football-data.org", "attribution": "Data and crests: football-data.org", "updated_at": now}
        with open(os.path.join(OUT, code + ".json"), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        index.append({"code": code, "name": doc["name"], "name_ar": name_ar, "country": country, "season": doc["season"],
                      "teams": sum(len(t["rows"]) for t in tables), "file": f"/api/live/{code}.json"})
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "Sii-Football live leagues", "source": "football-data.org", "updated_at": now, "count": len(index), "leagues": index}, f, ensure_ascii=False, indent=1)
    print("live leagues:", len(index))


main()
