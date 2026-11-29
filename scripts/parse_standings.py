"""يحسب الترتيب من المباريات المنتهية في api/matches.json (لكل بطولة ومجموعة) بلا تخمين من النصوص."""
import json
import os
from datetime import datetime, timezone


def _rows(matches):
    t = {}
    for m in matches:
        if m.get("status") != "finished":
            continue
        for team, gf, ga in ((m["home_team"], m["home_score"], m["away_score"]), (m["away_team"], m["away_score"], m["home_score"])):
            r = t.setdefault(team, dict(played=0, won=0, drawn=0, lost=0, goals_for=0, goals_against=0, points=0))
            r["played"] += 1
            r["goals_for"] += gf
            r["goals_against"] += ga
            if gf > ga:
                r["won"] += 1
                r["points"] += 3
            elif gf == ga:
                r["drawn"] += 1
                r["points"] += 1
            else:
                r["lost"] += 1
    return t


def main():
    os.makedirs("api", exist_ok=True)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    matches = []
    if os.path.exists("api/matches.json"):
        matches = json.load(open("api/matches.json", encoding="utf-8")).get("matches", [])
    # الترتيب لمباريات الدور الأول فقط (دوري/مجموعات)
    league = [m for m in matches if (m.get("stage") or "").startswith(("Group", "Round robin"))]
    buckets = {}
    for m in league:
        buckets.setdefault((m["competition_slug"], m.get("group")), []).append(m)
    out = []
    for (slug, grp), ms in sorted(buckets.items(), key=lambda kv: (kv[0][0], kv[0][1] or "")):
        rows = _rows(ms)
        ordered = sorted(rows.items(), key=lambda kv: (-kv[1]["points"], -(kv[1]["goals_for"] - kv[1]["goals_against"]), -kv[1]["goals_for"], kv[0]))
        for pos, (team, r) in enumerate(ordered, 1):
            out.append(dict(position=pos, team=team, category=ms[0]["category"], competition_slug=slug,
                            competition=ms[0]["competition"], group=grp, goal_diff=r["goals_for"] - r["goals_against"],
                            source_name=ms[0].get("source_name"), source_url=ms[0].get("source_url"), fetched_at=now_iso, **r))
    payload = {"project": "Sii-Football", "consumer_app": "SiiMatchMind",
               "license_note": "Standings computed from finished matches parsed from public sources.",
               "updated_at": now_iso, "standings_count": len(out), "standings": out}
    json.dump(payload, open("api/standings.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Done. Standings rows: %d -> api/standings.json" % len(out))


if __name__ == "__main__":
    main()
