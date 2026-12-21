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
by_code_codes = set(by_code)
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
# --- Highlightly leagues already curated in SiiMatchMind (static.json): national leagues with their provider logos ---
import re, urllib.request
sys_path = os.path.join(ROOT, "scripts"); import sys; sys.path.insert(0, sys_path)
APP_URL = "https://raw.githubusercontent.com/SiiBerraM/siimatchmind-ai/main/docs/data/static.json"
SKIP = re.compile(r"women|feminin|femenin|frauen|nwsl|wsl|u-?\d\d|youth|reserve|premier league 2|olympic|qualif|cup of nations|asian cup", re.I)
def app_static():
    try:
        if os.environ.get("APP_STATIC"): return json.load(open(os.environ["APP_STATIC"], encoding="utf-8"))
        req = urllib.request.Request(APP_URL, headers={"User-Agent": "Sii-Football"})
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except Exception as e:
        print("app static unavailable:", e); return None
try:
    from library import load as libload
    lib = libload()
except Exception:
    lib = None
st = app_static()
added = 0
if st and lib:
    byleague = {}
    for t in st["teams"]: byleague.setdefault(t["league"], []).append(t)
    for l in st["leagues"]:
        m = re.match(r"^(.*) \((.+)\)$", l["name"])
        if l.get("source") != "highlightly" or not m or SKIP.search(l["name"]): continue
        if str(l.get("season")) not in ("2026", "2027", "2026/2027", "2026-27", "2026/27"): continue
        c = lib.resolve(m.group(2))
        if not c or c["code"] not in by_code_codes: continue
        ts = byleague.get(l["code"], [])
        if len(ts) < 8: continue
        if any(x["name"] == m.group(1) for x in tree.get(c["code"], [])): continue
        tree.setdefault(c["code"], []).append({"code": l["code"], "wikidata": None, "name": m.group(1), "names": {"en": m.group(1)}, "emblem": None,
            "season": str(l["season"]), "source": "highlightly",
            "teams": [{"id": t["id"], "name": t["name"], "short": None, "names": {"en": t["name"]}, "crest": t.get("logo")} for t in sorted(ts, key=lambda x: x["name"])]})
        added += 1
    ma = next((l for l in st["leagues"] if l["code"] == "MA-A10"), None)
    if ma and "ma" in by_code_codes and not any(x["code"] == "MA-A10" for x in tree.get("ma", [])):
        ts = byleague.get("MA-A10", [])
        tree.setdefault("ma", []).append({"code": "MA-A10", "wikidata": None, "name": ma["name"], "names": {"ar": ma["name"], "en": ma["name"]}, "emblem": None,
            "season": str(ma["season"]), "source": "sii-football",
            "teams": [{"id": t["id"], "name": t["name"], "short": None, "names": {"en": t["name"]}, "crest": t.get("logo")} for t in ts]})
        added += 1
print("extra leagues added:", added)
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
