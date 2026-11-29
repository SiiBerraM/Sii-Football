import json, os, time, requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get("FOOTBALL_DATA_KEY", "")
COMPS = ["PL", "PD", "SA", "BL1", "FL1", "CL", "BSA", "ELC", "EC", "DED", "PPL", "WC"]
OUT_DIRS = [os.path.join(BASE, "api", "football"), os.path.join(BASE, "docs", "api", "football")]


def get(path):
    for _ in range(3):
        r = requests.get("https://api.football-data.org/v4" + path,
                         headers={"X-Auth-Token": KEY}, timeout=40)
        if r.status_code == 429:
            time.sleep(65)
            continue
        if r.status_code != 200:
            print("  HTTP", r.status_code, path)
            return None
        return r.json()
    return None


def main():
    if not KEY:
        print("FOOTBALL_DATA_KEY missing")
        return
    standings, scorers, teams = {}, {}, {}
    for code in COMPS:
        print(code)
        d = get(f"/competitions/{code}/standings")
        time.sleep(7)
        if d:
            standings[code] = {"competition": d.get("competition", {}).get("name"),
                               "season": d.get("season"), "tables": d.get("standings")}
        d = get(f"/competitions/{code}/scorers?limit=50")
        time.sleep(7)
        if d:
            scorers[code] = {"competition": d.get("competition", {}).get("name"),
                             "season": d.get("season"), "scorers": d.get("scorers")}
        d = get(f"/competitions/{code}/teams")
        time.sleep(7)
        if d:
            teams[code] = {"competition": d.get("competition", {}).get("name"),
                           "season": d.get("season"), "teams": d.get("teams")}
    for out in OUT_DIRS:
        os.makedirs(out, exist_ok=True)
        for name, data in (("standings", standings), ("scorers", scorers), ("teams", teams)):
            with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
                json.dump({"source": "football-data.org", "competitions": data}, f, ensure_ascii=False)
    print("done:", len(standings), len(scorers), len(teams))


if __name__ == "__main__":
    main()
