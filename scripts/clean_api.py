"""Clean and standardize api/*.json: canonical team names, codes, flags, recomputed stats. Idempotent."""
import json, os, sys, collections

ROOT = os.path.abspath(os.environ.get("SII_ROOT", os.path.join(os.path.dirname(__file__), "..")))
API = os.path.join(ROOT, "api")

# short code / variant -> canonical name  (ambiguous "chi" is intentionally NOT mapped)
ALIASES = {"aus": "Australia", "bra": "Brazil", "can": "Canada", "esp": "Spain", "fin": "Finland",
           "idn": "Indonesia", "irl": "Ireland", "jpn": "Japan", "ned": "Netherlands", "sco": "Scotland",
           "usa": "USA", "ind": "India", "ita": "Italy", "irn": "Iran", "kor": "South Korea",
           "korea": "South Korea", "pol": "Poland", "chn": "China", "fra": "France", "ger": "Germany",
           "arg": "Argentina", "mar": "Morocco", "tur": "Turkey", "turkiye": "Turkey", "t\u00fcrkiye": "Turkey",
           "rus": "Russia", "ukr": "Ukraine", "mex": "Mexico", "col": "Colombia", "tha": "Thailand",
           "egy": "Egypt", "gha": "Ghana", "eng": "England", "ang": "Angola", "irq": "Iraq"}
# canonical name -> (iso2 for flag, iso3 code)
NATIONS = {"Australia": ("au", "AUS"), "Brazil": ("br", "BRA"), "Canada": ("ca", "CAN"), "Spain": ("es", "ESP"),
           "Finland": ("fi", "FIN"), "Indonesia": ("id", "IDN"), "Ireland": ("ie", "IRL"),
           "Japan": ("jp", "JPN"), "Netherlands": ("nl", "NED"), "Scotland": ("gb-sct", "SCO"),
           "USA": ("us", "USA"), "India": ("in", "IND"), "Italy": ("it", "ITA"), "Iran": ("ir", "IRN"),
           "South Korea": ("kr", "KOR"), "Poland": ("pl", "POL"), "China": ("cn", "CHN"),
           "France": ("fr", "FRA"), "Germany": ("de", "GER"), "Argentina": ("ar", "ARG"),
           "Morocco": ("ma", "MAR"), "Turkey": ("tr", "TUR"), "Russia": ("ru", "RUS"),
           "Ukraine": ("ua", "UKR"), "Mexico": ("mx", "MEX"), "Colombia": ("co", "COL"),
           "Thailand": ("th", "THA"), "Egypt": ("eg", "EGY"), "Ghana": ("gh", "GHA"),
           "England": ("gb-eng", "ENG"), "Angola": ("ao", "ANG"), "Iraq": ("iq", "IRQ")}


def canon(name):
    n = (name or "").strip()
    return ALIASES.get(n.lower(), n)


def flag(name):
    iso = NATIONS.get(name)
    return (f"https://flagcdn.com/w80/{iso[0]}.png", iso[1]) if iso else (None, None)


def load(fn):
    p = os.path.join(API, fn)
    return (json.load(open(p, encoding="utf-8")), p) if os.path.exists(p) else (None, p)


def rows_key(d):
    if isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return k
    return None


def save(d, p):
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def main():
    changes = collections.Counter()
    md, mp = load("matches.json")
    td, tp = load("teams.json")
    if md is None:
        sys.exit("api/matches.json not found")
    ms = md["matches"]
    old_ids = {}
    if td is not None and rows_key(td):
        for t in td[rows_key(td)]:
            old_ids.setdefault((canon(t["name"]), t.get("category")), t.get("id"))
    for m in ms:
        for side in ("home_team", "away_team"):
            c = canon(m[side])
            if c != m[side]:
                changes["names"] += 1
            m[side] = c
            logo, code = flag(c)
            m[side.replace("_team", "_code")] = code
            m[side.replace("_team", "_logo")] = logo
        if not m.get("fetched_at"):
            m["fetched_at"] = md.get("updated_at")
            changes["fetched_at"] += 1
        cat = m.get("category") or ""
        m.setdefault("sport", "football" if cat.endswith("football") else cat)
        m.setdefault("competition", m.get("source_name"))
        m.setdefault("date_utc", None)
        m.setdefault("venue", None)
        m.setdefault("is_stale", False)
        m.setdefault("source_updated_at", m.get("fetched_at"))
    md["matches_count"] = len(ms)
    save(md, mp)
    # rebuild teams from matches (single source of truth)
    stats = {}
    for m in ms:
        for me, other, gf, ga in ((m["home_team"], m["away_team"], m.get("home_score"), m.get("away_score")),
                                  (m["away_team"], m["home_team"], m.get("away_score"), m.get("home_score"))):
            s = stats.setdefault((me, m.get("category")), dict(matches_played=0, wins=0, draws=0, losses=0, goals_for=0, goals_against=0))
            if m.get("status") == "finished" and gf is not None and ga is not None:
                s["matches_played"] += 1
                s["goals_for"] += gf
                s["goals_against"] += ga
                s["wins"] += gf > ga
                s["draws"] += gf == ga
                s["losses"] += gf < ga
    teams = []
    for (name, cat), s in sorted(stats.items(), key=lambda x: (str(x[0][1]), x[0][0])):
        logo, code = flag(name)
        teams.append({"id": old_ids.get((name, cat)) or f"{cat}-{name.lower().replace(' ', '-')}", "name": name,
                      "category": cat, "code": code, "logo": logo, **s})
    if td is None:
        td = {"teams": teams}
    else:
        k = rows_key(td) or "teams"
        td[k] = teams
    td["teams_count"] = len(teams)
    save(td, tp)
    # standings: names only
    sd, sp = load("standings.json")
    if sd is not None and rows_key(sd):
        for r in sd[rows_key(sd)]:
            c = canon(r.get("team"))
            if c != r.get("team"):
                changes["standings_names"] += 1
            r["team"] = c
            r["logo"] = flag(c)[0]
        save(sd, sp)
    # leagues: remove exact duplicate names
    ld, lp = load("leagues.json")
    if ld is not None and rows_key(ld):
        k, seen, out = rows_key(ld), set(), []
        for r in ld[k]:
            key = (r.get("name", "").lower(), r.get("category"))
            if key in seen:
                changes["leagues_dups"] += 1
                continue
            seen.add(key)
            out.append(r)
        ld[k] = out
        save(ld, lp)
    # index: complete categories + counts
    idd, ip = load("index.json")
    if idd is not None:
        cats = set(idd.get("categories", [])) | {m.get("category") for m in ms if m.get("category")}
        idd["categories"] = sorted(cats)
        idd["matches_count"] = len(ms)
        idd["teams_count"] = len(teams)
        save(idd, ip)
    print("clean OK:", dict(changes), "| matches", len(ms), "| teams", len(teams))


if __name__ == "__main__":
    main()
