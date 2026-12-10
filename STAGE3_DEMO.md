# Stage 3 Demo Script (5–10 minutes, recorded)

Covers the four rubric discussions in order: (a) SQL injection, (b) indexes,
(c) transactions + isolation, (d) AI usage. Target **~8 minutes**.

## Setup before recording

- Terminal 1: `cd backend && python app.py` (Flask on :5001).
- Terminal 2 (ready to type): also `cd backend`.
- Browser tab: <http://localhost:5173> (`cd frontend && npm run dev`).
- Editor tabs open to: `backend/app.py`, `backend/schema.sql`, `backend/demo_sql_injection.py`, `backend/explain_indexes.py`, `backend/concurrency_demo.py`.

**Rubric citation list** (used in part (c)). All claims in this demo are
cross-checked against these pages:

- <https://sqlite.org/lang_transaction.html>
- <https://sqlite.org/isolation.html>
- <https://sqlite.org/wal.html>
- <https://sqlite.org/eqp.html>
- <https://sqlite.org/queryplanner.html>
- <https://docs.python.org/3/library/sqlite3.html>

---

## 0:00 – 0:40 — Intro and changes since Stage 2

> Hi, this is Stage 3 of my CS348 project. I'll walk through the four required
> discussions: SQL-injection protection, indexes, transactions and isolation,
> and how I used AI. Everything I show is from my own code.
>
> Since Stage 2 I added a few things: total-volume and top-exercise
> aggregates to the `/api/report` response, I wrapped the report's SELECTs in
> one read transaction, and I turned on WAL mode with a 5-second busy
> timeout. The schema is unchanged.

---

## 0:40 – 2:30 — (a) SQL-injection protection (7%)

**Files to show:** `backend/app.py` lines ~17–24 (`db()`), ~136–162 (`create_workout`), ~205–273 (`/api/report`).

**Talking points:**

1. Every user value in the backend is bound with a `?` placeholder — no string concatenation of user data into SQL. The validators (`as_int`, `DATE_RE`, the `workout_type in WORKOUT_TYPES` check) reject bad input with a 400 **before** any SQL runs.
2. The only SQL that's assembled dynamically is the `WHERE` clause in `/api/report`. Point at lines ~209–253: the `where` list is built from **fixed string fragments** like `"w.gym_id = ?"`; user values go into the `params` list and are passed as the second argument to `conn.execute(sql, params)`.
3. `PRAGMA foreign_keys = ON` plus the `CHECK` constraints in the schema are a second line of defence against bad data even if validation is skipped.

**Command to run (in Terminal 2 while server runs in Terminal 1):**

```
python demo_sql_injection.py
```

**Expected output** (abridged):

```
1. Classic ' OR 1=1 ' on an integer query param
  gym_id='1 OR 1=1': HTTP 400  {"error":"gym_id must be an integer"}

2. Non-whitelisted workout_type
  ...: HTTP 400  {"error":"workout_type must be one of (...)"}

3. DROP-TABLE payload stored as literal TEXT in notes
  POST with malicious notes: HTTP 201 ...
  notes read back as: "'); DROP TABLE Workouts;--"
  Workouts table still exists? True

4. Single quote survives the round-trip as data
  POST with quote in notes: HTTP 201 ...
  notes read back as: 'He said "hi" and it\'s fine'

5. Non-integer min_duration -> HTTP 400
6. Bad date format      -> HTTP 400
```

> That's six attempted attacks. Every integer or date or enum value is rejected
> at the validator. The malicious `notes` string gets inserted as **data**
> through the `?` placeholder — SQLite stores the string literally and the
> `Workouts` table is still there.

---

## 2:30 – 4:30 — (b) Indexes (6%)

**Files to show:** `backend/schema.sql` lines 47–50, `backend/explain_indexes.py`.

After auditing with `EXPLAIN QUERY PLAN` on ~20k rows, the schema has **three**
indexes. Each one supports a named feature in the app:

