"""Recreate backend/workout.db from schema.sql and seed deterministic sample data.

Run from the backend/ directory:
    python init_db.py           # ~35 workouts (demo)
    python init_db.py --big     # ~20,000 workouts (for index benchmarks)
"""
import argparse
import os
import random
import sqlite3
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "workout.db")
SCHEMA_PATH = os.path.join(HERE, "schema.sql")

# Deterministic seed so every reset produces the same sample data.
rng = random.Random(348)

GYMS = [
    ("Iron Paradise", "West Lafayette"),
    ("CoRec",         "West Lafayette"),
    ("Planet Fitness","Lafayette"),
    ("Anytime Fitness","Indianapolis"),
]

MUSCLE_GROUPS = ["Chest", "Back", "Legs", "Shoulders", "Arms", "Core", "Cardio"]

# (exercise name, muscle group, equipment)
EXERCISES = [
    ("Bench Press",       "Chest",     "Barbell"),
    ("Incline Dumbbell Press","Chest", "Dumbbell"),
    ("Push Up",           "Chest",     "None"),
    ("Deadlift",          "Back",      "Barbell"),
    ("Pull Up",           "Back",      "Bar"),
    ("Seated Row",        "Back",      "Cable"),
    ("Back Squat",        "Legs",      "Barbell"),
    ("Leg Press",         "Legs",      "Machine"),
    ("Romanian Deadlift", "Legs",      "Barbell"),
    ("Overhead Press",    "Shoulders", "Barbell"),
    ("Lateral Raise",     "Shoulders", "Dumbbell"),
    ("Bicep Curl",        "Arms",      "Dumbbell"),
    ("Tricep Pushdown",   "Arms",      "Cable"),
    ("Plank",             "Core",      "None"),
    ("Hanging Leg Raise", "Core",      "Bar"),
    ("Treadmill Run",     "Cardio",    "Treadmill"),
    ("Stationary Bike",   "Cardio",    "Bike"),
    ("Rowing Machine",    "Cardio",    "Rower"),
]

WORKOUT_TYPES = ("Strength", "Cardio", "Mixed")

# Window: Sep 1 2026 through today (2026-12-09). No future dates.
START_DATE = date(2026, 9, 1)
END_DATE   = date(2026, 12, 9)
NUM_WORKOUTS_SMALL = 35
NUM_WORKOUTS_BIG   = 20_000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--big", action="store_true",
                        help=f"seed ~{NUM_WORKOUTS_BIG} workouts (for index benchmarks)")
    args = parser.parse_args()
    num_workouts = NUM_WORKOUTS_BIG if args.big else NUM_WORKOUTS_SMALL

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")

        cur = conn.cursor()

        cur.executemany("INSERT INTO Gyms(name, city) VALUES (?, ?)", GYMS)
        cur.executemany("INSERT INTO MuscleGroups(name) VALUES (?)",
                        [(m,) for m in MUSCLE_GROUPS])

        mg_ids = {name: mg_id for mg_id, name in
                  cur.execute("SELECT muscle_group_id, name FROM MuscleGroups")}

        cur.executemany(
            "INSERT INTO Exercises(name, muscle_group_id, equipment) VALUES (?, ?, ?)",
            [(name, mg_ids[mg], eq) for (name, mg, eq) in EXERCISES],
        )

        gym_ids = [row[0] for row in cur.execute("SELECT gym_id FROM Gyms")]
        ex_rows = list(cur.execute(
            "SELECT e.exercise_id, mg.name FROM Exercises e "
            "JOIN MuscleGroups mg ON mg.muscle_group_id = e.muscle_group_id"
        ))
        cardio_ex = [eid for (eid, mg) in ex_rows if mg == "Cardio"]
        strength_ex = [eid for (eid, mg) in ex_rows if mg != "Cardio"]

        total_days = (END_DATE - START_DATE).days
        for _ in range(num_workouts):
            d = START_DATE + timedelta(days=rng.randint(0, total_days))
            gym_id = rng.choice(gym_ids)
            wtype = rng.choice(WORKOUT_TYPES)
            duration = rng.randint(25, 90)
            rating = rng.randint(2, 5)
            notes = rng.choice(["", "Felt strong", "Tired", "PR day", "Easy session"])

            cur.execute(
                "INSERT INTO Workouts(workout_date, gym_id, workout_type, duration_min, rating, notes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (d.isoformat(), gym_id, wtype, duration, rating, notes),
            )
            workout_id = cur.lastrowid

            if wtype == "Cardio":
                pool = cardio_ex
            elif wtype == "Strength":
                pool = strength_ex
            else:
                pool = strength_ex + cardio_ex

            n_ex = rng.randint(1, min(4, len(pool)))
            chosen = rng.sample(pool, n_ex)
            for eid in chosen:
                sets = rng.randint(2, 5)
                reps = rng.randint(5, 15)
                weight = 0.0 if eid in cardio_ex else float(rng.choice([45, 65, 95, 115, 135, 155, 185, 205]))
                cur.execute(
                    "INSERT INTO WorkoutExercises(workout_id, exercise_id, sets, reps, weight_lbs) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (workout_id, eid, sets, reps, weight),
                )

        conn.commit()
        n_w = cur.execute("SELECT COUNT(*) FROM Workouts").fetchone()[0]
        n_we = cur.execute("SELECT COUNT(*) FROM WorkoutExercises").fetchone()[0]
        print(f"Initialized {DB_PATH}: {n_w} workouts, {n_we} workout-exercise rows.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
