import re, sys, json, html, hashlib
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
URL = "https://ibsablindeuro2026.com/en/the-results/"
P = "api/matches.json"
COMP = "IBSA European Blind Football Championships 2026"
LABEL = r"(Group match: Group [A-Z]|Final Phase: [A-Z0-9\-]+(?: [A-Z0-9\-]+)*?(?= [A-Z][a-zäöüéïçğşı]))"
RX = re.compile(r"^(\d{1,2}) august → (\d{1,2})h(\d{2})? " + LABEL + r" ([^\d—–]+?) (\d+) – (\d+) ([^\d—–]+?)\s*(?:Voir le match|—|\d+′|#|$)")

def page():
    t = urlopen(Request(URL, headers={"User-Agent": "SiiFootballBot/1.0"}), timeout=25).read().decode("utf-8", "ignore")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))

def nice(lab):
    l = lab.replace("Final Phase: ", "").strip()
    if l.upper().startswith("PLACEMENT MATCH"):
        return "Quarter-final"
    if l.lower().startswith("group match"):
        return l.split(": ", 1)[1]
    return l.title().replace("Th ", "th ").replace("Rd ", "rd ")

def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, seen, bad = [], set(), []
    for c in re.split(r"(?=\b\d{1,2} august →)", page(), flags=re.I):
        c = c.strip()
        if not re.match(r"\d{1,2} august →", c, re.I):
            continue
        m = RX.match(c)
        if not m:
            bad.append(c[:90]); continue
        d, hh, mm, lab, h, hs, as_, a = m.groups()
        h, a = h.strip(), a.strip()
        key = (d, hh, h, a)
        if key in seen:
            continue
        seen.add(key)
        loc = datetime(2026, 8, int(d), int(hh), int(mm or 0))
        utc = loc - timedelta(hours=2)
        rid = hashlib.sha1(f"{loc.date()}|{h}|{a}".encode()).hexdigest()[:10]
        rows.append({"match_id": "ibsaeuro-" + rid, "category": "blind-football", "sport": "football",
            "competition": COMP, "round": nice(lab), "date_utc": utc.strftime("%Y-%m-%dT%H:%M:00Z"),
            "kickoff_local": loc.strftime("%H:%M"), "timezone_local": "Europe/Paris (UTC+2)",
            "status": "finished", "home_team": h, "away_team": a, "home_score": int(hs), "away_score": int(as_),
            "venue": "Strasbourg, France", "source_name": "ibsa-european-championships-2026", "source_url": URL,
            "fetched_at": now, "is_stale": False, "source_updated_at": now})
    print("rows:", len(rows), "| unmatched:", len(bad))
    for b in bad[:8]: print("  UNMATCHED:", b)
    print(json.dumps(rows[:2], ensure_ascii=False, indent=1))
    if "--write" in sys.argv and rows:
        dd = json.load(open(P, encoding="utf-8"))
        dd["matches"] = [x for x in dd["matches"] if not str(x.get("match_id", "")).startswith("ibsaeuro-")] + rows
        dd["matches_count"] = len(dd["matches"])
        json.dump(dd, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("written, total:", dd["matches_count"])

if __name__ == "__main__":
    main()
