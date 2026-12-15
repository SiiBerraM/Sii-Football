# ROADMAP_LOG — Sii-Football Data API
Owner: Berra (berramouhcine13@gmail.com) | Local folder: Downloads/Berra projet/Siifootball

## Session 01 — 2026-11-23
### Where we started
Project brief file (اوامر_المشروع_والافكار_الاضافية.pdf) read; its text is badly garbled (Arabic RTL encoding), so requirements were taken from the chat brief.

### Done
- Folder structure: app/, scrapers/, scripts/, config/, data/, assets/, docs/, .github/workflows/
- DB layer (SQLAlchemy Core): SQLite local / PostgreSQL via DATABASE_URL. Tables: sports, competitions, matches, api_keys, source_status.
- FastAPI: /v1/sports, /v1/competitions, /v1/fixtures, /v1/results, /v1/export/csv, /v1/latest.json|csv, admin key creation.
- Free API keys (SHA-256 hashed) + in-memory per-key rate limit (default 60/min).
- Modular scrapers: HTML (BeautifulSoup4+requests), PDF (pdfplumber tables, PyMuPDF text fallback), config-driven via config/sources.json.
- Normalized standard JSON; error isolation per source; is_stale set on failure or when older than 48h.
- latest.json / latest.csv generation; GitHub Actions every 6h; Dockerfile, Procfile, render.yaml.
- App icon: assets/icon.svg.
### Decisions
- Dates stored as ISO-UTC strings (portable). match_id = sha1(sport|competition|date|home|away)[:16].
- Sources shipped DISABLED (placeholder URLs) — real URLs must be verified and added. Seed demo matches included.
- Rate limit is in-memory (fine for 1 free instance; use Redis later if scaled).
### Next
1. Find real sources per sport (IBSA, WAFF, FIPFA, IFCPF, ICSD) and fill sources.json.
2. Tests (pytest) for parsers with saved HTML/PDF samples.
3. Push to GitHub, enable Actions, deploy on Render + Supabase.
4. Landing page + docs, then expand to all leagues.
### Reusable lessons
- Config-driven scrapers: new source = JSON entry, no code.
- Always wrap each source in try/except and flag is_stale rather than failing the run.
- Keep a single normalize layer so any source maps to one schema.

## Session 01 - Part 12 (data quality and logos)
- Added scripts/clean_api.py: canonical names, codes, flags, recomputed team stats, dedup leagues
- Added scripts/fetch_logos.py: TheSportsDB logos (key 123, strict exact match, ambiguous skipped, cache data/logo_cache.json, TSDB_MAX_NEW=300 per run); output api/logos.json + badge fields; attribution required
- Added scripts/quality_gate.py: quarantine invalid matches to data/quarantine.json, abort if >30% rejected, completeness score per match
- update_api.yml order: merge_v1, quality_gate, clean_api, validate_api, fetch_logos, quality_gate --score
- Result of first full run: 4842 published, 10 quarantined (no source), logos 1036/2581 teams, 13/20 leagues, avg completeness 0.48
- Lesson: never cache a failed request as not found; cap lookups per run and resume next run; rate limit 429 needs long backoff
- Rule: nothing unorganized is published; every record needs source, clear team names, valid date and score
- TODO: SiiMatchMind should use api/logos.json to fill missing team and league logos (import_sii_football.py sets logo NULL now)
- TODO: review data/quarantine.json (10 no_source), decide on Chi (China or Chile)
- TODO: show logos and attribution (TheSportsDB) on the site pages; robots.txt check in scrapers/base.py

## Session 02 - 2026-11-29 to 2026-12-16
- news.json: removed full_text and excerpt (copyright); keeps title, link, status (sanitize_news.py in workflow)
- matches.json: standard fields added (sport, competition, date_utc, venue, is_stale, source_updated_at); 5 placeholder matches removed
- merge_v1.py merges data/api/v1 results; WAFF 2026 matches keep official URL amputeefootball.org so quality_gate accepts them
- Workflow hangs fixed: fetch_data timeout 420s and 12s per request; logo import capped
- Incident: fixes landed on a stray branch (sii-football-2026-27-only) and were merged to main by taking code files only
- Other team/account: IFCPF parser for all tournaments since 2024 with real names (13 tournaments, 211 matches), datasets library, homepage redesign, verified-sources policy
- Added scripts/build_season.py and api/season-2026-27.json (3627 football matches, 3609 with both logos)
- Open: see COORDINATION.md known gaps
