"""EXPLAIN QUERY PLAN for every index in schema.sql.

Runs the exact queries that back a feature in app.py, prints the plan, and
names which index SQLite picked.

Docs: https://sqlite.org/eqp.html  https://sqlite.org/queryplanner.html

Run from backend/:   python explain_indexes.py
"""
import os
import re
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "workout.db")


def plan(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[str]:
    rows = conn.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
    # Each row is (id, parent, notused, detail) -- we want 'detail'.
    return [r[3] for r in rows]


def report(conn: sqlite3.Connection, feature: str, sql: str, params: tuple = ()) -> None:
    print("\n" + "-" * 70)
    print(f"FEATURE: {feature}")
    print(f"SQL: {sql}")
    if params:
        print(f"PARAMS: {params}")
    lines = plan(conn, sql, params)
    for line in lines:
        print(f"  {line}")
    used = sorted(set(re.findall(r"USING (?:COVERING )?INDEX (\w+)", " ".join(lines))))
    if used:
        print(f"  --> index(es) used: {', '.join(used)}")
    else:
        # Sometimes 'SEARCH ... USING INTEGER PRIMARY KEY' shows no name; detect it.
        if any("INTEGER PRIMARY KEY" in line for line in lines):
            print("  --> uses INTEGER PRIMARY KEY (rowid lookup)")
        else:
            print("  --> no index used (full scan)")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    print(f"Analyzing {DB_PATH}")

    # 1. Date-range only (report, no gym).
    report(conn,
        "report filter: date range only  (supports idx_workouts_date)",
        "SELECT w.workout_id FROM Workouts w "
        "WHERE w.workout_date >= ? AND w.workout_date <= ? "
        "ORDER BY w.workout_date DESC, w.workout_id DESC",
        ("2026-09-01", "2026-12-01"))

    # 2. Gym + date range (report with gym).
    report(conn,
        "report filter: gym + date range  (supports idx_workouts_gym_date)",
        "SELECT w.workout_id FROM Workouts w "
        "WHERE w.gym_id = ? AND w.workout_date >= ? AND w.workout_date <= ? "
        "ORDER BY w.workout_date DESC, w.workout_id DESC",
        (1, "2026-09-01", "2026-12-01"))

    # 3. Muscle-group EXISTS filter (report with muscle group).
    report(conn,
        "report filter: muscle_group EXISTS  (supports idx_exercises_muscle)",
        "SELECT w.workout_id FROM Workouts w "
        "WHERE EXISTS ("
        "   SELECT 1 FROM WorkoutExercises we "
        "   JOIN Exercises e ON e.exercise_id = we.exercise_id "
        "   WHERE we.workout_id = w.workout_id AND e.muscle_group_id = ?"
        ")",
        (1,))

    # 4. Top-exercise aggregation (report stat).
    # NOTE: an index on WorkoutExercises(exercise_id) was considered and
    # dropped -- see schema.sql. The planner filters by workout_id first
    # (through the composite PK) and uses a temp B-tree for GROUP BY.
    report(conn,
        "report stat: top exercise group-by  (uses PK, no extra index)",
        "SELECT e.name AS exercise_name, SUM(we.sets) AS total_sets "
        "FROM WorkoutExercises we "
        "JOIN Exercises e ON e.exercise_id = we.exercise_id "
        "WHERE we.workout_id IN (SELECT w.workout_id FROM Workouts w) "
        "GROUP BY we.exercise_id "
        "ORDER BY total_sets DESC, e.name ASC "
        "LIMIT 1")

    # 5. Drop-down lookups (sanity: small tables, PK scans are fine).
    report(conn,
        "lookup: /api/gyms         (small table, scan is fine)",
        "SELECT gym_id, name, city FROM Gyms ORDER BY name")
    report(conn,
        "lookup: /api/muscle-groups",
        "SELECT muscle_group_id, name FROM MuscleGroups ORDER BY name")
    report(conn,
        "lookup: /api/exercises",
        "SELECT exercise_id, name, muscle_group_id FROM Exercises ORDER BY name")

    # 6. Single-workout GET (PK lookup).
    report(conn,
        "GET /api/workouts/<id>   (uses INTEGER PRIMARY KEY)",
        "SELECT workout_id, workout_date FROM Workouts WHERE workout_id = ?",
        (1,))

    # 7. Cascade-delete child lookup (uses PK on WorkoutExercises(workout_id, ...)).
    report(conn,
        "GET /api/workouts/<id> children (uses WorkoutExercises PK)",
        "SELECT exercise_id, sets FROM WorkoutExercises WHERE workout_id = ?",
        (1,))

    print("\nDone.")


if __name__ == "__main__":
    main()
