import json, os, re, sys, time, requests
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from sync_all import sync_project

BASE = os.path.dirname(SCRIPT_DIR)
STORE = os.path.join(BASE, "data", "highlightly.json")
MATCHES = os.path.join(BASE, "api", "matches.json")
KEY = os.environ.get("HIGHLIGHTLY_KEY", "")
SPORTS = ["football", "basketball", "hockey", "handball", "rugby", "volleyball", "cricket"]
MAX_PAGES = 1
PER_RUN = 3
RESERVE = 5


def status_of(desc):
    d = (desc or "").lower()
    if not d or "not started" in d or "scheduled" in d:
        return "scheduled"
    if "postpon" in d:
        return "postponed"
    if "cancel" in d or "abandon" in d:
        return "cancelled"
    if "finish" in d or "ended" in d or "final" in d or "after" in d:
        return "finished"
    return "live"


def code(name):
    return re.sub(r"[^A-Za-z]", "", name or "")[:3].upper() or None


def convert(sport, m, now):
    state = m.get("state") or {}
    cur = (state.get("score") or {}).get("current")
    hs = as_ = None
    if isinstance(cur, str):
        mm = re.search(r"(\d+)\D+(\d+)", cur)
        if mm:
            hs, as_ = int(mm.group(1)), int(mm.group(2))
    h, a = m.get("homeTeam") or {}, m.get("awayTeam") or {}
    return {
        "match_id": f"hl-{sport}-{m['id']}",
        "category": sport, "sport": sport,
        "competition": (m.get("league") or {}).get("name"),
        "country": (m.get("country") or {}).get("name"),
        "date_utc": str(m.get("date"))[:19] + "Z",
        "status": status_of(state.get("description")),
        "home_team": h.get("name"), "away_team": a.get("name"),
        "home_code": code(h.get("name")), "away_code": code(a.get("name")),
        "home_logo": h.get("logo"), "away_logo": a.get("logo"),
        "home_score": hs, "away_score": as_,
        "venue": None, "source_name": "Highlightly",
        "source_url": "https://highlightly.net",
        "fetched_at": now, "source_updated_at": now, "is_stale": False,
    }


def main():
    if not KEY:
        print("HIGHLIGHTLY_KEY missing")
        return
    date = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    store = {}
    if os.path.exists(STORE):
        with open(STORE, encoding="utf-8") as f:
            store = json.load(f)
    remaining, stop = None, False
    start = (int(time.time() // 3600) * PER_RUN) % len(SPORTS)
    for sport in [SPORTS[(start + i) % len(SPORTS)] for i in range(PER_RUN)]:
        offset, page, added = 0, 0, 0
        while not stop:
            r = requests.get(f"https://sports.highlightly.net/{sport}/matches",
                             params={"date": date, "limit": 100, "offset": offset},
                             headers={"x-rapidapi-key": KEY}, timeout=40)
            rem = r.headers.get("x-ratelimit-requests-remaining")
            remaining = int(rem) if rem and rem.isdigit() else remaining
            if r.status_code != 200:
                print(f"[{sport}] HTTP {r.status_code}")
                stop = r.status_code == 429
                break
            data = r.json()
            for m in data.get("data") or []:
                row = convert(sport, m, now)
                store[row["match_id"]] = row
                added += 1
            total = (data.get("pagination") or {}).get("totalCount", 0)
            offset += 100
            page += 1
            if remaining is not None and remaining <= RESERVE:
                stop = True
            if offset >= total or page >= MAX_PAGES:
                break
        print(f"[{sport}] {added} matches | remaining: {remaining}")
        if stop:
            print("stopping: quota reserve reached")
            break
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False)
    with open(MATCHES, encoding="utf-8") as f:
        mdata = json.load(f)
    kept = [m for m in mdata.get("matches", []) if not str(m.get("match_id", "")).startswith("hl-")]
    mdata["matches"] = kept + list(store.values())
    mdata["matches_count"] = len(mdata["matches"])
    mdata["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(MATCHES, "w", encoding="utf-8") as f:
        json.dump(mdata, f, ensure_ascii=False, indent=2)
    sync_project(BASE)
    print("highlightly store:", len(store), "| total:", mdata["matches_count"])


if __name__ == "__main__":
    main()
