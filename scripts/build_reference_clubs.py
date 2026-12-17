"""الأندية والبطولات: أسماء ar/en/fr/es + رمز الدولة + معرّف Wikidata، بمطابقة دقيقة فقط.
القاعدة: لا تخمين. نقبل المطابقة إذا اتفقت الدولة (أو كان المرشح وحيدًا عند جهل الدولة). غير ذلك يُسجَّل كغامض ولا يُدخل.
الذاكرة: ما حُلّ سابقًا يُحفظ في clubs.json/competitions.json ولا يُعاد البحث عنه."""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_reference import norm, UA  # noqa: E402
import library  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, "docs", "api", "reference")
API = os.path.join(ROOT, "docs", "api")
CHUNK = 40
HOME_BASE = {"gb-eng": "gb", "gb-sct": "gb", "gb-wls": "gb", "gb-nir": "gb", "es-ct": "es"}
# دول بطولات football-data (ثابتة ومعروفة). الدولية بلا دولة وتُقبل بالمرشح الوحيد.
FD_COMP_COUNTRY = {"Premier League": "gb-eng", "Championship": "gb-eng", "Primera Division": "es", "Serie A": "it",
                   "Bundesliga": "de", "Ligue 1": "fr", "Eredivisie": "nl", "Primeira Liga": "pt", "Campeonato Brasileiro Série A": "br",
                   "UEFA Champions League": None, "European Championship": None, "FIFA World Cup": None}

Q_CLUB = """SELECT DISTINCT ?q ?c ?iso2 ?sl ?en ?ar ?fr ?es WHERE {
  VALUES ?q { %s }
  ?c (rdfs:label|skos:altLabel) ?q .
  ?c wdt:P31/wdt:P279* wd:Q476028 .
  OPTIONAL { ?c wdt:P17 ?k . ?k wdt:P297 ?iso2 . }
  ?c wikibase:sitelinks ?sl .
  ?c rdfs:label ?en . FILTER(LANG(?en) = "en")
  OPTIONAL { ?c rdfs:label ?ar . FILTER(LANG(?ar) = "ar") }
  OPTIONAL { ?c rdfs:label ?fr . FILTER(LANG(?fr) = "fr") }
  OPTIONAL { ?c rdfs:label ?es . FILTER(LANG(?es) = "es") }
}"""
Q_COMP = """SELECT DISTINCT ?q ?c ?iso2 ?sl ?en ?ar ?fr ?es WHERE {
  VALUES ?q { %s }
  ?c (rdfs:label|skos:altLabel) ?q .
  { ?c wdt:P641 wd:Q2736 . { ?c wdt:P31/wdt:P279* wd:Q13406554 } UNION { ?c wdt:P31/wdt:P279* wd:Q623109 } }
  UNION { ?c wdt:P31/wdt:P279* wd:Q15991303 }
  OPTIONAL { ?c wdt:P17 ?k . ?k wdt:P297 ?iso2 . }
  ?c wikibase:sitelinks ?sl .
  ?c rdfs:label ?en . FILTER(LANG(?en) = "en")
  OPTIONAL { ?c rdfs:label ?ar . FILTER(LANG(?ar) = "ar") }
  OPTIONAL { ?c rdfs:label ?fr . FILTER(LANG(?fr) = "fr") }
  OPTIONAL { ?c rdfs:label ?es . FILTER(LANG(?es) = "es") }
}"""


