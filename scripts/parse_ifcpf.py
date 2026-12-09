import json, re, sys
from urllib.request import Request, urlopen
from datetime import datetime, timezone
BASE = "https://www.ifcpf.com"
IDS = [121]
P = "api/matches.json"

def get(u):
    return urlopen(Request(u, headers={"User-Agent": "SiiFootballBot/1.0"}), timeout=20).read().decode("utf-8", "ignore")

def txt(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()

def parse(tid):
    h = get(f"{BASE}/tournaments/view/{tid}")
    titles = [txt(x) for x in re.findall(r'class="[^"]*title[^"]*"[^>]*>(.*?)</', h, flags=re.S)]
    out = []
    for rnd in re.split(r'<li class="match-round-item">', h)[1:]:
        label = txt(re.search(r'match-round-label">(.*?)<', rnd, flags=re.S).group(1))
        for it in re.findall(r'<li class="match-item">(.*?)</li>', rnd, flags=re.S):
            g = lambda c: (re.search(r'class="%s">(.*?)</span>' % c, it, flags=re.S) or [None, ""])[1]
            mid = re.search(r'/tournaments/match/(\d+)', it).group(1)
            date = re.search(r"\d{4}-\d{2}-\d{2}", g("match-date")).group(0)
            teams = [t.strip() for t in txt(g("match-teams")).split(" - ")]
            sc = re.search(r"(\d+)\s*-\s*(\d+)", g("match-result"))
            tm = re.search(r"\d{1,2}:\d{2}", g("match-time"))
            out.append({"id": mid, "round": label, "date": date, "teams": teams, "score": sc.groups() if sc else None,
                        "time": tm.group(0) if tm else None,
                        "venue": txt(g("match-location")).replace("Stadium:", "").strip() or None,
                        "referee": txt(g("match-referee")).replace("Referee:", "").strip() or None})
    return titles, out

if __name__ == "__main__":
    rows = []
    for tid in IDS:
        titles, ms = parse(tid)
        print("tournament", tid, "title candidates:", titles[:6], "| matches:", len(ms))
        for m in ms:
            if len(m["teams"]) != 2:
                continue
            fin = m["score"] is not None
            rows.append({"match_id": "ifcpf-" + m["id"], "category": "cp-football", "sport": "football",
                "competition": f"IFCPF Tournament {tid}", "round": m["round"],
                "date_utc": f'{m["date"]}T{m["time"] or "00:00"}:00Z', "kickoff_local": m["time"],
                "status": "finished" if fin else "scheduled",
                "home_team": m["teams"][0], "away_team": m["teams"][1],
                "home_score": int(m["score"][0]) if fin else None, "away_score": int(m["score"][1]) if fin else None,
                "venue": m["venue"], "referee": m["referee"],
                "source_name": "IFCPF", "source_url": f'{BASE}/tournaments/match/{m["id"]}',
                "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "is_stale": False,
                "source_updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print("rows:", len(rows)); print(json.dumps(rows[:2], ensure_ascii=False, indent=1))
    if "--write" in sys.argv and rows:
        d = json.load(open(P, encoding="utf-8"))
        d["matches"] = [x for x in d["matches"] if not str(x.get("match_id", "")).startswith("ifcpf-")] + rows
        d["matches_count"] = len(d["matches"])
        json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("written, total:", d["matches_count"])
