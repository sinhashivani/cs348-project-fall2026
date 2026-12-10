# CS348 Workout Tracker — Stage 2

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
- `isolation_level=None` plus explicit `BEGIN IMMEDIATE / COMMIT / ROLLBACK`.

## Schema

See `backend/schema.sql`. Main table is `Workouts`; supporting table
`WorkoutExercises` is edited together with its parent (ON DELETE CASCADE).

## AI Usage

- **Tools used:** Claude Code (Opus 4.7).
- **What AI helped with:** drafted `backend/app.py`, `backend/init_db.py`, and
  `frontend/src/main.ts` from the spec in `CLAUDE.md`; suggested the `EXISTS`
  subquery for the muscle-group filter; added input validators and the 400/404
  error responses.
- **TODO for me (Ishan) — how I verified it:** _write here after your own manual demo run._
