#!/usr/bin/env python3
"""كأس العالم 2026 من openfootball/worldcup (CC0). المخرجات: docs/api/worldcup-2026/*.json"""
import json, os, re, sys
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "api", "worldcup-2026")
RAW = "https://raw.githubusercontent.com/openfootball/worldcup/master/2026--canada-usa-mexico/"
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def get(name):
    local = os.environ.get("WC_LOCAL")
    if local:
        return open(os.path.join(local, name), encoding="utf-8").read()
    return urlopen(Request(RAW + name, headers={"User-Agent": "SiiFootballBot/1.0"}), timeout=30).read().decode("utf-8")


MATCH = re.compile(r"^\s*(?:\((\d+)\)\s+)?(\d{1,2}):(\d{2})\s+UTC([+-]\d+)\s+(.+?)\s+(\d+)-(\d+)\s+(.*?)\s+@\s+(.+?)(?:\s+##.*)?\s*$")
EXTRA = re.compile(r"^(a\.e\.t\.\s*)?(?:\([^)]*\)\s*)?(?:,\s*)?(?:(\d+)-(\d+)\s*pen\.\s*)?(.+)$")
DATE = re.compile(r"^\s*(?:[A-Za-z]{3},?\s+)?([A-Za-z]{3})[a-z]*\s+(\d{1,2})\s*$")
STAGE = re.compile(r"^▪\s*(.+?)\s*$")


def parse(text, groups, default_year=2026):
    out, stage, day = [], None, None
    for raw in text.splitlines():
        line = raw.split("#")[0].rstrip() if not MATCH.match(raw) else raw
        s = STAGE.match(raw)
        if s and not raw.startswith("▪ Matchday"):
            stage, day = s.group(1), None
            continue
        d = DATE.match(raw)
        if d and d.group(1) in MON:
            day = (default_year, MON[d.group(1)], int(d.group(2)))
            continue
        m = MATCH.match(raw)
        if not m or not stage or not day:
            continue
        num, hh, mm, off, t1, g1, g2, rest, venue = m.groups()
        e = EXTRA.match(rest)
        if not e:
            continue
        aet, p1, p2, t2 = e.groups()
        local = datetime(day[0], day[1], day[2], int(hh), int(mm))
        utc = local - timedelta(hours=int(off))
        out.append({"match_id": f"wc2026-{num}" if num else None, "number": int(num) if num else None, "stage": stage,
                    "date_utc": utc.strftime("%Y-%m-%dT%H:%MZ"), "local_time": f"{hh.zfill(2)}:{mm}", "utc_offset": int(off),
                    "home_team": t1.strip(), "away_team": t2.strip(), "home_score": int(g1), "away_score": int(g2),
                    "extra_time": bool(aet), "penalties": [int(p1), int(p2)] if p1 else None,
                    "venue": venue.strip(), "status": "played"})
    return out


def main():
    cup, fin = get("cup.txt"), get("cup_finals.txt")
    groups = {}
    for ln in cup.splitlines():
        g = re.match(r"^Group ([A-L])\s*\|\s*(.+)$", ln)
        if g:
            groups[g.group(1)] = [t.strip() for t in re.split(r"\s{2,}|\t", g.group(2).strip()) if t.strip()]
    matches = parse(cup, groups) + parse(fin, groups)
    # أرقام مباريات دور المجموعات: ترتيب زمني 1..72
    gs = sorted([m for m in matches if m["stage"].startswith("Group")], key=lambda m: m["date_utc"])
    for i, m in enumerate(gs, 1):
        m["number"] = m["number"] or i
        m["match_id"] = m["match_id"] or f"wc2026-{m['number']}"
        m["group"] = m["stage"].replace("Group ", "")
    matches.sort(key=lambda m: m["date_utc"])
    team_group = {t: g for g, ts in groups.items() for t in ts}
    table = {}
    for g, ts in groups.items():
        for t in ts:
            table[t] = {"group": g, "team": t, "played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0, "points": 0}
    for m in gs:
        h, a = table.get(m["home_team"]), table.get(m["away_team"])
        if not h or not a:
            continue
        for x, y, f, c in ((h, a, m["home_score"], m["away_score"]), (a, h, m["away_score"], m["home_score"])):
            x["played"] += 1; x["gf"] += f; x["ga"] += c
            if f > c: x["won"] += 1; x["points"] += 3
            elif f == c: x["drawn"] += 1; x["points"] += 1
            else: x["lost"] += 1
    standings = []
    for g in sorted(groups):
        rows = sorted((table[t] for t in groups[g]), key=lambda r: (-r["points"], -(r["gf"] - r["ga"]), -r["gf"], r["team"]))
        for i, r in enumerate(rows, 1):
            standings.append({**r, "position": i, "gd": r["gf"] - r["ga"]})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    teams = [{"team": t, "group": g} for g, ts in sorted(groups.items()) for t in ts]
    os.makedirs(OUT, exist_ok=True)
    meta = {"source": "openfootball/worldcup (CC0 1.0)", "source_url": "https://github.com/openfootball/worldcup", "updated_at": now}
    final = next((m for m in matches if m["stage"].lower() == "final"), None)
    doc = {"name": "FIFA World Cup 2026", "name_ar": "كأس العالم 2026", "hosts": ["Canada", "USA", "Mexico"], **meta,
           "counts": {"teams": len(teams), "groups": len(groups), "matches": len(matches)},
           "final": final,
           "standings_note": "Group tables are computed from results (points, goal difference, goals for, name); official FIFA tie-breakers are not applied.",
           "endpoints": {"matches": "/api/worldcup-2026/matches.json", "standings": "/api/worldcup-2026/standings.json", "teams": "/api/worldcup-2026/teams.json"}}
    for name, data in (("index", doc), ("matches", {**meta, "count": len(matches), "matches": matches}),
                       ("standings", {**meta, "note": doc["standings_note"], "standings": standings}), ("teams", {**meta, "teams": teams})):
        with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    print("worldcup-2026:", len(teams), "teams,", len(matches), "matches; final:", final and (final["home_team"], final["home_score"], final["away_score"], final["away_team"]))


main()
