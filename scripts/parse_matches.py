"""استخراج مباريات منظّمة (تاريخ، وقت، مرحلة، ملعب، نتيجة) من نصوص المصادر.

القاعدة: لكل مصدر محلّل خاص به، والمصدر الذي لا محلّل له لا يُنتج مباريات (لا تخمين).
التسجيل: كل بطولة معرَّفة في config/competitions.json (الاسم والموسم والمنطقة الزمنية).
"""
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
TEAM_ALIASES = {
    "korea": "South Korea", "korea republic": "South Korea", "republic of korea": "South Korea",
    "usa": "USA", "u.s.a.": "USA", "united states": "USA", "turkiye": "Türkiye", "turkey": "Türkiye",
    "ireland": "Ireland", "republic of ireland": "Ireland",
}


def load_competitions():
    try:
        with open(os.path.join(ROOT, "config", "competitions.json"), encoding="utf-8") as f:
            return json.load(f).get("competitions", [])
    except Exception:
        return []


def competition_for(url):
    for c in load_competitions():
        if url in (c.get("source_urls") or [c.get("source_url")]):
            return c
    return None


def norm_team(name):
    n = re.sub(r"\s+", " ", (name or "")).strip(" -–—.:|/")
    return TEAM_ALIASES.get(n.lower(), n)


def _utc(date, time, tz_hours):
    """date 'YYYY-MM-DD'، time 'HH:MM' بتوقيت المكان (tz_hours بالساعات، مثل 5.5)."""
    if not date or not time:
        return None
    try:
        local = datetime.strptime(date + " " + time, "%Y-%m-%d %H:%M")
        return (local - timedelta(hours=float(tz_hours or 0))).strftime("%Y-%m-%dT%H:%M:00Z")
    except Exception:
        return None


def _status(hs, as_, date_utc):
    if hs is not None and as_ is not None:
        return "finished"
    if date_utc and date_utc > datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:00Z"):
        return "scheduled"
    return "result_pending"


def _row(comp, item, home, away, date, time, hs=None, as_=None, stage=None, group=None, venue=None, no=None):
    home, away = norm_team(home), norm_team(away)
    d_utc = _utc(date, time, comp.get("tz"))
    key = "|".join([comp["slug"], date or "", home.lower(), away.lower()])
    return {
        "match_id": "sf-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12],
        "competition_slug": comp["slug"],
        "competition": comp["name"],
        "category": comp["category"],
        "season": comp.get("season"),
        "stage": stage,
        "group": group,
        "match_no": no,
        "date": date,
        "time": time,
        "timezone": comp.get("tz_label"),
        "date_utc": d_utc,
        "venue": venue,
        "home_team": home,
        "away_team": away,
        "home_score": hs,
        "away_score": as_,
        "status": _status(hs, as_, d_utc),
        "source_name": item.get("source_name"),
        "source_url": item.get("source_url"),
        "fetched_at": item.get("fetched_at"),
    }


# ---------- IFCPF (ifcpf.com/tournaments/view/N): قسم Matches ----------
IFCPF_STAGES = ["Group Stage", "Quarter Finals & 9-12th", "Semi-Finals & 9-12th", "Finals"]
IFCPF_ENTRY = re.compile(
    r"(?P<dow>Mon|Tue|Wed|Thu|Fri|Sat|Sun) (?P<d>\d{4}-\d{2}-\d{2}) (?P<hs>\d{1,2})-(?P<as>\d{1,2}) "
    r"(?P<h>.+?) - (?P<a>.+?) Stadium: (?P<venue>.+?) Referee: .+? Start: (?P<t>\d{1,2}:\d{2}) (?P<n>\d{1,3})(?= |$)")
IFCPF_GROUP = re.compile(r"Group ([A-Z]) mp w d l pts((?: [^\d]+? \d+ \d+ \d+ \d+ \d+)+)")


def parse_ifcpf(item, comp):
    text = item.get("full_text") or ""
    i0 = text.find("Matches Group Stage")
    if i0 < 0:
        return [], {}
    group_of = {}
    for g in IFCPF_GROUP.finditer(text[:i0]):
        for r in re.finditer(r"([A-Za-z][A-Za-z .'’-]*?) \d+ \d+ \d+ \d+ \d+", g.group(2)):
            group_of[norm_team(r.group(1))] = "Group " + g.group(1)
    body = text[i0:]
    stage_pos = [(m.start(), m.group(0)) for m in re.finditer("|".join(re.escape(s) for s in IFCPF_STAGES), body)]
    out = []
    for m in IFCPF_ENTRY.finditer(body):
        stage = [s for p, s in stage_pos if p <= m.start()][-1] if stage_pos else None
        home, away = norm_team(m.group("h")), norm_team(m.group("a"))
        grp = group_of.get(home) if stage == "Group Stage" else None
        t = m.group("t").zfill(5)
        out.append(_row(comp, item, home, away, m.group("d"), t, int(m.group("hs")), int(m.group("as")),
                        stage=stage, group=grp, venue=m.group("venue").strip(), no=int(m.group("n"))))
    return out, group_of


# ---------- IBSA الهند (blindfootball.in): جدول + نتائج + ترتيب ----------
def _ibsa_year(text):
    m = re.search(r"20\d{2}", text)
    return int(m.group(0)) if m else None


