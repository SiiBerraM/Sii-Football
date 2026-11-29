import time
import requests

HEADERS = {"User-Agent": "Sii-FootballBot/1.0 (+berramouhcine13@gmail.com)"}


class SourceError(Exception):
    pass


def fetch(url, retries=3, timeout=30, headers=None):
    last = None
    h = dict(HEADERS)
    if headers:
        h.update(headers)
    for i in range(retries):
        try:
            r = requests.get(url, headers=h, timeout=timeout)
            r.raise_for_status()
            return r.content
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise SourceError(f"fetch failed: {last}")
