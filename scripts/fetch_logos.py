"""Import logos/badges from TheSportsDB and link them to our teams, leagues and sports.
Strict matching only (exact name or listed alias + same sport). Stores image URLs only (no copies)."""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timezone

ROOT = os.path.abspath(os.environ.get("SII_ROOT", os.path.join(os.path.dirname(__file__), "..")))
API, DATA, CONF = (os.path.join(ROOT, d) for d in ("api", "data", "config"))
KEY = os.environ.get("TSDB_KEY", "123")
BASE = f"https://www.thesportsdb.com/api/v1/json/{KEY}/"
DELAY = float(os.environ.get("TSDB_DELAY", "4"))          # free limit ~30 requests/min
FOUND_TTL, MISS_TTL = 30 * 86400, 7 * 86400
ATTRIBUTION = "Logos and badges: TheSportsDB (thesportsdb.com). Trademarks belong to their respective owners."
CAT_SPORT = {"football": "Soccer", "world-football": "Soccer", "amputee-football": "Soccer", "blind-football": "Soccer",
             "cp-football": "Soccer", "deaf-football": "Soccer", "powerchair-football": "Soccer",
             "basketball": "Basketball", "volleyball": "Volleyball", "motorsport": "Motorsport",
             "tennis": "Tennis", "para-athletics": "Athletics",
             "hockey": "Ice Hockey", "handball": "Handball", "cricket": "Cricket", "rugby": "Rugby"}
DEFAULT_LEAGUES = ["English Premier League", "English League Championship", "Spanish La Liga", "German Bundesliga",
                   "Italian Serie A", "French Ligue 1", "Dutch Eredivisie", "Portuguese Primeira Liga",
                   "Brazilian Serie A", "UEFA Champions League", "UEFA Europa League", "FIFA World Cup",
                   "UEFA European Championship", "African Cup of Nations", "Scottish Premier League"]
# Verified TheSportsDB league ids (name checked against lookupleague.php before adding)
LEAGUE_IDS = {"uefachampionsleague": "4480", "uefaeuropaleague": "4481", "fifaworldcup": "4429",
              "portugueseprimeiraliga": "4344", "brazilianseriea": "4351"}
_last = [0.0]
MAX_NEW = int(os.environ.get("TSDB_MAX_NEW", "120"))   # new lookups per run (resume next run)
_new = [0]


