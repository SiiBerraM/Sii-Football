"""مكتبة المراجع: الدول (أسماء ar/en/fr/es + أعلام + رموز ISO) + أسماء بديلة للبحث بالاسم.
المصدر: Wikidata (CC0) للأسماء والرموز، وflagcdn.com للأعلام. الإضافات اليدوية في reference/manual.json تتقدّم دائمًا.
لا يستبدل الملف القديم إن فشل الجلب أو رجع عددًا غير معقول."""
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "api", "reference")
MANUAL = os.path.join(ROOT, "reference", "manual.json")
UA = "Sii-Football/1.0 (https://github.com/SiiBerraM/Sii-Football)"
SPARQL = """SELECT ?c ?iso2 ?iso3 ?en ?ar ?fr ?es WHERE {
  ?c wdt:P297 ?iso2 .
  OPTIONAL { ?c wdt:P298 ?iso3 . }
  FILTER NOT EXISTS { ?c wdt:P576 ?end . }
  ?c rdfs:label ?en . FILTER(LANG(?en) = "en")
  OPTIONAL { ?c rdfs:label ?ar . FILTER(LANG(?ar) = "ar") }
  OPTIONAL { ?c rdfs:label ?fr . FILTER(LANG(?fr) = "fr") }
  OPTIONAL { ?c rdfs:label ?es . FILTER(LANG(?es) = "es") }
}"""

# دول كرة القدم التي ليست في ISO (أعلام flagcdn الفرعية). أسماؤها يدوية وموثوقة.
HOME = [
    ("gb-eng", "England", "إنجلترا", "Angleterre", "Inglaterra"),
    ("gb-sct", "Scotland", "اسكتلندا", "Écosse", "Escocia"),
    ("gb-wls", "Wales", "ويلز", "Pays de Galles", "Gales"),
    ("gb-nir", "Northern Ireland", "أيرلندا الشمالية", "Irlande du Nord", "Irlanda del Norte"),
    ("es-ct", "Catalonia", "كاتالونيا", "Catalogne", "Cataluña"),
]
# أسماء شائعة في كرة القدم -> رمز الدولة (flagcdn/ISO2 صغير)
ALIASES = {
    "usa": "us", "united states of america": "us", "south korea": "kr", "korea republic": "kr", "north korea": "kp", "korea dpr": "kp",
    "ivory coast": "ci", "cote d'ivoire": "ci", "iran": "ir", "ir iran": "ir", "russia": "ru", "turkey": "tr", "turkiye": "tr",
    "czech republic": "cz", "czechia": "cz", "north macedonia": "mk", "macedonia": "mk", "cape verde": "cv", "cabo verde": "cv",
    "dr congo": "cd", "congo dr": "cd", "democratic republic of the congo": "cd", "congo": "cg", "republic of the congo": "cg",
    "bosnia & herzegovina": "ba", "bosnia and herzegovina": "ba", "china pr": "cn", "china": "cn", "chinese taipei": "tw", "taiwan": "tw",
    "hong kong": "hk", "macau": "mo", "eswatini": "sz", "swaziland": "sz", "myanmar": "mm", "burma": "mm", "timor-leste": "tl",
    "east timor": "tl", "uae": "ae", "united arab emirates": "ae", "syria": "sy", "vietnam": "vn", "laos": "la", "moldova": "md",
    "tanzania": "tz", "venezuela": "ve", "bolivia": "bo", "brunei": "bn", "palestine": "ps", "gambia": "gm", "the gambia": "gm",
    "curacao": "cw", "st. kitts and nevis": "kn", "st. lucia": "lc", "st. vincent and the grenadines": "vc", "saint kitts and nevis": "kn",
    "trinidad & tobago": "tt", "antigua & barbuda": "ag", "sao tome and principe": "st", "kyrgyz republic": "kg", "bosnia herzegovina": "ba", "bosnia-herzegovina": "ba", "us": "us", "united states": "us", "netherlands": "nl", "holland": "nl", "cape verde islands": "cv", "kyrgyzstan": "kg",
    "england": "gb-eng", "scotland": "gb-sct", "wales": "gb-wls", "northern ireland": "gb-nir", "catalonia": "es-ct", "kosovo": "xk",
}


