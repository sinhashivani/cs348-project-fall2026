"""Workout Tracker backend. Flask + stdlib sqlite3, raw SQL, '?' placeholders only.

Run from backend/:  python app.py   (listens on http://localhost:5001)
"""
import os
import re
import sqlite3
from flask import Flask, g, jsonify, request

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workout.db")
WORKOUT_TYPES = ("Strength", "Cardio", "Mixed")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

app = Flask(__name__)


def db() -> sqlite3.Connection:
    conn = getattr(g, "_db", None)
    if conn is None:
        # isolation_level=None gives manual BEGIN/COMMIT control.
        # WAL lets readers run concurrently with the writer.
        # busy_timeout tells SQLite to wait instead of erroring on contention.
        conn = sqlite3.connect(DB_PATH, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        g._db = conn
    return conn


@app.teardown_appcontext
def _close(_exc):
    conn = getattr(g, "_db", None)
    if conn is not None:
        conn.close()


def err(msg, status=400):
    return jsonify({"error": msg}), status


def as_int(v, field):
    if isinstance(v, bool) or v is None:
        raise ValueError(f"{field} must be an integer")
    try:
        return int(v)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be an integer")


# ---------- lookups (feed the drop-downs) ----------
@app.get("/api/gyms")
def gyms():
    rows = db().execute("SELECT gym_id, name, city FROM Gyms ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/muscle-groups")
def muscle_groups():
    rows = db().execute(
        "SELECT muscle_group_id, name FROM MuscleGroups ORDER BY name"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/exercises")
def exercises():
    rows = db().execute(
        "SELECT exercise_id, name, muscle_group_id FROM Exercises ORDER BY name"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/workout-types")
def workout_types():
    return jsonify(list(WORKOUT_TYPES))


# ---------- Requirement 1: Workouts CRUD ----------
@app.get("/api/workouts")
def list_workouts():
    rows = db().execute(
        "SELECT w.workout_id, w.workout_date, w.workout_type, w.duration_min, "
        "       w.rating, w.notes, w.gym_id, g.name AS gym_name "
        "FROM Workouts w JOIN Gyms g ON g.gym_id = w.gym_id "
        "ORDER BY w.workout_date DESC, w.workout_id DESC"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/workouts/<int:workout_id>")
def get_workout(workout_id):
    w = db().execute(
        "SELECT workout_id, workout_date, workout_type, duration_min, rating, notes, gym_id "
        "FROM Workouts WHERE workout_id = ?",
        (workout_id,),
    ).fetchone()
    if w is None:
        return err("workout not found", 404)
    exs = db().execute(
        "SELECT exercise_id, sets, reps, weight_lbs FROM WorkoutExercises "
        "WHERE workout_id = ?",
        (workout_id,),
    ).fetchall()
    out = dict(w)
    out["exercises"] = [dict(r) for r in exs]
    return jsonify(out)


def parse_payload(data):
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    date_s = data.get("workout_date")
    if not (isinstance(date_s, str) and DATE_RE.match(date_s)):
        raise ValueError("workout_date must be 'YYYY-MM-DD'")
    gym_id = as_int(data.get("gym_id"), "gym_id")
    wtype = data.get("workout_type")
    if wtype not in WORKOUT_TYPES:
        raise ValueError(f"workout_type must be one of {WORKOUT_TYPES}")
    duration = as_int(data.get("duration_min"), "duration_min")
    rating = as_int(data.get("rating"), "rating")
    notes = data.get("notes") or ""
    exs_in = data.get("exercises") or []
    if not isinstance(exs_in, list) or len(exs_in) == 0:
        raise ValueError("exercises must be a non-empty list")
    exs = []
    for i, ex in enumerate(exs_in):
        exs.append({
            "exercise_id": as_int(ex.get("exercise_id"), f"exercises[{i}].exercise_id"),
            "sets":        as_int(ex.get("sets"),        f"exercises[{i}].sets"),
            "reps":        as_int(ex.get("reps"),        f"exercises[{i}].reps"),
            "weight_lbs":  float(ex.get("weight_lbs", 0) or 0),
        })
    return {
        "workout_date": date_s, "gym_id": gym_id, "workout_type": wtype,
        "duration_min": duration, "rating": rating, "notes": notes, "exercises": exs,
    }


@app.post("/api/workouts")
def create_workout():
    try:
        p = parse_payload(request.get_json(silent=True))
    except ValueError as e:
        return err(str(e))
    conn = db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "INSERT INTO Workouts(workout_date, gym_id, workout_type, duration_min, rating, notes) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (p["workout_date"], p["gym_id"], p["workout_type"],
             p["duration_min"], p["rating"], p["notes"]),
        )
        wid = cur.lastrowid
        for ex in p["exercises"]:
            conn.execute(
                "INSERT INTO WorkoutExercises(workout_id, exercise_id, sets, reps, weight_lbs) "
                "VALUES (?, ?, ?, ?, ?)",
                (wid, ex["exercise_id"], ex["sets"], ex["reps"], ex["weight_lbs"]),
            )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        return err(f"integrity error: {e}")
    return jsonify({"workout_id": wid}), 201


@app.put("/api/workouts/<int:workout_id>")
def update_workout(workout_id):
    try:
        p = parse_payload(request.get_json(silent=True))
    except ValueError as e:
        return err(str(e))
    conn = db()
    if conn.execute("SELECT 1 FROM Workouts WHERE workout_id = ?", (workout_id,)).fetchone() is None:
        return err("workout not found", 404)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "UPDATE Workouts SET workout_date = ?, gym_id = ?, workout_type = ?, "
            "    duration_min = ?, rating = ?, notes = ? WHERE workout_id = ?",
            (p["workout_date"], p["gym_id"], p["workout_type"],
             p["duration_min"], p["rating"], p["notes"], workout_id),
        )
        conn.execute("DELETE FROM WorkoutExercises WHERE workout_id = ?", (workout_id,))
        for ex in p["exercises"]:
            conn.execute(
                "INSERT INTO WorkoutExercises(workout_id, exercise_id, sets, reps, weight_lbs) "
                "VALUES (?, ?, ?, ?, ?)",
                (workout_id, ex["exercise_id"], ex["sets"], ex["reps"], ex["weight_lbs"]),
            )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        return err(f"integrity error: {e}")
    return jsonify({"workout_id": workout_id})


@app.delete("/api/workouts/<int:workout_id>")
def delete_workout(workout_id):
    cur = db().execute("DELETE FROM Workouts WHERE workout_id = ?", (workout_id,))
    if cur.rowcount == 0:
        return err("workout not found", 404)
    return jsonify({"deleted": workout_id})


# ---------- Requirement 2: Report ----------
@app.get("/api/report")
def report():
    """Filtered workout report. Every filter optional; values bound with '?'."""
    a = request.args
    where, params = [], []

    def add_int(name, column, op):
        v = a.get(name)
        if not v:
            return
        try:
            params.append(int(v))
        except ValueError:
            raise ValueError(f"{name} must be an integer")
        where.append(f"w.{column} {op} ?")

    try:
        for name in ("start_date", "end_date"):
            v = a.get(name)
            if v:
                if not DATE_RE.match(v):
                    return err(f"{name} must be 'YYYY-MM-DD'")
                where.append("w.workout_date " + (">=" if name == "start_date" else "<=") + " ?")
                params.append(v)
        add_int("gym_id",       "gym_id",       "=")
        add_int("min_duration", "duration_min", ">=")
        add_int("max_duration", "duration_min", "<=")
        add_int("min_rating",   "rating",       ">=")
        wtype = a.get("workout_type")
        if wtype:
            if wtype not in WORKOUT_TYPES:
                return err(f"workout_type must be one of {WORKOUT_TYPES}")
            where.append("w.workout_type = ?")
            params.append(wtype)
        mg = a.get("muscle_group_id")
        if mg:
            try:
                params.append(int(mg))
            except ValueError:
                return err("muscle_group_id must be an integer")
            # EXISTS subquery through WorkoutExercises -> Exercises
            where.append(
                "EXISTS (SELECT 1 FROM WorkoutExercises we "
                "JOIN Exercises e ON e.exercise_id = we.exercise_id "
                "WHERE we.workout_id = w.workout_id AND e.muscle_group_id = ?)"
            )
    except ValueError as e:
        return err(str(e))

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    conn = db()
    # Wrap the report's three SELECTs in one read transaction so every number
    # comes from a single consistent snapshot (see STAGE3 transactions discussion).
    conn.execute("BEGIN")
    try:
        workouts = [dict(r) for r in conn.execute(
            "SELECT w.workout_id, w.workout_date, w.workout_type, w.duration_min, "
            "       w.rating, g.name AS gym_name "
            "FROM Workouts w JOIN Gyms g ON g.gym_id = w.gym_id "
            f"{where_sql} ORDER BY w.workout_date DESC, w.workout_id DESC",
            params,
        ).fetchall()]

        stats = dict(conn.execute(
            "SELECT COUNT(*) AS workout_count, "
            "       COALESCE(SUM(w.duration_min), 0) AS total_minutes, "
            "       COALESCE(AVG(w.duration_min), 0) AS avg_duration, "
            "       COALESCE(AVG(w.rating), 0)       AS avg_rating "
            f"FROM Workouts w {where_sql}",
            params,
        ).fetchone())

        # Total volume across the filtered workouts' exercise rows.
        volume_row = conn.execute(
            "SELECT COALESCE(SUM(we.sets * we.reps * we.weight_lbs), 0) AS total_volume "
            "FROM WorkoutExercises we "
            "WHERE we.workout_id IN ("
            f"    SELECT w.workout_id FROM Workouts w {where_sql}"
            ")",
            params,
        ).fetchone()
        stats["total_volume"] = volume_row["total_volume"]

        # Top exercise by number of sets across the filtered workouts.
        # Rows are found by workout_id through the composite primary key on
        # WorkoutExercises (see schema.sql); no extra index is needed here.
        top = conn.execute(
            "SELECT e.name AS exercise_name, SUM(we.sets) AS total_sets "
            "FROM WorkoutExercises we "
            "JOIN Exercises e ON e.exercise_id = we.exercise_id "
            "WHERE we.workout_id IN ("
            f"    SELECT w.workout_id FROM Workouts w {where_sql}"
            ") "
            "GROUP BY we.exercise_id "
            "ORDER BY total_sets DESC, e.name ASC "
            "LIMIT 1",
            params,
        ).fetchone()
        stats["top_exercise"] = dict(top) if top else None

        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

    return jsonify({"stats": stats, "workouts": workouts})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