def parse_ibsa_india(item, comp):
    text = item.get("full_text") or ""
    year = int(comp.get("season") or 0) or _ibsa_year(text)
    sched = {}
    for day in re.finditer(r"Day (\d+) (\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]{3})[a-z]*(.*?)(?=Day \d+ \d{1,2}(?:st|nd|rd|th)? [A-Za-z]{3}|Finals & placement|Download Schedule)", text, re.S):
        mon = MONTHS.get(day.group(3).lower())
        if not mon:
            continue
        date = "%04d-%02d-%02d" % (year, mon, int(day.group(2)))
        clean = day.group(4).replace("\u25b6\ufe0f", " ").replace("\u25b6", " ").replace("Watch Live", " ")
        for f in re.finditer(r"([A-Z][A-Za-z .]+?) vs ([A-Z][A-Za-z .]+?) (\d{1,2}):(\d{2}) (am|pm)", clean):
            hh = int(f.group(3)) % 12 + (12 if f.group(5) == "pm" else 0)
            sched[(date, norm_team(f.group(1)), norm_team(f.group(2)))] = ("%02d:%s" % (hh, f.group(4)), int(day.group(1)))
    out = []
    i0 = text.find("Match Scores")
    i1 = text.find("Tournament Standings", i0)
    if i0 >= 0:
        parts = re.split(r"(\d{1,2} [A-Z][a-z]{2} 20\d{2})", text[i0:i1 if i1 > 0 else len(text)])
        for k in range(1, len(parts) - 1, 2):
            d = datetime.strptime(parts[k], "%d %b %Y").strftime("%Y-%m-%d")
            for m in re.finditer(r"([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)?)\s*[🏆🤝]?\s+vs\s+([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)?)\s*[🏆🤝]?\s+(\d+)\s*[–-]\s*(\d+)", parts[k + 1]):
                h, a = norm_team(m.group(1)), norm_team(m.group(2))
                t, day_no = sched.get((d, h, a), (None, None))
                out.append(_row(comp, item, h, a, d, t, int(m.group(3)), int(m.group(4)),
                                stage="Round robin" + (" – Day %d" % day_no if day_no else ""), venue=comp.get("location")))
    return out


def ibsa_india_standings(text):
    i0 = text.find("Tournament Standings")
    rows = []
    for m in re.finditer(r"(\d) ([A-Z][A-Za-z ]+?) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) ([+-]?\d+) (\d+)", text[i0:] if i0 >= 0 else ""):
        rows.append({"team": norm_team(m.group(2)), "p": int(m.group(3)), "w": int(m.group(4)), "d": int(m.group(5)), "l": int(m.group(6)),
                     "gf": int(m.group(7)), "ga": int(m.group(8)), "pts": int(m.group(10))})
    return rows


# ---------- بطولة أوروبا للمكفوفين (برنامج المباريات بلا نتائج) ----------
def parse_ibsa_europe(item, comp):
    text = item.get("full_text") or ""
    i0 = text.find("NEXT MATCHES")
    i1 = text.find("Full program", i0)
    seg = text[i0:i1 if i1 > 0 else len(text)]
    out = []
    parts = re.split(r"(\d{1,2}) (january|february|march|april|may|june|july|august|september|october|november|december) →", seg)
    for k in range(1, len(parts) - 2, 3):
        mon = MONTHS[parts[k + 1][:3]]
        date = "%04d-%02d-%02d" % (int(comp.get("season")), mon, int(parts[k]))
        chunk = "→ " + parts[k + 2].lstrip(" →")
        for m in re.finditer(r"→ (\d{1,2})h(\d{2})? (Group match: Group [A-Z]|Knockout stage|Semi-final|Final) (.+?) — (.+?)(?= →| BUY|$)", chunk):
            stage = m.group(3).replace("Group match: ", "")
            grp = stage if stage.startswith("Group") else None
            out.append(_row(comp, item, m.group(4), m.group(5), date, "%02d:%s" % (int(m.group(1)), m.group(2) or "00"),
                            stage=("Group stage" if grp else stage), group=grp, venue=comp.get("location")))
    return out


PARSERS = {"ifcpf": lambda item, comp: parse_ifcpf(item, comp)[0], "ibsa_india": parse_ibsa_india, "ibsa_europe": parse_ibsa_europe}


def parse_item(item):
    comp = competition_for(item.get("source_url"))
    if not comp or not comp.get("parser") or comp["parser"] not in PARSERS:
        return []
    try:
        return PARSERS[comp["parser"]](item, comp)
    except Exception as exc:
        print("parser failed for %s: %s" % (item.get("source_url"), str(exc)[:80]))
        return []


def table_from_matches(matches):
    t = {}
    for m in matches:
        if m["status"] != "finished":
            continue
        for team, gf, ga in ((m["home_team"], m["home_score"], m["away_score"]), (m["away_team"], m["away_score"], m["home_score"])):
            r = t.setdefault(team, {"p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0})
            r["p"] += 1
            r["gf"] += gf
            r["ga"] += ga
            if gf > ga:
                r["w"] += 1
                r["pts"] += 3
            elif gf == ga:
                r["d"] += 1
                r["pts"] += 1
            else:
                r["l"] += 1
    return t
