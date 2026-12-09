import json
V1 = "data/api/v1/results.json"
P = "api/matches.json"
CAT = {"amputee": "amputee-football", "blind": "blind-football", "deaf": "deaf-football",
       "powerchair": "powerchair-football", "para": "para-football"}
d = json.load(open(P, encoding="utf-8"))
have = {m["match_id"] for m in d["matches"]}
added = 0
for r in json.load(open(V1, encoding="utf-8"))["data"]:
    if r["match_id"] in have:
        continue
    manual = str(r.get("source_url", "")).startswith("manual://")
    d["matches"].append({
        "match_id": r["match_id"],
        "category": CAT.get(r["sport"], r["sport"]),
        "sport": "football",
        "competition": r["competition"],
        "date_utc": r.get("date_utc"),
        "status": r["status"],
        "home_team": r["home_team"]["name"],
        "away_team": r["away_team"]["name"],
        "home_score": r["home_team"].get("score"),
        "away_score": r["away_team"].get("score"),
        "venue": r.get("venue"),
        "source_name": "Manual verification (WAFF 2026)" if manual else r["competition"],
        "source_url": "https://amputeefootball.org/world-cup-2026/" if manual else r["source_url"],
        "fetched_at": r.get("source_updated_at"),
        "is_stale": r.get("is_stale", False),
        "source_updated_at": r.get("source_updated_at"),
    })
    added += 1
d["matches_count"] = len(d["matches"])
json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("added:", added, "| total:", len(d["matches"]))
