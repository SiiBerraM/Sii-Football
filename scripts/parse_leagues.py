"""يبني api/leagues.json من بطولات config/competitions.json ومحلّلات parse_matches.py (بلا تخمين)."""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_matches as pm  # noqa: E402


def main():
    os.makedirs("api", exist_ok=True)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []
    if os.path.exists("api/news.json"):
        with open("api/news.json", encoding="utf-8") as f:
            items = json.load(f).get("items", [])
    ok_urls = {i.get("source_url") for i in items if i.get("status") == "ok"}

    matches, seen = [], set()
    for item in items:
        if item.get("status") != "ok":
            continue
        for m in pm.parse_item(item):
            if m["match_id"] in seen:
                continue
            seen.add(m["match_id"])
            matches.append(m)
    matches.sort(key=lambda m: (m.get("date_utc") or m.get("date") or "", m["match_id"]))

    competitions, by_category = [], {}
    for i, c in enumerate(pm.load_competitions(), 1):
        ms = [m for m in matches if m["competition_slug"] == c["slug"]]
        competitions.append({
            "id": i, "slug": c["slug"], "name": c["name"], "category": c["category"], "season": c.get("season"),
            "start": c.get("start"), "end": c.get("end"), "location": c.get("location"),
            "timezone": c.get("tz_label"), "name_verified": c.get("name_verified", False),
            "source_urls": c.get("source_urls", []),
            "source_ok": any(u in ok_urls for u in c.get("source_urls", [])),
            "matches": len(ms), "finished": sum(1 for m in ms if m["status"] == "finished"),
            "fetched_at": now_iso,
        })
        s = by_category.setdefault(c["category"], {"competitions": 0, "matches": 0})
        s["competitions"] += 1
        s["matches"] += len(ms)

    payload = {
        "project": "Sii-Football", "consumer_app": "SiiMatchMind",
        "license_note": "Structured para-football competitions and matches from public sources with attribution.",
        "updated_at": now_iso, "by_category": by_category,
        "competitions_count": len(competitions), "competitions": competitions,
        "matches_count": len(matches), "matches": matches,
    }
    with open("api/leagues.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    # دمج لا استبدال: تبقى كل مباريات الكرة الأخرى ونستبدل مباريات كرة قدم المعاقين فقط
    if matches:
        PARA = {"amputee-football", "blind-football", "cp-football", "deaf-football", "powerchair-football", "short-stature-football"}
        base = {}
        if os.path.exists("api/matches.json"):
            with open("api/matches.json", encoding="utf-8") as f:
                base = json.load(f)
        keep = [m for m in base.get("matches", []) if not (m.get("category") in PARA or str(m.get("match_id", "")).startswith("sf-"))]
        base["matches"] = keep + matches
        base["matches_count"] = len(base["matches"])
        base["updated_at"] = now_iso
        with open("api/matches.json", "w", encoding="utf-8") as f:
            json.dump(base, f, ensure_ascii=False, indent=2)
        print("matches.json merged: kept %d + para %d" % (len(keep), len(matches)))
    else:
        print("لا مباريات مُحلَّلة (full_text غير متوفر)؛ matches.json لم يُغيَّر")
    print("Done. Competitions: %d | Matches: %d | Categories: %s" % (len(competitions), len(matches), list(by_category)))


if __name__ == "__main__":
    main()