def norm(s):
    """تطبيع للبحث: بلا تشكيل/نقاط/حالة أحرف، و& = and."""
    s = unicodedata.normalize("NFKD", str(s or "")).replace("&", " and ")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\u0600-\u06ff ]+", " ", s)).strip()


def flag(code):
    return {"png": "https://flagcdn.com/w80/%s.png" % code, "png_large": "https://flagcdn.com/w320/%s.png" % code,
            "svg": "https://flagcdn.com/%s.svg" % code}


def fetch():
    url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(SPARQL)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def parse(doc):
    out = {}
    for b in doc["results"]["bindings"]:
        v = lambda k: (b.get(k) or {}).get("value")
        iso2 = (v("iso2") or "").lower()
        if len(iso2) != 2 or iso2 in out:
            continue
        out[iso2] = {"code": iso2, "iso3": (v("iso3") or "").upper() or None, "wikidata": v("c").rsplit("/", 1)[-1],
                     "names": {"en": v("en"), "ar": v("ar"), "fr": v("fr"), "es": v("es")}}
    return out


def build(doc, manual):
    c = parse(doc)
    for code, en, ar, fr, es in HOME:
        c[code] = {"code": code, "iso3": None, "wikidata": None, "names": {"en": en, "ar": ar, "fr": fr, "es": es}, "kind": "football-nation"}
    for x in manual.get("countries", []):
        code = str(x["code"]).lower()
        base = c.get(code, {"code": code, "iso3": None, "wikidata": None, "names": {}, "kind": "manual"})
        base["names"].update({k: v for k, v in (x.get("names") or {}).items() if v})
        base["manual"] = True
        c[code] = base
    for code, x in c.items():
        x["flag"] = flag(code)
        x.setdefault("kind", "country")
    aliases = dict(ALIASES)
    aliases.update({norm(k): v.lower() for k, v in (manual.get("aliases") or {}).items()})
    lookup = {}
    for code, x in c.items():
        for n in x["names"].values():
            if n:
                lookup.setdefault(norm(n), code)
        if x.get("iso3"):
            lookup.setdefault(x["iso3"].lower(), code)
        lookup.setdefault(code, code)
    for a, code in aliases.items():
        if code in c:
            lookup[norm(a)] = code
    return c, lookup


def main(argv):
    manual = {}
    if os.path.exists(MANUAL):
        manual = json.load(open(MANUAL, encoding="utf-8"))
    if "--mock" in argv:
        doc = json.load(open(argv[argv.index("--mock") + 1], encoding="utf-8"))
    else:
        try:
            doc = fetch()
        except Exception as e:
            print("FETCH FAILED, keeping previous files:", e)
            return 0
    countries, lookup = build(doc, manual)
    if len(countries) < 200 and "--mock" not in argv:
        print("TOO FEW countries (%d), keeping previous files" % len(countries))
        return 0
    os.makedirs(OUT, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    attr = "Names: Wikidata (CC0). Flags: flagcdn.com. Football naming and home nations: Sii-Football."
    json.dump({"project": "Sii-Football", "updated_at": now, "attribution": attr, "count": len(countries),
               "countries": sorted(countries.values(), key=lambda x: x["names"].get("en") or x["code"])},
              open(os.path.join(OUT, "countries.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"project": "Sii-Football", "updated_at": now, "note": "اسم أو اختصار (بعد التطبيع) -> رمز الدولة. للإكمال عند نقص المعلومات.",
               "lookup": dict(sorted(lookup.items()))},
              open(os.path.join(OUT, "lookup.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    missing = [c["code"] for c in countries.values() if not c["names"].get("ar")]
    json.dump({"project": "Sii-Football", "updated_at": now, "attribution": attr,
               "files": {"countries": "/api/reference/countries.json", "lookup": "/api/reference/lookup.json"},
               "counts": {"countries": len(countries), "lookup_keys": len(lookup), "without_arabic_name": len(missing)}},
              open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("reference OK: countries", len(countries), "| lookup", len(lookup), "| without Arabic:", missing[:20])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
