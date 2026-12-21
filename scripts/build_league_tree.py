#!/usr/bin/env python3
"""Verified tree: country -> leagues -> clubs. Source: football-data.org only (crests are the
provider's own for that exact team id). Names (ar/fr/es) from the reference library; never guessed.
No flag is ever used as a club logo."""
import json, os, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f: return json.load(f)
DOMESTIC = ["PL", "ELC", "PD", "SA", "BL1", "FL1", "DED", "PPL", "BSA"]
fd = load("api/football/teams.json")["competitions"]
teams = {t.get("crest"): t for t in load("api/teams.json")["teams"] if t.get("crest") and t["category"] == "football"}
countries = {c["names"]["en"]: c for c in load("docs/api/reference/countries.json")["countries"]}
by_code = {c["code"]: c for c in countries.values()}
comps = {c["source_name"]: c for c in load("docs/api/reference/competitions.json")["items"]}
tree = {}
for code in DOMESTIC:
    comp = fd.get(code)
    if not comp or not comp.get("teams"): continue
    import collections
    cnt = collections.Counter(t["area"]["name"] for t in comp["teams"])
    area, k = cnt.most_common(1)[0]
    if k < 0.7 * len(comp["teams"]): continue  # not clearly single-country: skip, never guess
    c = countries.get(area) or {"Netherlands": by_code.get("nl")}.get(area)
    if not c: continue
    emblem = None
    for t in comp["teams"]:
        for r in t.get("runningCompetitions", []):
            if r.get("code") == code and r.get("emblem"): emblem = r["emblem"]
        if emblem: break
    cm = comps.get(comp["competition"]) or {}
    lg = {"code": code, "wikidata": cm.get("wikidata"), "name": comp["competition"], "names": cm.get("names") or {"en": comp["competition"]},
          "emblem": emblem, "season": "%s/%s" % (comp["season"]["startDate"][:4], comp["season"]["endDate"][:4]),
          "teams": []}
    for t in sorted(comp["teams"], key=lambda x: x["name"]):
        if not t.get("crest"): continue
        tm = teams.get(t["crest"]) or {}
        lg["teams"].append({"id": t["id"], "name": t["name"], "short": t.get("shortName"),
                            "names": tm.get("names") or {"en": t["name"]}, "crest": t["crest"]})
    tree.setdefault(c["code"], []).append(lg)
emblems = {}
for code, comp in fd.items():
    cm = comps.get(comp["competition"]) or {}
    if not cm.get("wikidata"): continue
    for t in comp.get("teams", []):
        for r in t.get("runningCompetitions", []):
            if r.get("code") == code and r.get("emblem"): emblems[cm["wikidata"]] = r["emblem"]
out = {"emblems": emblems, "project": "Sii-Football", "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
       "attribution": "Leagues, clubs and crests: football-data.org. Names: Wikidata (CC0).",
       "policy": "Only verified data. No logo is shown unless the provider supplies it for that exact team.",
       "countries": tree}
os.makedirs(os.path.join(ROOT, "docs/api/reference"), exist_ok=True)
with open(os.path.join(ROOT, "docs/api/reference/league-tree.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("countries", len(tree), "leagues", sum(len(v) for v in tree.values()), "clubs", sum(len(l["teams"]) for v in tree.values() for l in v))
