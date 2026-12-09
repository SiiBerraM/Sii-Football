#!/usr/bin/env python3
"""يبني مجموعة بيانات IFCPF المستقلة في docs/api/ifcpf/ من api/matches.json و api/standings.json."""
import json, os, html
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "api", "ifcpf")


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def clean(v):
    return html.unescape(v) if isinstance(v, str) else v


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ms = [m for m in load("api/matches.json")["matches"] if m.get("source_name") == "IFCPF"]
    st = [s for s in load("api/standings.json")["standings"] if s.get("source_name") == "IFCPF"]
    tours = {}
    for m in ms:
        t = tours.setdefault(m["tournament_id"], {"id": m["tournament_id"], "name": clean(m["competition"]), "country": m.get("country"),
                                                  "matches": [], "standings": []})
        t["matches"].append({k: clean(m.get(k)) for k in ("match_id", "round", "date_utc", "kickoff_local", "status", "home_team", "away_team",
                                                           "home_score", "away_score", "venue", "referee", "source_url")})
    for s in st:
        t = tours.get(s["tournament_id"])
        if t:
            t["standings"].append({k: clean(s.get(k)) for k in ("group", "position", "team", "played", "won", "drawn", "lost", "points")})
    os.makedirs(os.path.join(OUT, "tournaments"), exist_ok=True)
    index = []
    for tid, t in sorted(tours.items(), key=lambda kv: min(m["date_utc"] for m in kv[1]["matches"]), reverse=True):
        t["matches"].sort(key=lambda m: m["date_utc"])
        dates = [m["date_utc"][:10] for m in t["matches"]]
        t.update({"start": dates[0], "end": dates[-1], "source_name": "IFCPF", "source_url": f"https://www.ifcpf.com/tournaments/view/{tid}", "updated_at": now})
        with open(os.path.join(OUT, "tournaments", f"{tid}.json"), "w", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, indent=1)
        index.append({"id": tid, "name": t["name"], "country": t["country"], "start": t["start"], "end": t["end"],
                      "matches": len(t["matches"]), "standings": len(t["standings"]), "file": f"/api/ifcpf/tournaments/{tid}.json"})
    doc = {"name": "IFCPF Para Football (CP Football)", "source": "https://www.ifcpf.com", "updated_at": now,
           "count": len(index), "matches": sum(i["matches"] for i in index), "tournaments": index}
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print("IFCPF:", len(index), "tournaments,", doc["matches"], "matches")


main()
