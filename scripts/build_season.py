import json
from datetime import datetime, timezone
M = json.load(open("api/matches.json", encoding="utf-8"))["matches"]
T = json.load(open("api/teams.json", encoding="utf-8"))["teams"]
logo = {}
for t in T:
    k = (t["name"], t.get("category"))
    logo[k] = {"code": t.get("code"), "logo": t.get("logo")}
out = []
for m in M:
    if m.get("sport") != "football" or str(m.get("date_utc") or "")[:4] not in ("2026", "2027"):
        continue
    if m.get("status") not in ("scheduled", "finished"):
        continue
    h = logo.get((m["home_team"], m["category"]), {})
    a = logo.get((m["away_team"], m["category"]), {})
    x = dict(m)
    x["home_code"] = x.get("home_code") or h.get("code")
    x["away_code"] = x.get("away_code") or a.get("code")
    x["home_logo"] = x.get("home_logo") or h.get("logo")
    x["away_logo"] = x.get("away_logo") or a.get("logo")
    out.append(x)
out.sort(key=lambda r: (r["date_utc"], r["match_id"]))
doc = {"service": "Sii-Football API", "season": "2026/2027", "sport": "football",
       "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
       "matches_count": len(out), "matches": out}
json.dump(doc, open("api/season-2026-27.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
from collections import Counter
print(len(out), Counter(r["category"] for r in out).most_common(),
      sum(1 for r in out if r["home_logo"] and r["away_logo"]), "with both logos")
