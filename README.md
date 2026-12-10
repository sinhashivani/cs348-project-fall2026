# CS348 Workout Tracker — Stages 1–3

Database-backed workout tracker. SQLite via stdlib `sqlite3` (raw SQL, no ORM),
Flask backend, vanilla-TS + Vite frontend.

## Run

**Backend** (in `backend/`):

```
venv\Scripts\activate          # Windows; use `source venv/bin/activate` elsewhere
pip install -r requirements.txt
python init_db.py              # (re)creates workout.db with seed data
python app.py                  # listens on http://localhost:5001
```

**Frontend** (in `frontend/`):

```
npm install
npm run dev                    # http://localhost:5173, proxies /api -> :5001
```

Open <http://localhost:5173>. One page with two sections: **Workouts** (insert /
update / delete) and **Report** (filtered view with stats).

## API

| Method | Path                     | Purpose                                              |
| ------ | ------------------------ | ---------------------------------------------------- |
| GET    | `/api/gyms`              | drop-down source                                     |
| GET    | `/api/muscle-groups`     | drop-down source                                     |
| GET    | `/api/exercises`         | drop-down source                                     |
| GET    | `/api/workout-types`     | drop-down source                                     |
| GET    | `/api/workouts`          | list workouts with gym name                          |
| GET    | `/api/workouts/<id>`     | one workout plus its exercise rows                   |
| POST   | `/api/workouts`          | insert workout + exercise rows in one transaction    |
| PUT    | `/api/workouts/<id>`     | update workout, DELETE + re-INSERT exercise rows     |
| DELETE | `/api/workouts/<id>`     | FK cascade removes exercise rows                     |
| GET    | `/api/report?...`        | filters: `start_date`, `end_date`, `gym_id`, `muscle_group_id`, `workout_type`, `min_duration`, `max_duration`, `min_rating`. Returns `{stats, workouts}`. |

Enforced in `backend/app.py`:

- All user input bound with `?` placeholders (no string concatenation into SQL).
- Report WHERE clause assembled from fixed SQL fragments; every value bound with `?`.
- Muscle-group filter is an `EXISTS` subquery through `WorkoutExercises → Exercises`.
- `PRAGMA foreign_keys = ON` on every connection.
- `PRAGMA journal_mode = WAL` + `PRAGMA busy_timeout = 5000` on every connection.
- `isolation_level=None` plus explicit `BEGIN IMMEDIATE / COMMIT / ROLLBACK`.
- The report's three SELECTs run inside one `BEGIN / COMMIT` for a single snapshot.

## Schema and indexes

See `backend/schema.sql`. Main table is `Workouts`; supporting table
`WorkoutExercises` is edited together with its parent (ON DELETE CASCADE).

Every index is mapped to a report/feature in `STAGE3_DEMO.md`. Run
`python explain_indexes.py` to see `EXPLAIN QUERY PLAN` for each, and
`python init_db.py --big && python bench_indexes.py` to time queries with
and without each index on ~20k workouts.

## Stage 3 scripts (all in `backend/`)

| Script                  | What it shows                                                |
| ----------------------- | ------------------------------------------------------------ |
| `demo_sql_injection.py` | attacks a running API; shows every payload is rejected or stored as literal text |
| `explain_indexes.py`    | `EXPLAIN QUERY PLAN` for every index-backed query            |
| `bench_indexes.py`      | times each report query with/without its index on a copy of the DB |
| `concurrency_demo.py`   | writer-blocks-writer, reader snapshot, failed-insert rollback |

## AI Usage

- **Tools used:** Claude Code (Opus 4.7, 1M-context) as the AI assistant.
- **What AI helped with — Stage 2:** drafted `backend/app.py`, `backend/init_db.py`,
  and `frontend/src/main.ts` from the project spec; suggested the `EXISTS` subquery
  for the muscle-group filter; added the input validators and the 400/404 error
  responses.
- **What AI helped with — Stage 3:**
  - Audited every `execute()` / `executemany()` call for `?`-placeholder usage.
  - Added `total_volume` and `top_exercise` aggregates to `/api/report` so the
    `idx_we_exercise` index has a query it actually supports.
  - Wrapped the report's SELECTs in one `BEGIN / COMMIT` read transaction.
  - Enabled `PRAGMA journal_mode=WAL` and `PRAGMA busy_timeout=5000`.
  - Wrote the four Stage 3 scripts above and drafted `STAGE3_DEMO.md`.
- **TODO for me (Ishan) — how I verified and modified AI output:**
  _Write this section in your own words after your demo run. Describe which
  outputs you cross-checked against the SQLite / Python docs, which parts you
  rewrote by hand, and any mistakes AI made that you caught._