def fetch_json(url):
    wait = DELAY - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Sii-Football/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                _last[0] = time.time()
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            _last[0] = time.time()
            if attempt == 2:
                raise RuntimeError(f"request failed: {url.split('/json/')[-1]} {e}")
            time.sleep(65 if "429" in str(e) else 5)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def load(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def save(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def cached(cache, key, fn):
    e = cache.get(key)
    if e and time.time() - e["t"] < (FOUND_TTL if e["res"] else MISS_TTL):
        return e["res"]
    if _new[0] >= MAX_NEW:
        return None
    _new[0] += 1
    try:
        res = fn()
    except RuntimeError as err:
        print("  skipped (not cached):", err)
        return None
    cache[key] = {"t": time.time(), "res": res}
    if len(cache) % 5 == 0:
        save(os.path.join(DATA, "logo_cache.json"), cache)
    return res


def pick_team(name, sport, teams):
    n, best, scored = norm(name), None, []
    for t in teams or []:
        if t.get("strSport") != sport:
            continue
        names = [t.get("strTeam")] + [a.strip() for a in (t.get("strTeamAlternate") or "").split(",")]
        if n not in {norm(x) for x in names if x}:
            continue
        kind = "exact" if norm(t.get("strTeam")) == n else "alias"
        score = (kind == "exact", t.get("strGender") in (None, "", "Male"),
                 any(k in (t.get("strLeague") or "") for k in ("World Cup", "Nations", "Friendl")))
        scored.append(score)
        if best is None or score > best[0]:
            best = (score, t, kind)
    if not best or scored.count(best[0]) > 1:      # no match, or ambiguous (several equal candidates): never guess
        return None
    t = best[1]
    badge = t.get("strBadge") or t.get("strTeamBadge")
    if not badge:
        return None
    return {"name": t.get("strTeam"), "sport": t.get("strSport"), "badge": badge, "logo": t.get("strLogo") or None,
            "country": t.get("strCountry"), "tsdb_id": t.get("idTeam"), "match": best[2]}


SUFFIX = re.compile(r"\s+(women|woman|ladies|femenino|w)$", re.I)


def variants(name):
    out, v = [name], name
    while True:
        m = SUFFIX.sub("", v).strip()
        if not m or m == v:
            return out
        out.append(m)
        v = m


SEARCH_ALIAS = {"nottinghamforestwomen": "Nottingham Forest WFC", "saintmalowomen": "Saint Malo",
                "fckolnwomen": "Köln", "mainz05": "Mainz 05 Women"}   # verified against searchteams.php


STRIP = {"fc", "afc", "cf", "sc", "ec", "cd", "ud"}
COUNTRY_ALIAS = {"czechia": "Czech Republic", "turkiye": "Turkey", "cotedivoire": "Ivory Coast"}


def strip_variants(name):
    """Names without club-type tokens (FC, CF...), strict matching still applies."""
    out = []
    for v in variants(name):
        w = " ".join(x for x in v.split() if x.lower().strip(".") not in STRIP)
        if w and w != v and w not in out:
            out.append(w)
    return out


def find_team(name, sport, cache):
    term = SEARCH_ALIAS.get(norm(name))
    if term:
        def go_alias(term=term):
            d = fetch_json(BASE + "searchteams.php?t=" + urllib.parse.quote(term))
            return pick_team(term, sport, (d or {}).get("teams"))
        r = cached(cache, f"team|{sport}|alias|{norm(term)}", go_alias)
        if r:
            return dict(r, match="alias", note="verified alias")
    for i, v in enumerate(variants(name)):
        def go(v=v):
            d = fetch_json(BASE + "searchteams.php?t=" + urllib.parse.quote(v))
            return pick_team(v, sport, (d or {}).get("teams"))
        r = cached(cache, f"team|{sport}|{norm(v)}", go)
        if r:
            return dict(r, match="variant", note="base club crest (women's team)") if i else r
    alt = COUNTRY_ALIAS.get(norm(name))
    for v in ([alt] if alt else []) + strip_variants(name):
        def go2(v=v):
            d = fetch_json(BASE + "searchteams.php?t=" + urllib.parse.quote(v))
            return pick_team(v, sport, (d or {}).get("teams"))
        r = cached(cache, f"team|{sport}|{norm(v)}", go2)
        if r:
            return dict(r, match="variant", note="matched via simplified name")
    return None


def find_league(name, all_leagues, cache):
    n = norm(name)
    if n in LEAGUE_IDS:
        all_leagues = list(all_leagues) + [{"idLeague": LEAGUE_IDS[n], "strLeague": name, "strLeagueAlternate": ""}]
    for L in all_leagues:
        if norm(L.get("strLeague")) == n or n in {norm(x) for x in (L.get("strLeagueAlternate") or "").split(",") if x.strip()}:
            def go(L=L):
                d = fetch_json(BASE + "lookupleague.php?id=" + L["idLeague"])
                x = ((d or {}).get("leagues") or [None])[0]
                if not x or not (x.get("strBadge") or x.get("strLogo")):
                    return None
                return {"name": x.get("strLeague"), "sport": x.get("strSport"), "badge": x.get("strBadge") or None,
                        "logo": x.get("strLogo") or None, "country": x.get("strCountry"), "tsdb_id": x.get("idLeague"), "match": "exact"}
            return cached(cache, f"league|{n}", go)
    return None


def main():
    cache = load(os.path.join(DATA, "logo_cache.json"), {})
    teams_doc = load(os.path.join(API, "teams.json"), {"teams": []})
    team_rows = teams_doc.get("teams", [])
    out = {"updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "TheSportsDB",
           "attribution": ATTRIBUTION, "teams": {}, "leagues": {}, "sports": {}, "unmatched": {"teams": [], "leagues": []}}
    for name in load(os.path.join(CONF, "extra_teams.json"), {}).get("teams", []):
        r = find_team(name, "Soccer", cache)
        if r:
            out["teams"][f"soccer|{norm(name)}"] = r
    for t in team_rows:
        sport = CAT_SPORT.get(t.get("category"), "Soccer")
        r = find_team(t["name"], sport, cache)
        key = f"{sport.lower()}|{norm(t['name'])}"
        if r:
            if "football" in (t.get("category") or ""):
                r = dict(r, note="national team crest, not a para team crest") if r.get("country") and norm(r["name"]) == norm(r.get("country")) else r
            out["teams"][key] = r
        else:
            out["unmatched"]["teams"].append(t["name"])
    _new[0] = 0  # leagues get their own request budget
    targets = list(DEFAULT_LEAGUES) + load(os.path.join(CONF, "logo_targets.json"), {}).get("leagues", [])
    comps = load(os.path.join(DATA, "api", "v1", "competitions.json"), {}).get("data", [])
    targets += [c["name"] for c in comps if c.get("name")]
    al = (cached(cache, "all_leagues", lambda: [{"idLeague": x["idLeague"], "strLeague": x["strLeague"], "strSport": x.get("strSport"),
          "strLeagueAlternate": x.get("strLeagueAlternate")} for x in ((fetch_json(BASE + "all_leagues.php") or {}).get("leagues") or [])]) or [])
    for name in dict.fromkeys(targets):
        r = find_league(name, al, cache)
        if r:
            out["leagues"][norm(name)] = dict(r, requested=name)
        else:
            out["unmatched"]["leagues"].append(name)
    sp = (cached(cache, "all_sports", lambda: [{"strSport": x.get("strSport"), "icon": x.get("strSportIconGreen"), "thumb": x.get("strSportThumb")}
          for x in ((fetch_json(BASE + "all_sports.php") or {}).get("sports") or [])]) or [])
    wanted = set(CAT_SPORT.values())
    for s in sp:
        if s["strSport"] in wanted:
            out["sports"][s["strSport"].lower()] = {"name": s["strSport"], "icon": s["icon"], "thumb": s["thumb"]}
    save(os.path.join(DATA, "logo_cache.json"), cache)
    save(os.path.join(API, "logos.json"), out)
    # attach to teams.json and matches.json (additive fields only)
    for t in team_rows:
        r = out["teams"].get(f"{CAT_SPORT.get(t.get('category'), 'Soccer').lower()}|{norm(t['name'])}")
        t["badge"] = r["badge"] if r else None
    if team_rows:
        save(os.path.join(API, "teams.json"), teams_doc)
    md = load(os.path.join(API, "matches.json"), None)
    if md and md.get("matches"):
        for m in md["matches"]:
            sport = CAT_SPORT.get(m.get("category"), "Soccer").lower()
            for side in ("home", "away"):
                r = out["teams"].get(f"{sport}|{norm(m.get(side + '_team'))}")
                m[side + "_badge"] = r["badge"] if r else None
        save(os.path.join(API, "matches.json"), md)
    print(f"logos OK: teams {len(out['teams'])}/{len(team_rows)}, leagues {len(out['leagues'])}/{len(set(targets))}, sports {len(out['sports'])}")
    print("unmatched teams:", out["unmatched"]["teams"][:15])
    print("unmatched leagues:", out["unmatched"]["leagues"][:15])


if __name__ == "__main__":
    main()