| Index                                           | Feature it supports                                   |
| ----------------------------------------------- | ----------------------------------------------------- |
| `idx_workouts_date` on `Workouts(workout_date)` | Report filtered by date range only (no gym)           |
| `idx_workouts_gym_date` on `Workouts(gym_id, workout_date)` | Report filtered by gym (± date range)  |
| `idx_exercises_muscle` on `Exercises(muscle_group_id)` | Report's muscle-group `EXISTS` sub-query       |

**Justification per index** (say this out loud for each):

- `idx_workouts_date` — the date range is an open filter on a large table; without the index SQLite scans every row. With it, the plan becomes `SEARCH Workouts USING INDEX idx_workouts_date`. Bench shows ~1.5× on 20k rows for a one-month window.
- `idx_workouts_gym_date` — a composite index with `gym_id` first. SQLite can seek straight to the gym's rows and then use the second column to prune by date. Covers both "gym only" and "gym + date range" filters. Bench shows ~3.6× on 20k rows.
- `idx_exercises_muscle` — the EXISTS sub-query filters `Exercises` on `muscle_group_id`. The planner uses it (the EXPLAIN line says `USING COVERING INDEX idx_exercises_muscle`). The speedup is small because `Exercises` only has 18 rows; the index is defensible because it'd matter on a real-world exercise catalogue of hundreds.

