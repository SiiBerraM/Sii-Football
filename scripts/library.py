"""محرك المكتبة: يحوّل اسمًا (منتخب/دولة) إلى كيان كامل في مكتبتنا (أسماء ar/en/fr/es + علم + رمز).
مطابقة دقيقة فقط (بعد التطبيع)؛ ما لا يطابق لا يُخمَّن ويُسجَّل في قائمة غير المحلولة."""
import json
import os

from build_reference import norm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, "docs", "api", "reference")


class Library:
    def __init__(self, countries, lookup):
        self.by_code = {c["code"]: c for c in countries}
        self.lookup = lookup

    def resolve(self, name):
        code = self.lookup.get(norm(name))
        return self.by_code.get(code) if code else None


def load():
    try:
        c = json.load(open(os.path.join(REF, "countries.json"), encoding="utf-8"))["countries"]
        lk = json.load(open(os.path.join(REF, "lookup.json"), encoding="utf-8"))["lookup"]
        return Library(c, lk) if c and lk else None
    except Exception:
        return None
