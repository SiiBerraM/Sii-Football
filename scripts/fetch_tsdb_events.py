"""Import matches of extra competitions (CAF, Cameroon...) from TheSportsDB into api/matches.json.
Only COMPLETE matches are published: league + league badge, both teams + both badges, valid date, consistent score.
Everything else goes to data/quarantine_tsdb.json. Modes:
  python scripts/fetch_tsdb_events.py            fetch, validate, merge into api/matches.json
  python scripts/fetch_tsdb_events.py --badges   re-apply badges to matches/teams/logos.json (run after fetch_logos)"""
import json, os, sys, time
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(__file__))
import fetch_logos as fl

API, DATA, CONF = fl.API, fl.DATA, fl.CONF
MATCHES = os.path.join(API, "matches.json")
BADGES = os.path.join(DATA, "tsdb_badges.json")
CACHE = os.path.join(DATA, "tsdb_events_cache.json")
DEFAULTS = [
    {"id": "4720", "season": "2026-2027", "slug": "caf-champions-league", "name": "CAF Champions League", "country": "Africa"},
    {"id": "5057", "season": "2026-2027", "slug": "caf-confederation-cup", "name": "CAF Confederation Cup", "country": "Africa"},
    {"id": "5975", "season": "2027", "slug": "cameroonian-elite-one", "name": "Cameroonian Elite One", "country": "Cameroon"},
]
FINISHED = {"ft", "aet", "pen", "match finished", "aot"}
SCHEDULED = {"ns", "not started", "tbd", ""}
POSTPONED = {"pst", "postponed", "match postponed"}
CANCELLED = {"canc", "cancelled", "match cancelled", "abd", "abandoned"}
LIVE = {"1h", "2h", "ht", "et", "live", "bt", "p"}


KEEP = ("idEvent", "idLeague", "strEvent", "strLeague", "strLeagueBadge", "strHomeTeam", "strAwayTeam",
        "strHomeTeamBadge", "strAwayTeamBadge", "intHomeScore", "intAwayScore", "strStatus", "strTimestamp",
        "dateEvent", "strTime", "strVenue")


def _slim(e):
    return {k: e.get(k) for k in KEEP}


def fetch_events(comp, cache):
    """Rounds already finished are reused from cache for 7 days; empty rounds for 12 hours; the rest is refetched."""
    seen, now, empty = {}, time.time(), 0
    for r in range(1, int(comp.get("max_rounds", 30)) + 1):
        key = f"{comp['id']}|{comp['season']}|{r}"
        c = cache.get(key)
        fresh = bool(c) and ((not c["events"] and now - c["t"] < 12 * 3600) or
                             (c["events"] and now - c["t"] < 7 * 86400 and
                              all((e.get("strStatus") or "").lower() in FINISHED for e in c["events"])))
        if fresh:
            evs = c["events"]
        else:
            d = fl.fetch_json(fl.BASE + f"eventsround.php?id={comp['id']}&r={r}&s={comp['season']}")
            evs = [_slim(e) for e in (d or {}).get("events") or []]
            cache[key] = {"t": now, "events": evs}
        empty = 0 if evs else empty + 1
        for e in evs:
            seen[e["idEvent"]] = e
        if empty >= 2:
            break
    for u in (f"eventsseason.php?id={comp['id']}&s={comp['season']}", f"eventsnextleague.php?id={comp['id']}",
              f"eventspastleague.php?id={comp['id']}"):
        d = fl.fetch_json(fl.BASE + u)
        for e in (d or {}).get("events") or []:
            seen[e["idEvent"]] = _slim(e)
    return [e for e in seen.values() if str(e.get("idLeague", comp["id"])) == str(comp["id"])]


def convert(e, comp):
    """returns (match, None) or (None, reason)."""
    s = lambda k: (e.get(k) or "").strip()
    h, a = s("strHomeTeam"), s("strAwayTeam")
    if not h or not a or h.lower() == a.lower():
        return None, "bad_teams"
    if not s("strLeagueBadge"):
        return None, "missing_league_badge"
    if not s("strHomeTeamBadge") or not s("strAwayTeamBadge"):
        return None, "missing_team_badge"
    ts = s("strTimestamp") or (s("dateEvent") + "T" + (s("strTime") or "12:00:00"))
    try:
        dt = datetime.fromisoformat(ts.replace("Z", ""))
    except ValueError:
        return None, "bad_date"
    known_time = bool(s("strTimestamp")) and not s("strTimestamp").endswith("T00:00:00")
    if not known_time:
        dt = dt.replace(hour=12, minute=0, second=0)
    date_utc = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    st, hs, as_ = s("strStatus").lower(), s("intHomeScore"), s("intAwayScore")
    if st in FINISHED:
        if not (hs.isdigit() and as_.isdigit()):
            return None, "finished_without_score"
        status, hg, ag = "finished", int(hs), int(as_)
    elif st in SCHEDULED and not hs and not as_:
        status, hg, ag = "scheduled", None, None
    elif st in POSTPONED:
        status, hg, ag = "postponed", None, None
    elif st in CANCELLED:
        status, hg, ag = "cancelled", None, None
    elif st in LIVE:
        status, hg, ag = "live", (int(hs) if hs.isdigit() else None), (int(as_) if as_.isdigit() else None)
    else:
        return None, "bad_status"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "match_id": "tsdb-" + e["idEvent"], "category": "football", "sport": "football", "competition": comp["slug"],
        "date_utc": date_utc, "time_known": known_time, "status": status, "home_team": h, "away_team": a,
        "home_code": None, "away_code": None, "home_score": hg, "away_score": ag,
        "home_logo": None, "away_logo": None, "home_badge": s("strHomeTeamBadge"), "away_badge": s("strAwayTeamBadge"),
        "competition_badge": s("strLeagueBadge"), "venue": s("strVenue") or None,
        "source_name": f"TheSportsDB ({comp['name']})", "source_url": f"https://www.thesportsdb.com/league/{comp['id']}",
        "fetched_at": now, "source_updated_at": now, "is_stale": False, "sport_id": "football", "sport_name": "Football",
        "competition_id": "football:" + comp["slug"], "competition_name": comp["name"], "country": comp["country"]}, None