def jl(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def sparql(query):
    data = urllib.parse.urlencode({"query": query, "format": "json"}).encode()
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=data,
                                 headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def lit(s):
    return json.dumps(s, ensure_ascii=False) + "@en"


COMP_VARIANTS = {"Primera Division": ["Primera División", "La Liga"], "Championship": ["EFL Championship"],
                 "European Championship": ["UEFA European Championship"], "Brasileiro Série A": ["Campeonato Brasileiro Série A"]}
DEMONYMS = {"english", "german", "deutsche", "spanish", "italian", "french", "dutch", "portuguese", "brazilian", "netherlands",
            "spain", "italy", "germany", "france", "portugal", "brazil", "england"}
STOP = {"fc", "cf", "afc", "sk", "fk"}


def variants(name, cc):
    """صيغ كتابة محتملة للاسم نفسه (بلا تخمين هوية): الأصل، بلا FC/CF، بنقاط F.C.، وبلا الكلمة الأولى (English Premier League)."""
    v = [name]
    toks = name.split()
    low = [t.lower() for t in toks]
    if len(toks) > 1 and any(t in STOP for t in low):
        v.append(" ".join(t for t, l in zip(toks, low) if l not in STOP))
    v.append(" ".join({"FC": "F.C.", "CF": "C.F.", "AFC": "A.F.C."}.get(t, t) for t in toks))
    if cc and len(toks) >= 2 and low[0] in DEMONYMS:
        v.append(" ".join(toks[1:]))
    v += COMP_VARIANTS.get(name, [])
    out = []
    for x in v:
        if x and x not in out:
            out.append(x)
    return out


def collect(lib):
    """الأندية والبطولات من بياناتنا الموثوقة. كل عنصر: {name, cc} حيث cc رمز الدولة أو None."""
    clubs, comps = {}, {}

    def add(d, name, cc):
        name = (name or "").strip()
        if name:
            d.setdefault((norm(name), cc), {"name": name, "cc": cc})

    def cc_of(country_name):
        c = lib.resolve(country_name) if country_name else None
        return c["code"] if c else None

    fd = (jl(os.path.join(API, "football", "teams.json"), {}) or {}).get("competitions") or {}
    for code, c in fd.items():
        nm = c.get("competition") if isinstance(c.get("competition"), str) else code
        if nm in FD_COMP_COUNTRY:
            add(comps, nm, FD_COMP_COUNTRY[nm])
        if code in ("CL", "EC", "WC"):
            pass
        for t in c.get("teams") or []:
            if code in ("EC", "WC"):
                continue  # منتخبات
            for n in (t.get("name"), t.get("shortName")):
                add(clubs, n, cc_of((t.get("area") or {}).get("name")))
    for t in (jl(os.path.join(API, "openfootball", "teams.json"), {}) or {}).get("teams", []):
        add(clubs, t.get("name"), cc_of(t.get("country")))
    for l in (jl(os.path.join(API, "openfootball", "leagues.json"), {}) or {}).get("leagues", []):
        n = (l.get("name") or "").rsplit(" ", 1)[0] if l.get("season") else l.get("name")
        add(comps, n, cc_of(l.get("country")))
    return list(clubs.values()), list(comps.values())


def resolve(items, query, lib, cache, label):
    """يحلّ العناصر غير الموجودة في الذاكرة. يعيد (resolved, ambiguous, unresolved)."""
    done = {(norm(x["source_name"]), x.get("cc")) for x in cache}
    todo = [i for i in items if (norm(i["name"]), i["cc"]) not in done]
    allv = sorted({v for i in todo for v in variants(i["name"], i["cc"])})
    found = {}
    for k in range(0, len(allv), CHUNK):
        values = " ".join(lit(v) for v in allv[k:k + CHUNK])
        try:
            doc = sparql(query % values)
        except Exception as e:
            print(label, "chunk failed:", str(e)[:120])
            continue
        for b in doc["results"]["bindings"]:
            g = lambda key: (b.get(key) or {}).get("value")
            found.setdefault(norm(g("q")), {}).setdefault(g("c"), {
                "wikidata": g("c").rsplit("/", 1)[-1], "iso2": (g("iso2") or "").lower() or None, "sl": int(g("sl") or 0),
                "names": {"en": g("en"), "ar": g("ar"), "fr": g("fr"), "es": g("es")}})
        time.sleep(1.5)
    resolved, ambiguous, unresolved = list(cache), [], []
    for i in todo:
        cands = {}
        for v in variants(i["name"], i["cc"]):
            cands.update(found.get(norm(v)) or {})
        cands = list(cands.values())
        want = HOME_BASE.get(i["cc"], i["cc"]) if i["cc"] else None
        if want:
            cands = [c for c in cands if c["iso2"] == want]
        mode = "exact+country" if want else "unique"
        if len(cands) > 1:
            # الأول يُقبل فقط إذا طغى بوضوح على غيره (النادي الرئيسي مقابل فريق السيدات/الشباب): ≥10 مقالات و≥3 أضعاف الثاني
            cands.sort(key=lambda c: -c["sl"])
            if cands[0]["sl"] >= 10 and cands[0]["sl"] >= 3 * cands[1]["sl"]:
                cands, mode = cands[:1], mode + "+dominant"
        if len(cands) == 1:
            c = cands[0]
            resolved.append({"source_name": i["name"], "cc": i["cc"], "wikidata": c["wikidata"], "country_code": c["iso2"],
                             "names": {k: v for k, v in c["names"].items() if v}, "match": mode})
        elif len(cands) > 1:
            ambiguous.append({"name": i["name"], "cc": i["cc"], "candidates": [c["wikidata"] for c in cands]})
        else:
            unresolved.append({"name": i["name"], "cc": i["cc"]})
    return resolved, ambiguous, unresolved


def main():
    lib = library.load()
    if not lib:
        print("no countries library yet; run build_reference.py first")
        return 0
    clubs, comps = collect(lib)
    out = {}
    for label, items, q, fn in (("clubs", clubs, Q_CLUB, "clubs.json"), ("competitions", comps, Q_COMP, "competitions.json")):
        cache = (jl(os.path.join(REF, fn), {}) or {}).get("items", [])
        res, amb, unr = resolve(items, q, lib, cache, label)
        out[label] = (res, amb, unr)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        json.dump({"project": "Sii-Football", "updated_at": now, "attribution": "Names: Wikidata (CC0).", "count": len(res), "items": res},
                  open(os.path.join(REF, fn), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(label, "resolved", len(res), "ambiguous", len(amb), "unresolved", len(unr), "of", len(items))
    json.dump({"note": "لم تُدخل: غامضة (أكثر من مرشح) أو غير موجودة. لا تُخمَّن.",
               "clubs": {"ambiguous": out["clubs"][1], "unresolved": out["clubs"][2]},
               "competitions": {"ambiguous": out["competitions"][1], "unresolved": out["competitions"][2]}},
              open(os.path.join(REF, "review.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
