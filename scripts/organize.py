import json, os, re
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATCHES = os.path.join(BASE, "api", "matches.json")
CATALOG = os.path.join(BASE, "api", "catalog.json")

SPORTS = {"football": "Football", "para-football": "Para Football", "basketball": "Basketball",
          "hockey": "Hockey", "handball": "Handball", "rugby": "Rugby",
          "volleyball": "Volleyball", "cricket": "Cricket"}
FD = {"premier-league": ("Premier League", "England"), "la-liga": ("La Liga", "Spain"),
      "serie-a": ("Serie A", "Italy"), "bundesliga": ("Bundesliga", "Germany"),
      "ligue-1": ("Ligue 1", "France"), "champions-league": ("UEFA Champions League", "Europe"),
      "brasileirao-serie-a": ("Brasileirão Série A", "Brazil"), "championship": ("EFL Championship", "England"),
      "european-championship": ("UEFA European Championship", "Europe"), "eredivisie": ("Eredivisie", "Netherlands"),
      "primeira-liga": ("Primeira Liga", "Portugal"), "world-cup": ("FIFA World Cup", "World")}
PARA = {"blind-football": "Blind Football (IBSA)", "amputee-football": "Amputee Football (WAFF)",
        "cp-football": "CP Football (IFCPF)"}
PARA_COMP = {"ibsa-world-championships": "IBSA World Championships", "waff-world-cup": "WAFF World Cup",
             "IFCPF Tournament Standings & Matches (View 121)": "IFCPF Tournament"}


# سياسة الثقة: لا يُنشر في الواجهة العامة إلا ما جاء من مصدر رسمي/مرخّص وموثّق.
TRUSTED = ("football-data.org", "IFCPF", "ibsa-world-championships", "Manual")


def trusted(m):
    return str(m.get("source_name") or "").startswith(TRUSTED)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-") or "unknown"


def pretty(s):
    return " ".join(w.capitalize() for w in re.sub(r"[-_]+", " ", str(s or "")).split())


def classify(m):
    cat = str(m.get("category") or m.get("sport") or "").lower()
    comp = str(m.get("competition") or "")
    if cat in PARA:
        name = PARA_COMP.get(comp) or (comp if " " in comp else pretty(comp))
        return "para-football", f"para-football:{slug(comp)}", name, None, PARA[cat]
    if str(m.get("match_id", "")).startswith("fd-") and comp in FD:
        name, country = FD[comp]
        return "football", f"football:{comp}", name, country, None
    sport = cat if cat in SPORTS else slug(cat)
    country = m.get("country")
    name = comp or pretty(sport)
    if country and country not in ("World", "Europe") and country.lower() not in name.lower():
        name = f"{name} ({country})"
    cid = f"{sport}:{slug(country)}-{slug(comp)}" if country else f"{sport}:{slug(comp)}"
    return sport, cid, name, country, None


def main():
    with open(MATCHES, encoding="utf-8") as f:
        mdata = json.load(f)
    dup = {"football:england-premier-league", "football:england-championship", "football:spain-la-liga",
           "football:italy-serie-a", "football:germany-bundesliga", "football:france-ligue-1",
           "football:netherlands-eredivisie", "football:portugal-primeira-liga", "football:brazil-serie-a"}
    mdata["matches"] = [m for m in mdata.get("matches", []) if trusted(m)
                        and not (str(m.get("match_id", "")).startswith("hl-") and classify(m)[1] in dup)]
    mdata["matches_count"] = len(mdata["matches"])
    sports = {}
    for m in mdata.get("matches", []):
        sid, cid, cname, country, disc = classify(m)
        m["sport_id"], m["sport_name"] = sid, SPORTS.get(sid, pretty(sid))
        m["competition_id"], m["competition_name"], m["country"] = cid, cname, country
        if disc:
            m["discipline"] = disc
        sp = sports.setdefault(sid, {"id": sid, "name": m["sport_name"], "competitions": {}})
        c = sp["competitions"].setdefault(cid, {"id": cid, "name": cname, "country": country,
                                                "discipline": disc, "matches": 0, "finished": 0, "upcoming": 0})
        c["matches"] += 1
        if m.get("status") == "finished":
            c["finished"] += 1
        elif m.get("status") == "scheduled":
            c["upcoming"] += 1
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    order = list(SPORTS)
    out = []
    for sid in sorted(sports, key=lambda x: order.index(x) if x in order else 99):
        sp = sports[sid]
        comps = sorted(sp["competitions"].values(), key=lambda c: -c["matches"])
        out.append({"id": sid, "name": sp["name"], "competitions_count": len(comps),
                    "matches_count": sum(c["matches"] for c in comps), "competitions": comps})
    mdata["updated_at"] = now
    with open(MATCHES, "w", encoding="utf-8") as f:
        json.dump(mdata, f, ensure_ascii=False, indent=2)
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump({"updated_at": now, "sports_count": len(out), "sports": out}, f, ensure_ascii=False, indent=2)
    for s in out:
        print(f'{s["name"]}: {s["competitions_count"]} competitions | {s["matches_count"]} matches')


if __name__ == "__main__":
    main()
