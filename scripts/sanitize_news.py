import json
p = "api/news.json"
d = json.load(open(p, encoding="utf-8"))
items = d["items"] if isinstance(d, dict) and "items" in d else d
for i in items:
    i.pop("full_text", None)
    i["excerpt"] = " ".join(str(i.get("excerpt", "")).split())[:280]
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("news sanitized:", len(items))
