# CS348 Workout Tracker — Stages 1–3

Database-backed workout tracker. SQLite via stdlib `sqlite3` (raw SQL, no ORM),
Flask backend, vanilla-TS + Vite frontend.

**Live app:** <http://34.61.67.109> (hosted on a Google Cloud Compute Engine VM through 12/23/2026)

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

I used two AI tools on this project. Claude, in the claude.ai app, helped me plan the work: it suggested the Workout Tracker idea and the SQLite schema, drafted my Stage 2 database design document and demo script, and wrote the `CLAUDE.md` file and the prompts I gave to my coding assistant. That coding assistant was Claude Code (Opus 4.7, 1M-context), which I ran in VS Code to build the app on top of my Stage 1 setup.

For Stage 2, Claude Code drafted `backend/app.py`, `backend/init_db.py` and the frontend in `frontend/src/main.ts`. It also suggested the `EXISTS` subquery behind the muscle-group filter and added the input validators and the 400/404 error responses. For Stage 3, it audited every `execute()` and `executemany()` call for `?` placeholders, added the `total_volume` and `top_exercise` statistics to `/api/report` so that `idx_we_exercise` supports a real query, wrapped the report's SELECTs in a single read transaction, and turned on WAL mode with a busy timeout. It also wrote the four Stage 3 scripts and drafted `STAGE3_DEMO.md`. Finally, Claude deployed the app to Google Cloud by working in my browser: it set up a budget alert, created the Compute Engine VM, and configured nginx and gunicorn to serve the app.

To check this work, I ran the app locally and went through the full workflow myself: adding, editing and deleting workouts, and confirming that the report's numbers changed after each change. After the deployment, I opened the live site at <http://34.61.67.109> and confirmed that it loads and works the same way.
