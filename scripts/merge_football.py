import json, os, sys
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from sync_all import sync_project

BASE = os.path.dirname(SCRIPT_DIR)
LATEST = os.path.join(BASE, "data", "latest.json")
MATCHES = os.path.join(BASE, "api", "matches.json")


def convert(m):
    h, a = m["home_team"], m["away_team"]
    return {
        "match_id": "fd-" + m["match_id"],
        "category": "football",
        "sport": "football",
        "competition": m["competition"],
        "date_utc": m["date_utc"],
        "status": m["status"],
        "home_team": h["name"],
        "away_team": a["name"],
        "home_code": h["code"],
        "away_code": a["code"],
        "home_score": h["score"],
        "away_score": a["score"],
        "home_logo": None,
        "away_logo": None,
        "venue": m.get("venue") or None,
        "source_name": "football-data.org",
        "source_url": m.get("source_url"),
        "fetched_at": m.get("source_updated_at"),
        "source_updated_at": m.get("source_updated_at"),
        "is_stale": False,
    }


def main():
    with open(LATEST, encoding="utf-8") as f:
        rows = [convert(m) for m in json.load(f)["matches"] if m.get("sport") == "football"]
    with open(MATCHES, encoding="utf-8") as f:
        mdata = json.load(f)
    kept = [m for m in mdata.get("matches", []) if not str(m.get("match_id", "")).startswith("fd-")]
    mdata["matches"] = kept + rows
    mdata["matches_count"] = len(mdata["matches"])
    mdata["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(MATCHES, "w", encoding="utf-8") as f:
        json.dump(mdata, f, ensure_ascii=False, indent=2)
    sync_project(BASE)
    print("football merged:", len(rows), "| total:", mdata["matches_count"])


if __name__ == "__main__":
    main()
