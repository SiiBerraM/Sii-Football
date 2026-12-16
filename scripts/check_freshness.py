"""يفشل (فيصل بريد GitHub تلقائيًا لصاحب المستودع) إذا تأخر تحديث أي مصدر موثوق."""
import json, sys
from datetime import datetime, timezone

LIMITS = {"football-data.org": 48, "IFCPF": 96}   # ساعات
d = json.load(open("docs/api/matches.json", encoding="utf-8"))
now = datetime.now(timezone.utc)
age = lambda s: (now - datetime.fromisoformat(s.replace("Z", "+00:00"))).total_seconds() / 3600
bad = []
a = age(d["updated_at"])
if a > 48:
    bad.append(f"matches.json لم يتحدث منذ {a:.0f} ساعة")
newest = {}
for m in d["matches"]:
    s = m.get("source_name")
    if s in LIMITS:
        newest[s] = max(newest.get(s, ""), m.get("fetched_at") or "")
for s, lim in LIMITS.items():
    if s not in newest:
        bad.append(f"{s}: لا توجد مباريات")
    elif age(newest[s]) > lim:
        bad.append(f"{s}: آخر جلب منذ {age(newest[s]):.0f} ساعة (الحد {lim})")
print("matches.json updated_at:", d["updated_at"], "| newest:", newest)
if bad:
    print("STALE:", *bad, sep="\n- ")
    sys.exit(1)
print("fresh")
