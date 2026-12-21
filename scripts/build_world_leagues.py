#!/usr/bin/env python3
"""Names of national football leagues per country, from Wikidata (CC0).
Names only (no clubs, no logos): clubs/crests are added elsewhere only when a provider verifies them.
Keeps the old file if the fetch fails or looks wrong."""
import json, os, urllib.request, urllib.parse, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs/api/reference/leagues-world.json")
UA = "Sii-Football/1.0 (https://github.com/SiiBerraM/Sii-Football)"
HOME_QID = {"Q21": "gb-eng", "Q22": "gb-sct", "Q25": "gb-wls", "Q26": "gb-nir", "Q5705": "es-ct"}
Q = """SELECT ?l ?c ?en ?ar ?fr ?es ?sl WHERE {
  ?l wdt:P31/wdt:P279* wd:Q15991303 ; wdt:P17 ?c ; wikibase:sitelinks ?sl .
  FILTER(?sl >= 6)
  FILTER NOT EXISTS { ?l wdt:P576 ?end . }
  FILTER NOT EXISTS { ?l wdt:P582 ?end2 . }
  ?l rdfs:label ?en . FILTER(LANG(?en) = "en")
  OPTIONAL { ?l rdfs:label ?ar . FILTER(LANG(?ar) = "ar") }
  OPTIONAL { ?l rdfs:label ?fr . FILTER(LANG(?fr) = "fr") }
  OPTIONAL { ?l rdfs:label ?es . FILTER(LANG(?es) = "es") }
}"""
def fetch():
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": Q, "format": "json"}).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)["results"]["bindings"]
def main(rows=None):
    rows = rows if rows is not None else fetch()
    cs = json.load(open(os.path.join(ROOT, "docs/api/reference/countries.json"), encoding="utf-8"))["countries"]
    by = {c["wikidata"]: c["code"] for c in cs if c.get("wikidata")}; by.update(HOME_QID)
    v = lambda r, k: r[k]["value"] if k in r else None
    res = {}
    for r in rows:
        cq = v(r, "c").rsplit("/", 1)[-1]; code = by.get(cq)
        if not code: continue
        lq = v(r, "l").rsplit("/", 1)[-1]
        names = {k: v(r, k) for k in ("en", "ar", "fr", "es") if v(r, k)}
        if any(w in (names.get("en", "") + names.get("ar", "")).lower() for w in ("women", "سيدات", "féminin", "femenin", "youth", "reserve", "u-21", "u21")): continue
        d = res.setdefault(code, {})
        if lq not in d or int(v(r, "sl")) > d[lq]["sitelinks"]:
            d[lq] = {"wikidata": lq, "names": names, "sitelinks": int(v(r, "sl"))}
    out = {}
    for k, d in res.items():
        seen, lst = set(), []
        for x in sorted(d.values(), key=lambda x: -x["sitelinks"]):
            key = x["names"].get("ar") or x["names"]["en"]
            if key in seen: continue
            seen.add(key); lst.append(x)
        out[k] = lst[:4]
    if len(out) < 20:
        print("suspicious result, keeping old file:", len(out)); return 1
    json.dump({"project": "Sii-Football", "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "attribution": "League names: Wikidata (CC0). Names only: clubs and logos are shown only when a provider verifies them.",
               "countries": out}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("countries", len(out), "leagues", sum(len(x) for x in out.values()))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
