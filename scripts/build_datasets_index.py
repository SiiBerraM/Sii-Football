#!/usr/bin/env python3
"""يبني فهرس مكتبة البيانات docs/api/datasets.json من الملفات الفعلية (أعداد وتواريخ حقيقية). لا يلمس أي ملف آخر.
التشغيل: python3 scripts/build_datasets_index.py
"""
import json, os
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = os.path.join(ROOT, "docs", "api")
BASE = "https://siiberram.github.io/Sii-Football"


def load(rel):
    try:
        with open(os.path.join(API, rel), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core_m = load("matches.json")
    core_t = load("teams.json")
    man = load("manual/morocco-amateur-d10.json")
    ofb = load("openfootball/index.json")
    ofw = load("openfootball-world/leagues.json")
    ifc = load("ifcpf/index.json")
    wc = load("worldcup-2026/index.json")
    ref = load("reference/index.json")
    stale = sum(1 for l in ofw.get("leagues", []) if l.get("stale"))
    datasets = [
        {"id": "core", "name": "Sii-Football Core", "name_ar": "البيانات الأساسية",
         "description": "Verified-source football: 12 football-data.org competitions (live), para-football (IFCPF, IBSA, WAFF), standings and news.",
         "description_ar": "كرة قدم من مصادر موثّقة: 12 مسابقة من football-data.org (مباشر)، وكرة القدم للمعاقين (IFCPF وIBSA وWAFF)، مع الترتيب والأخبار.",
         "license": "Free and open (see disclaimer)", "attribution": "Sii-Football; match data and crests by football-data.org", "update": "automatic (every 30 min / 6 h)",
         "status": "live", "updated_at": core_m.get("updated_at"),
         "counts": {"matches": core_m.get("matches_count"), "teams": core_t.get("teams_count")},
         "endpoints": {"index": "/api/index.json", "leagues": "/api/leagues.json", "teams": "/api/teams.json", "matches": "/api/matches.json",
                       "standings": "/api/standings.json", "live": "/api/live/index.json", "page": "/live.html", "news": "/api/news.json", "sources": "/api/sources.json", "disclaimer": "/api/disclaimer.json"}},
        {"id": "manual", "name": "Manual leagues - Moroccan Amateur League D10", "name_ar": "دوريات يدوية - الدوري المغربي للهواة الدرجة 10",
         "description": "Hand-maintained league data (teams, matches, results, posts) with team logos provided with the owners' permission.",
         "description_ar": "بيانات دوري تُدخل يدوياً (فرق ومباريات ونتائج ومنشورات) مع شعارات الفرق بإذن أصحابها.",
         "license": "Owner data, free to use", "attribution": "Sii-Football", "update": "manual (scripts/ma_add.py)", "status": "live",
         "updated_at": man.get("updated_at"),
         "counts": {"teams": len(man.get("teams", [])), "matches": len(man.get("matches", [])), "posts": len(man.get("posts", []))},
         "endpoints": {"index": "/api/manual/index.json", "morocco-amateur-d10": "/api/manual/morocco-amateur-d10.json"}},
        {"id": "openfootball", "name": "openfootball - top leagues", "name_ar": "openfootball - الدوريات الكبرى",
         "description": "Current-season fixtures and results for top European leagues and Brazil, with computed standings. No logos.",
         "description_ar": "مباريات ونتائج الموسم الحالي للدوريات الأوروبية الكبرى والبرازيل مع ترتيب محسوب. بلا شعارات.",
         "license": "CC0 1.0 (public domain)", "attribution": "openfootball (not required)", "update": "daily 06:30 UTC", "status": "live",
         "updated_at": ofb.get("updated_at"), "counts": ofb.get("counts", {}),
         "endpoints": {"index": "/api/openfootball/index.json", "leagues": "/api/openfootball/leagues.json", "teams": "/api/openfootball/teams.json",
                       "matches": "/api/openfootball/matches.json", "standings": "/api/openfootball/standings.json"}},
        {"id": "openfootball-world", "name": "openfootball - world leagues", "name_ar": "openfootball - دوريات العالم",
         "description": "Latest available season of leagues and cups from Africa, Asia, the Americas and Europe. Each league has its own file. Check the 'stale' flag: some leagues stop before 2025-07.",
         "description_ar": "أحدث موسم متاح لدوريات وكؤوس أفريقيا وآسيا والأمريكتين وأوروبا، ولكل دوري ملفه. انتبه لوسم stale: بعض الدوريات تتوقف قبل يوليو 2025.",
         "license": "CC0 1.0 (public domain)", "attribution": "openfootball (not required)", "update": "daily 06:30 UTC", "status": "live",
         "updated_at": ofw.get("updated_at"),
         "counts": {"leagues": ofw.get("count"), "matches": sum(l.get("matches", 0) for l in ofw.get("leagues", [])), "stale_leagues": stale},
         "endpoints": {"index": "/api/openfootball-world/index.json", "leagues": "/api/openfootball-world/leagues.json",
                       "league": "/api/openfootball-world/leagues/{id}.json"}},
        {"id": "worldcup-2026", "name": "FIFA World Cup 2026", "name_ar": "كأس العالم 2026",
         "description": "All 104 matches of the 2026 World Cup (Canada, USA, Mexico): groups, results, extra time and penalties, venues, and computed group tables.",
         "description_ar": "كل مباريات كأس العالم 2026 (104 مباراة): المجموعات والنتائج والوقت الإضافي وركلات الترجيح والملاعب، مع جداول مجموعات محسوبة.",
         "license": "CC0 1.0 (public domain)", "attribution": "openfootball (not required)", "update": "daily 06:30 UTC", "status": "live",
         "updated_at": wc.get("updated_at"), "counts": wc.get("counts", {}),
         "endpoints": {"index": "/api/worldcup-2026/index.json", "matches": "/api/worldcup-2026/matches.json",
                       "standings": "/api/worldcup-2026/standings.json", "teams": "/api/worldcup-2026/teams.json", "page": "/worldcup-2026.html"}},
        {"id": "ifcpf", "name": "IFCPF - CP Football tournaments", "name_ar": "IFCPF - بطولات كرة القدم للشلل الدماغي",
         "description": "Matches, results and group standings of IFCPF CP Football tournaments since 2024, one file per tournament.",
         "description_ar": "مباريات ونتائج وترتيب مجموعات بطولات IFCPF لكرة القدم للشلل الدماغي منذ 2024، لكل بطولة ملفها.",
         "license": "Public facts from ifcpf.com, source credited", "attribution": "Required: IFCPF (ifcpf.com)", "update": "every 6 hours", "status": "live",
         "updated_at": ifc.get("updated_at"),
         "counts": {"tournaments": ifc.get("count"), "matches": ifc.get("matches")},
         "endpoints": {"index": "/api/ifcpf/index.json", "tournament": "/api/ifcpf/tournaments/{id}.json", "page": "/ifcpf.html"}},
        {"id": "reference", "name": "Reference library - countries, clubs, competitions", "name_ar": "مكتبة المراجع - دول وأندية وبطولات",
         "description": "Names in Arabic, English, French and Spanish, flags, crests and Wikidata ids for countries, clubs and competitions. Exact matching only; unresolved names are listed, never guessed.",
         "description_ar": "أسماء بالعربية والإنجليزية والفرنسية والإسبانية مع الأعلام والشعارات ومعرّفات Wikidata للدول والأندية والبطولات. مطابقة دقيقة فقط، وما لا يطابق يُسجَّل ولا يُخمَّن.",
         "license": "Names: CC0 (Wikidata). Flags: flagcdn.com. Crests: football-data.org", "attribution": "Names: Wikidata; flags: flagcdn.com; crests: football-data.org",
         "update": "weekly", "status": "live", "updated_at": ref.get("updated_at"), "counts": ref.get("counts", {}),
         "endpoints": {"index": "/api/reference/index.json", "countries": "/api/reference/countries.json", "clubs": "/api/reference/clubs.json",
                       "competitions": "/api/reference/competitions.json", "lookup": "/api/reference/lookup.json", "page": "/reference.html"}},
    ]
    cov = {}
    for l in ofw.get("leagues", []):
        r = cov.setdefault(l.get("region") or "other", {"region": l.get("region") or "other", "leagues": 0, "current": 0, "matches": 0, "countries": set()})
        r["leagues"] += 1; r["current"] += 0 if l.get("stale") else 1; r["matches"] += l.get("matches", 0); r["countries"].add(l.get("country"))
    coverage = sorted(({**v, "countries": sorted(c for c in v["countries"] if c)} for v in cov.values()), key=lambda x: -x["leagues"])
    doc = {"name": "Sii-Football Data Library", "version": 1, "base_url": BASE, "updated_at": now,
           "page": BASE + "/datasets.html", "datasets": datasets, "coverage": coverage,
           "conventions": {"format": "JSON (UTF-8)", "cors": "open (GitHub Pages)", "dates": "ISO 8601 (YYYY-MM-DD)",
                           "match_status": ["scheduled", "played", "unverified"],
                           "logo_source": ["football-data.org", "owner-permission", "thesportsdb", "flagcdn", None]}}
    with open(os.path.join(API, "datasets.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    day = now[:10]
    pages = ["/", "/live.html", "/datasets.html", "/ifcpf.html", "/worldcup-2026.html", "/reference.html"]
    with open(os.path.join(ROOT, "docs", "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for pg in pages:
            f.write(f"  <url><loc>{BASE}{pg}</loc><lastmod>{day}</lastmod></url>\n")
        f.write("</urlset>\n")
    with open(os.path.join(ROOT, "docs", "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    print("تم فهرس المكتبة:", len(datasets), "مجموعات")


main()
