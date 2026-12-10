# CS348 Workout Tracker — Claude context

Short orientation for future Claude Code sessions. For humans, read `README.md`
first and `STAGE3_DEMO.md` for the demo script.

## Layout

- `backend/` — Flask + stdlib `sqlite3`. Entry point `app.py`. Raw SQL, no ORM,
  every user value bound with `?` placeholders.
- `frontend/` — vanilla TypeScript + Vite. Entry `src/main.ts`, single page.
- `backend/schema.sql` — 5 tables, 3 indexes (see Stage 3 notes below).
- `backend/init_db.py` — resets `workout.db` with deterministic seed data.
  `--big` flag seeds ~20k workouts for index benchmarks.
- Stage 3 scripts in `backend/`: `demo_sql_injection.py`, `explain_indexes.py`,
  `bench_indexes.py`, `concurrency_demo.py`.
- `DEMO.md` = Stage 2 demo script. `STAGE3_DEMO.md` = Stage 3 demo script.

## Stage 3 changes (added 2026-12-09)

- **Report extended**: `/api/report` now returns `total_volume` and
  `top_exercise` (most-used exercise by total sets). Frontend shows both.
- **Report snapshot**: the three SELECTs in `/api/report` run inside one
  `BEGIN / COMMIT` so every stat is from the same snapshot.
- **WAL + busy_timeout**: `db()` in `app.py` sets `PRAGMA journal_mode=WAL`
  and `PRAGMA busy_timeout=5000`. `init_db.py` also sets WAL.
- **Dropped `idx_we_exercise`**: EXPLAIN QUERY PLAN + bench showed it wasn't
  used; comment in `schema.sql` records the audit outcome.
- **AI Usage section** in README updated. Has a `TODO (Ishan)` marker for the
  user's verification write-up — do not fill that in for them.

## House rules

- Never commit, push, or create commits unless the user explicitly asks in the
  current prompt (global rule in the user's `~/.claude/CLAUDE.md`).
- Raw SQL only. No ORM. Every user value bound with `?`.
- Report WHERE clause assembled from fixed string fragments; values go in the
  `params` list and are passed as the second argument to `conn.execute`.
- Stage 3 citation list is the six URLs listed in `STAGE3_DEMO.md`. Do not
  invent other doc links.
