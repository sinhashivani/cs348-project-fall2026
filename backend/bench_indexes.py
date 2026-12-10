"""Time each report query with and without its backing index.

Workflow:
  1) python init_db.py --big       # ~20k workouts
  2) python bench_indexes.py       # copies workout.db -> temp, benchmarks

For each (feature, query, index-to-drop, CREATE-stmt) pair:
  * run the query N times with the index present, average ms
  * DROP that index
  * run again, average ms
  * CREATE INDEX to restore (so we can drop the next one on the same DB)

Docs: https://sqlite.org/eqp.html  https://sqlite.org/queryplanner.html
"""
import os
import shutil
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_DB = os.path.join(HERE, "workout.db")
TMP_DB = os.path.join(HERE, "workout_bench.db")
N_RUNS = 20


CASES = [
    {
        "feature": "report: date-range only",
        "index":   "idx_workouts_date",
        "create":  "CREATE INDEX idx_workouts_date ON Workouts(workout_date)",
        "sql": (
            "SELECT w.workout_id FROM Workouts w "
            "WHERE w.workout_date >= ? AND w.workout_date <= ? "
            "ORDER BY w.workout_date DESC, w.workout_id DESC"
        ),
        "params": ("2026-10-15", "2026-11-15"),
    },
    {
        "feature": "report: gym + date range",
        "index":   "idx_workouts_gym_date",
        "create":  "CREATE INDEX idx_workouts_gym_date ON Workouts(gym_id, workout_date)",
        "sql": (
            "SELECT w.workout_id FROM Workouts w "
            "WHERE w.gym_id = ? AND w.workout_date >= ? AND w.workout_date <= ?"
        ),
        "params": (1, "2026-10-01", "2026-12-01"),
    },
    {
        "feature": "report: muscle_group EXISTS",
        "index":   "idx_exercises_muscle",
        "create":  "CREATE INDEX idx_exercises_muscle ON Exercises(muscle_group_id)",
        "sql": (
            "SELECT COUNT(*) FROM Workouts w WHERE EXISTS ("
            "  SELECT 1 FROM WorkoutExercises we "
            "  JOIN Exercises e ON e.exercise_id = we.exercise_id "
            "  WHERE we.workout_id = w.workout_id AND e.muscle_group_id = ?)"
        ),
        "params": (1,),
    },
]
# Note: idx_we_exercise (WorkoutExercises(exercise_id)) was dropped during the
# Stage 3 audit -- see schema.sql for the reasoning.


def time_query(conn: sqlite3.Connection, sql: str, params: tuple) -> float:
    # Warm up once, then average N_RUNS.
    conn.execute(sql, params).fetchall()
    start = time.perf_counter()
    for _ in range(N_RUNS):
        conn.execute(sql, params).fetchall()
    return (time.perf_counter() - start) / N_RUNS * 1000.0  # ms


def main() -> None:
    if not os.path.exists(SRC_DB):
        raise SystemExit(f"{SRC_DB} not found. Run `python init_db.py --big` first.")
    shutil.copyfile(SRC_DB, TMP_DB)

    conn = sqlite3.connect(TMP_DB)
    try:
        n = conn.execute("SELECT COUNT(*) FROM Workouts").fetchone()[0]
        we = conn.execute("SELECT COUNT(*) FROM WorkoutExercises").fetchone()[0]
        print(f"Bench DB: {n} workouts, {we} workout-exercise rows\n")
        print(f"{'feature':<42} {'with idx (ms)':>16} {'no idx (ms)':>16} {'speedup':>10}")
        print("-" * 86)

        for c in CASES:
            with_ms = time_query(conn, c["sql"], c["params"])
            conn.execute(f"DROP INDEX IF EXISTS {c['index']}")
            # ANALYZE so the planner notices the index is gone.
            conn.execute("ANALYZE")
            without_ms = time_query(conn, c["sql"], c["params"])
            conn.execute(c["create"])
            conn.execute("ANALYZE")
            speedup = (without_ms / with_ms) if with_ms > 0 else float("inf")
            print(f"{c['feature']:<42} {with_ms:>16.3f} {without_ms:>16.3f} {speedup:>9.1f}x")

        print(f"\nIndex dropped: {c['index']}  (restored after each test)")
    finally:
        conn.close()
        try:
            os.remove(TMP_DB)
        except OSError:
            pass


if __name__ == "__main__":
    main()
