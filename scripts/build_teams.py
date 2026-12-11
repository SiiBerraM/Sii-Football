import json
import os
from datetime import datetime, timezone


def enrich(teams: dict, api_dir: str) -> None:
    """يضيف شعار/دولة/ملعب/تأسيس للأندية من بيانات football-data.org الرسمية (api/football/teams.json) بمطابقة الاسم تماماً."""
    path = os.path.join(api_dir, "football", "teams.json")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        comps = (json.load(f) or {}).get("competitions") or {}
    by = {}
    for code, c in comps.items():
        for t in c.get("teams") or []:
            rec = by.setdefault(t["id"], {"t": t, "comps": []})
            nm = c.get("competition") if isinstance(c.get("competition"), str) else ((c.get("competition") or {}).get("name") or code)
            if nm not in rec["comps"]:
                rec["comps"].append(nm)
    idx = {}
    for rec in by.values():
        for k in (rec["t"].get("name"), rec["t"].get("shortName")):
            if k:
                idx.setdefault(k.strip().lower(), rec)
    for t in teams.values():
        if t["category"] != "football":
            continue
        rec = idx.get(t["name"].strip().lower())
        if not rec:
            continue
        x = rec["t"]
        t.update({"short_name": x.get("shortName"), "tla": x.get("tla"), "country": (x.get("area") or {}).get("name"),
                  "competitions": rec["comps"], "founded": x.get("founded"), "stadium": x.get("venue"), "website": x.get("website"),
                  "crest": x.get("crest"), "logo": x.get("crest"), "logo_source": "football-data.org"})


def build_teams(api_dir: str) -> dict:
    matches_path = os.path.join(api_dir, "matches.json")
    with open(matches_path, "r", encoding="utf-8") as f:
        mdata = json.load(f)

    teams = {}
    for m in mdata.get("matches", []):
        cat = m.get("category", "general")
        for side, sk, ok in [
            ("home_team", "home_score", "away_score"),
            ("away_team", "away_score", "home_score"),
        ]:
            name = (m.get(side) or "").strip()
            if not name:
                continue
            key = f"{cat}::{name.lower()}"
            if key not in teams:
                teams[key] = {
                    "id": f"tm-{len(teams) + 1}",
                    "name": name,
                    "category": cat,
                    "matches_played": 0,
                    "wins": 0,
                    "draws": 0,
                    "losses": 0,
                    "goals_for": 0,
                    "goals_against": 0,
                }
            t = teams[key]
            hs, as_ = m.get(sk), m.get(ok)
            if isinstance(hs, int) and isinstance(as_, int):
                t["matches_played"] += 1
                t["goals_for"] += hs
                t["goals_against"] += as_
                if hs > as_:
                    t["wins"] += 1
                elif hs == as_:
                    t["draws"] += 1
                else:
                    t["losses"] += 1

    enrich(teams, api_dir)
    tdata = {
        "project": "Sii-Football",
        "attribution": "Club data and crests: football-data.org",
        "consumer_app": "SiiMatchMind",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "teams_count": len(teams),
        "teams": list(teams.values()),
    }

    out_path = os.path.join(api_dir, "teams.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(tdata, f, ensure_ascii=False, indent=2)
    return tdata


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    res = build_teams(os.path.join(base_dir, "api"))
    print("Built teams.json -> count:", res["teams_count"])
