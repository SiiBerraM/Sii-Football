"""Quality gate for api/matches.json.
  python scripts/quality_gate.py            -> remove invalid/duplicate matches (saved to data/quarantine.json)
  python scripts/quality_gate.py --score    -> add 'completeness' (0..1) to every match
  python scripts/quality_gate.py --dry-run  -> only report
A match is published only if it has a real source, two distinct clear teams, a valid status,
a valid date and a consistent score. Nothing is guessed or invented."""
import json, os, sys, collections
from datetime import datetime, timezone

ROOT = os.path.abspath(os.environ.get("SII_ROOT", os.path.join(os.path.dirname(__file__), "..")))
MATCHES = os.path.join(ROOT, "api", "matches.json")
QUAR = os.path.join(ROOT, "data", "quarantine.json")
STATUSES = {"scheduled", "live", "finished", "postponed", "cancelled"}
AMBIGUOUS = {"chi"}          # could be China or Chile: needs a human decision
MAX_REJECT = float(os.environ.get("QG_MAX_REJECT", "0.30"))


def date_of(m):
    v = m.get("date_utc") or m.get("date")
    if not v:
        return None
    try:
        datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return str(v)
    except ValueError:
        return None


def is_score(v):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 300


def check(m):
    if not m.get("match_id"):
        return "no_match_id"
    if not (m.get("source_url") or "").strip():
        return "no_source"
    h, a = (m.get("home_team") or "").strip(), (m.get("away_team") or "").strip()
    if not h or not a:
        return "missing_team"
    if h.lower() == a.lower():
        return "same_team"
    if h.lower() in AMBIGUOUS or a.lower() in AMBIGUOUS:
        return "ambiguous_team_name"
    st = m.get("status")
    if st not in STATUSES:
        return "bad_status"
    if st in ("scheduled", "live", "finished") and not date_of(m):
        return "no_date"
    hs, as_ = m.get("home_score"), m.get("away_score")
    if st == "finished" and not (is_score(hs) and is_score(as_)):
        return "finished_without_score"
    if st == "scheduled" and (hs is not None or as_ is not None):
        return "scheduled_with_score"
    return None


def completeness(m):
    parts = [bool(date_of(m)), bool(m.get("home_code")), bool(m.get("away_code")),
             bool(m.get("home_badge") or m.get("home_logo")), bool(m.get("away_badge") or m.get("away_logo")),
             bool((m.get("source_url") or "").strip())]
    return round(sum(parts) / len(parts), 2)


def main():
    args = set(sys.argv[1:])
    doc = json.load(open(MATCHES, encoding="utf-8"))
    ms = doc["matches"]
    if "--score" in args:
        for m in ms:
            m["completeness"] = completeness(m)
        json.dump(doc, open(MATCHES, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        avg = sum(m["completeness"] for m in ms) / max(len(ms), 1)
        print(f"score OK: {len(ms)} matches, average completeness {avg:.2f}")
        return
    keep, bad, seen = [], [], set()
    for m in ms:
        reason = check(m)
        if not reason:
            key = (m.get("category"), (date_of(m) or "")[:10], m["home_team"].strip().lower(), m["away_team"].strip().lower())
            if key in seen:
                reason = "duplicate"
            else:
                seen.add(key)
        (bad if reason else keep).append((m, reason) if reason else m)
    ratio = len(bad) / max(len(ms), 1)
    reasons = collections.Counter(r for _, r in bad)
    print(f"gate: {len(ms)} in, {len(keep)} kept, {len(bad)} quarantined {dict(reasons)}")
    if ratio > MAX_REJECT:
        sys.exit(f"ABORT: {ratio:.0%} rejected (limit {MAX_REJECT:.0%}); source format may have changed. Nothing modified.")
    if "--dry-run" in args:
        return
    os.makedirs(os.path.dirname(QUAR), exist_ok=True)
    json.dump({"updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "count": len(bad),
               "by_reason": dict(reasons), "items": [{"match_id": m.get("match_id"), "reason": r, "match": m} for m, r in bad]},
              open(QUAR, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    doc["matches"] = keep
    doc["matches_count"] = len(keep)
    json.dump(doc, open(MATCHES, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
