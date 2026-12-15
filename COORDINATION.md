# COORDINATION — Sii-Football (read before every session)

## Rule
Before writing anything: `git pull --rebase`, then `git log --since="3 days ago" --format="%h %an %s"`, then grep scripts/ and .github/workflows/ for what already exists. Record every change here or in ROADMAP_LOG.md.

## Who writes to the repo
- SiiBerraM (manual commits, Termux/Claude sessions)
- github-actions[bot]: update_api.yml, live_update.yml, update_openfootball.yml
- sii-football-bot: "auto-update data"
- A second team also commits (IFCPF parser, datasets library, homepage). Check git log for their changes.

## Data policy
- Publish only verified sources (commit 8015161, 2026-12-12): football-data.org, IFCPF, IBSA, WAFF manual, openfootball (CC0). Highlightly and TheSportsDB samples were removed.
- Every match needs a real source_url. quality_gate.py quarantines matches without one (data/quarantine.json).
- No scraped article text is published: news.json keeps title, link, status only (scripts/sanitize_news.py).
- No placeholder or sample matches. Each entity needs a name, an id and a known source.

## Public files (base https://siiberram.github.io/Sii-Football/api/)
- matches.json: all verified matches, standard schema (match_id, sport, category, competition, date_utc, status, home_team, away_team, scores, venue, source_name, source_url, is_stale, source_updated_at)
- season-2026-27.json: football 2026/2027 only, for SiiMatchMind (built by scripts/build_season.py)
- teams.json, leagues.json, standings.json, news.json, logos.json, datasets.json

## Pipeline order (update_api.yml)
fetch_data (timeout 420) > parse_leagues > parse_standings > sanitize_news > merge_v1 > parse_ifcpf --write > build_ifcpf_dataset > build_datasets_index > source filter > quality_gate > clean_api > build_season > validate_api > fetch_logos (max 40 new, timeout 600) > copy to docs/api (list by name: add new files there).

## Known gaps (open)
1. 2026/27 has only 10 WAFF matches and no IBSA matches.
2. deaf-football and powerchair-football: no source, no matches.
3. 18 matches in season-2026-27.json lack a logo for one team (left null).
4. SiiMatchMind importer (their repo, their team): reads old local paths first, imports all sports, uses today's date when date_utc is missing. They should read season-2026-27.json.
5. Old full article text still exists in git history (rewrite needs git filter-repo, owner decision).
6. Owner email in public files: undecided (noreply used now).
7. README describes the old FastAPI plan; no tests; no license decision; (R) marks should be TM.

## Lessons
- Never run `git checkout -b` while inside the wrong folder: a stray branch swallowed fixes until merged.
- Pass the full repo with -R when using gh from another folder.
- A rejected record usually means a missing source_url, not bad data.
