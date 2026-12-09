import json, re, sys, html
from urllib.request import Request, urlopen
from datetime import datetime, timezone
BASE = "https://www.ifcpf.com"
P = "api/matches.json"
MIN_YEAR = 2024  # أقدم سنة تُستورد

def get(u):
    return urlopen(Request(u, headers={"User-Agent": "SiiFootballBot/1.0"}), timeout=20).read().decode("utf-8", "ignore")

def txt(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()

def listing():
    h = get(f"{BASE}/tournaments")
    out = []
    for b in re.split(r'<li class="tour-item">', h)[1:]:
        i = re.search(r"/tournaments/view/(\d+)", b)
        if not i:
            continue
        infos = [txt(x) for x in re.findall(r'class="tour-info-item">(.*?)</li>', b, flags=re.S)]
        dates = re.findall(r"\d{4}-\d{2}-\d{2}", " ".join(infos))
        alt = re.search(r'alt="([^"]*)"', b)
        country = infos[0] if infos else ""
        year = (dates[0][:4] if dates else "")
        name = html.unescape(alt.group(1)).strip() if alt and alt.group(1).strip() else f"IFCPF {country} {year}".strip()
        out.append({"id": int(i.group(1)), "country": country, "start": dates[0] if dates else None,
                    "end": dates[-1] if dates else None, "name": name})
    return out

def parse(tid):
    h = get(f"{BASE}/tournaments/view/{tid}")
    out = []
    for rnd in re.split(r'<li class="match-round-item">', h)[1:]:
        label = txt(re.search(r'match-round-label">(.*?)<', rnd, flags=re.S).group(1))
        for it in re.findall(r'<li class="match-item">(.*?)</li>', rnd, flags=re.S):
            g = lambda c: (re.search(r'class="%s">(.*?)</span>' % c, it, flags=re.S) or [None, ""])[1]
            try:
                mid = re.search(r'/tournaments/match/(\d+)', it).group(1)
                date = re.search(r"\d{4}-\d{2}-\d{2}", g("match-date")).group(0)
            except AttributeError:
                continue
            teams = [t.strip() for t in txt(g("match-teams")).split(" - ")]
            sc = re.search(r"(\d+)\s*-\s*(\d+)", g("match-result"))
            tm = re.search(r"\d{1,2}:\d{2}", g("match-time"))
            out.append({"id": mid, "round": label, "date": date, "teams": teams, "score": sc.groups() if sc else None,
                        "time": tm.group(0) if tm else None,
                        "venue": txt(g("match-location")).replace("Stadium:", "").strip() or None,
                        "referee": txt(g("match-referee")).replace("Referee:", "").strip() or None})
    return out

def groups(tid):
    h = get(f"{BASE}/tournaments/view/{tid}")
    out = []
    for gi in re.split(r'<li class="group-item">', h)[1:]:
        t = re.search(r'class="group-title">(.*?)</span>', gi, flags=re.S)
        if not t:
            continue
        title, pos = txt(t.group(1)), 0
        for row in re.split(r'<span class="group-row">', gi)[1:]:
            tm = re.search(r'class="rank-team">(.*?)</span>', row, flags=re.S)
            if not tm:
                continue
            nums = [int(x) for x in re.findall(r'class="group-cell is-no">\s*(?:<span class="group-mp">)?\s*(\d+)', row)]
            if len(nums) < 5:
                continue
            pos += 1
            out.append({"group": title, "position": pos, "team": txt(tm.group(1)),
                        "played": nums[0], "won": nums[1], "drawn": nums[2], "lost": nums[3], "points": nums[4]})
    return out

if __name__ == "__main__":
    rows, srows, now = [], [], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tours = [t for t in listing() if t["start"] and int(t["start"][:4]) >= MIN_YEAR]
    print("tournaments:", len(tours))
    for t in tours:
        try:
            for r in groups(t["id"]):
                srows.append({"position": r["position"], "team": r["team"], "category": "cp-football", "group": r["group"],
                    "competition": t["name"], "tournament_id": t["id"], "played": r["played"], "won": r["won"],
                    "drawn": r["drawn"], "lost": r["lost"], "points": r["points"], "source_name": "IFCPF",
                    "source_url": f'{BASE}/tournaments/view/{t["id"]}', "fetched_at": now})
        except Exception as e:
            print("groups skip", t["id"], e)
        try:
            ms = parse(t["id"])
        except Exception as e:
            print("skip", t["id"], e); continue
        print(t["id"], t["name"], "|", len(ms))
        for m in ms:
            if len(m["teams"]) != 2:
                continue
            fin = m["score"] is not None
            rows.append({"match_id": "ifcpf-" + m["id"], "category": "cp-football", "sport": "football",
                "competition": t["name"], "tournament_id": t["id"], "country": t["country"], "round": m["round"],
                "date_utc": f'{m["date"]}T{m["time"] or "00:00"}:00Z', "kickoff_local": m["time"],
                "status": "finished" if fin else "scheduled",
                "home_team": m["teams"][0], "away_team": m["teams"][1],
                "home_score": int(m["score"][0]) if fin else None, "away_score": int(m["score"][1]) if fin else None,
                "venue": m["venue"], "referee": m["referee"],
                "source_name": "IFCPF", "source_url": f'{BASE}/tournaments/match/{m["id"]}',
                "fetched_at": now, "is_stale": False, "source_updated_at": now})
    print("rows:", len(rows), "| standings:", len(srows))
    if "--write" in sys.argv and rows:
        d = json.load(open(P, encoding="utf-8"))
        d["matches"] = [x for x in d["matches"] if not str(x.get("match_id", "")).startswith("ifcpf-")] + rows
        d["matches_count"] = len(d["matches"])
        json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("written, total:", d["matches_count"])
        if srows:
            sd = json.load(open("api/standings.json", encoding="utf-8"))
            sd["standings"] = [x for x in sd["standings"] if x.get("source_name") != "IFCPF"] + srows
            sd["standings_count"] = len(sd["standings"])
            json.dump(sd, open("api/standings.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print("standings written, total:", sd["standings_count"])