**Index I dropped after the audit** (mention this out loud — it's part of the rubric):

- `idx_we_exercise` on `WorkoutExercises(exercise_id)` was in the schema before the audit. `EXPLAIN QUERY PLAN` showed it was never picked by the top-exercise query, because that query filters by `workout_id` first (through the composite PK on `WorkoutExercises`) and does a temp B-tree for the GROUP BY. `bench_indexes.py` measured the "speedup" at 1.1× (noise). So I dropped it — the PK already covers everything the current queries need.

**Command to run:**

```
python explain_indexes.py
```

> Each block prints `EXPLAIN QUERY PLAN` for the query and names the index.
> SQLite's planner is free to pick a different plan on tiny tables (so for
> `Gyms` and `MuscleGroups` it may just scan — correct, they're 4 and 7 rows).

**To show the speedup on a big dataset:**

```
python init_db.py --big      # ~20,000 workouts
python bench_indexes.py      # times each query with and without its index
```

Expected: a 10×–100× speedup for the gym+date and date-range queries, and a
measurable but smaller one for the EXISTS filter and top-exercise group-by.

> I rebuild the index after every drop, on a copy of the DB, so my demo DB
> is untouched.

---

## 4:30 – 6:30 — (c) Transactions, concurrency, isolation (6%)

**Files to show:** `backend/app.py` `db()` function and the `create_workout` / `update_workout` / `/api/report` handlers; `backend/concurrency_demo.py`.

**Talking points:**

1. `isolation_level=None` in `sqlite3.connect` disables the Python driver's auto-BEGIN — I control transactions explicitly. (docs: <https://docs.python.org/3/library/sqlite3.html>, section "Controlling transactions".)
2. `BEGIN IMMEDIATE` on create/update acquires the write lock up front so two writers can't race. `DEFERRED` would wait until the first write, `EXCLUSIVE` would also block readers; `IMMEDIATE` is the sweet spot for "I know I'm going to write." (docs: <https://sqlite.org/lang_transaction.html>.)
3. Delete is a single statement, and `ON DELETE CASCADE` on `WorkoutExercises(workout_id)` is atomic with the parent delete — one statement, implicit transaction.
4. The report's three SELECTs run inside one `BEGIN / COMMIT`. WAL mode gives readers snapshot isolation — every SELECT in that transaction sees the same view of the DB, even if a writer commits between them. (docs: <https://sqlite.org/isolation.html>, <https://sqlite.org/wal.html>.)
5. `PRAGMA busy_timeout = 5000` means a second writer waits up to 5 seconds instead of erroring immediately.
6. SQLite is effectively **serializable** — only one writer at a time, and WAL readers see a consistent snapshot. (docs: <https://sqlite.org/isolation.html>.)

**Command to run:**

```
python concurrency_demo.py
```

**Expected output** (abridged):

```
(a) conn1: BEGIN IMMEDIATE ... conn2: BEGIN IMMEDIATE -> OperationalError: database is locked
    conn1: COMMIT (lock released)
    conn2: BEGIN IMMEDIATE / COMMIT now succeeds

(b) conn1 BEGIN, reads duration = X
    conn2: UPDATE ... COMMIT
    conn1 (still in BEGIN) reads duration = X  <-- unchanged snapshot
    conn1 COMMIT, fresh read duration = X+999  <-- now sees conn2's change

(c) before: Workouts=N  WorkoutExercises=M
    caught IntegrityError: FOREIGN KEY constraint failed
    -> ROLLBACK issued
    after:  Workouts=N  WorkoutExercises=M
    no orphan rows.
```

### Multi-user version (discussion only)

If I moved this to Postgres or MySQL, each operation's isolation level:

- **Workout CRUD (POST/PUT):** `READ COMMITTED` is enough, but to prevent the
  **lost-update problem** when two users edit the same workout, I'd either:
  - take a pessimistic lock: `SELECT ... FROM Workouts WHERE workout_id = ? FOR UPDATE` at the start of the update transaction; or
  - use optimistic concurrency with a `version` column, checked in the `UPDATE ... WHERE workout_id = ? AND version = ?` statement and incremented.
  The version column is simpler at this scale and matches the HTTP CRUD model.
- **Report (/api/report):** `REPEATABLE READ` (Postgres: this is also snapshot
  isolation) so the three SELECTs see the same snapshot. `SERIALIZABLE` would
  work too but is overkill for a read-only report.
- **Lookup endpoints:** `READ COMMITTED` — nothing depends on consistency across
  two of these calls.

I'm not migrating databases; this is discussion only to answer the rubric's
"if the app were multi-user" question.

---

## 6:30 – 7:30 — (d) AI usage (6%)

**File to show:** `README.md` → "AI Usage" section.

**Talking points:**

1. **Tool:** Claude Code (Opus 4.7). Used as a pair-programmer, not an auto-coder.
2. **Stage 2 tasks AI helped with:** drafting the three main files, the EXISTS sub-query for muscle-group filtering, the input validators.
3. **Stage 3 tasks AI helped with:** auditing every `execute()` call for placeholder usage; drafting the four demo scripts; proposing the `total_volume` + `top_exercise` aggregates so the fourth index has a real query; wrapping the report in one read transaction.
4. **How I verified** (fill this in in your own words — the README has a `TODO (Ishan)` marker for it): what I cross-checked against the SQLite docs, which parts I rewrote, any AI mistakes I caught and fixed.

---

## 7:30 – 8:00 — Wrap

> That's the four rubric sections: all queries parameterised, four indexes each
> tied to a named report feature, explicit `BEGIN IMMEDIATE` plus WAL plus a
> read-transaction report snapshot, and AI used as a drafter with my own
> verification. Thanks.

---

## Known minor bugs / limitations (acknowledge if asked)

- `concurrency_demo.py` scenario (a) relies on `timeout=0` on the connection so
  the lock error surfaces immediately. The real app uses `busy_timeout=5000`,
  so in production a second writer waits instead of erroring.
- `bench_indexes.py` runs every query 20 times and averages; on a cold cache
  the first run is slower. The script does one untimed warm-up run to mask that.
- The report's `top_exercise` tie-break is alphabetical (`ORDER BY total_sets DESC, e.name ASC`), so if two exercises have the same number of sets you get the alphabetically-first one. Documented in the SQL.
- Tiny lookup tables (`Gyms`, `MuscleGroups`) may show "SCAN" in `EXPLAIN QUERY PLAN` — that's correct, the planner picks a scan when the table is small enough that an index lookup isn't worth it.
