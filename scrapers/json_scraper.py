import json

STATUS = {"FINISHED": "finished", "AWARDED": "finished", "IN_PLAY": "live", "PAUSED": "live",
          "LIVE": "live", "SCHEDULED": "scheduled", "TIMED": "scheduled",
          "POSTPONED": "postponed", "SUSPENDED": "postponed",
          "CANCELLED": "cancelled", "CANCELED": "cancelled"}


def parse(content, src):
    data = json.loads(content)
    rows = []
    for m in data.get("matches", []):
        ft = (m.get("score") or {}).get("fullTime") or {}
        h, a = ft.get("home"), ft.get("away")
        rows.append({
            "date": m.get("utcDate") or "",
            "time": "",
            "home": (m.get("homeTeam") or {}).get("name") or "",
            "away": (m.get("awayTeam") or {}).get("name") or "",
            "score": f"{h}-{a}" if h is not None and a is not None else "",
            "status": STATUS.get(m.get("status"), "scheduled"),
            "venue": m.get("venue") or "",
        })
    return rows