def fetch_mode():
    comps = fl.load(os.path.join(CONF, "tsdb_competitions.json"), None)
    if comps is None:
        comps = DEFAULTS
        fl.save(os.path.join(CONF, "tsdb_competitions.json"), comps)
    doc = fl.load(MATCHES, None)
    if not doc:
        sys.exit("api/matches.json not found")
    badges = fl.load(BADGES, {"teams": {}, "leagues": {}})
    cache = fl.load(CACHE, {})
    keep_ids, ok_comps, bad, total = set(), set(), [], 0
    new = []
    for comp in comps:
        try:
            events = fetch_events(comp, cache)
        except RuntimeError as err:
            print("SKIP", comp["name"], err)
            continue
        ok_comps.add(comp["slug"])
        good = 0
        for e in events:
            m, reason = convert(e, comp)
            if not m:
                bad.append({"idEvent": e.get("idEvent"), "competition": comp["name"], "reason": reason, "event": e.get("strEvent")})
                continue
            new.append(m)
            good += 1
            badges["teams"][fl.norm(m["home_team"])] = {"name": m["home_team"], "badge": m["home_badge"]}
            badges["teams"][fl.norm(m["away_team"])] = {"name": m["away_team"], "badge": m["away_badge"]}
            badges["leagues"][fl.norm(comp["name"])] = {"name": comp["name"], "badge": m["competition_badge"], "id": comp["id"]}
        print(f"{comp['name']} {comp['season']}: {len(events)} events, {good} published")
        total += len(events)
    if not ok_comps:
        sys.exit("no competition fetched; nothing changed")
    # replace only the fresh competitions; keep everything else untouched
    doc["matches"] = [m for m in doc["matches"] if not (str(m.get("match_id", "")).startswith("tsdb-") and m.get("competition") in ok_comps)] + new
    doc["matches_count"] = len(doc["matches"])
    fl.save(MATCHES, doc)
    fl.save(BADGES, badges)
    fl.save(CACHE, cache)
    fl.save(os.path.join(DATA, "quarantine_tsdb.json"), {"updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "count": len(bad), "items": bad})
    print(f"events OK: {len(new)} published, {len(bad)} quarantined, {total} fetched")


def badges_mode():
    badges = fl.load(BADGES, {"teams": {}, "leagues": {}})
    doc = fl.load(MATCHES, None)
    if not doc:
        return
    for m in doc["matches"]:
        if str(m.get("match_id", "")).startswith("tsdb-"):
            for side in ("home", "away"):
                b = badges["teams"].get(fl.norm(m[side + "_team"]))
                if b:
                    m[side + "_badge"] = b["badge"]
    fl.save(MATCHES, doc)
    td = fl.load(os.path.join(API, "teams.json"), None)
    if td and td.get("teams"):
        for t in td["teams"]:
            b = badges["teams"].get(fl.norm(t["name"]))
            if b and not t.get("badge") and t.get("category") == "football":
                t["badge"] = b["badge"]
        fl.save(os.path.join(API, "teams.json"), td)
    ld = fl.load(os.path.join(API, "logos.json"), None)
    if ld is not None:
        for k, b in badges["teams"].items():
            ld.setdefault("teams", {}).setdefault(f"soccer|{k}", {"name": b["name"], "sport": "Soccer", "badge": b["badge"], "logo": None,
                                                              "country": None, "tsdb_id": None, "match": "event"})
        for k, b in badges["leagues"].items():
            ld.setdefault("leagues", {}).setdefault(k, {"name": b["name"], "sport": "Soccer", "badge": b["badge"], "logo": None,
                                                    "country": None, "tsdb_id": b.get("id"), "match": "event", "requested": b["name"]})
        fl.save(os.path.join(API, "logos.json"), ld)
    print("badges applied")


if __name__ == "__main__":
    badges_mode() if "--badges" in sys.argv else fetch_mode()
