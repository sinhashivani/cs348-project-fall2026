PRAGMA foreign_keys = ON;

CREATE TABLE Gyms (
    gym_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name   TEXT NOT NULL UNIQUE,
    city   TEXT NOT NULL
);

CREATE TABLE MuscleGroups (
    muscle_group_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE
);

CREATE TABLE Exercises (
    exercise_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    muscle_group_id INTEGER NOT NULL,
    equipment       TEXT NOT NULL DEFAULT 'None',
    FOREIGN KEY (muscle_group_id) REFERENCES MuscleGroups(muscle_group_id)
);

-- MAIN TABLE (Requirement 1)
CREATE TABLE Workouts (
    workout_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_date TEXT    NOT NULL,   -- 'YYYY-MM-DD'
    gym_id       INTEGER NOT NULL,
    workout_type TEXT    NOT NULL CHECK (workout_type IN ('Strength','Cardio','Mixed')),
    duration_min INTEGER NOT NULL CHECK (duration_min > 0),
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    notes        TEXT,
    FOREIGN KEY (gym_id) REFERENCES Gyms(gym_id)
);

-- SUPPORTING TABLE: edited together with its workout
CREATE TABLE WorkoutExercises (
    workout_id  INTEGER NOT NULL,
    exercise_id INTEGER NOT NULL,
    sets        INTEGER NOT NULL CHECK (sets > 0),
    reps        INTEGER NOT NULL CHECK (reps > 0),
    weight_lbs  REAL    NOT NULL DEFAULT 0 CHECK (weight_lbs >= 0),
    PRIMARY KEY (workout_id, exercise_id),
    FOREIGN KEY (workout_id)  REFERENCES Workouts(workout_id) ON DELETE CASCADE,
    FOREIGN KEY (exercise_id) REFERENCES Exercises(exercise_id)
);

-- Indexes (justified in Stage 3; see STAGE3_DEMO.md)
-- Each index is mapped to a specific query in app.py:
--   idx_workouts_date      -> /api/report, date-range filter without gym
--   idx_workouts_gym_date  -> /api/report, gym filter (also covers gym+date)
--   idx_exercises_muscle   -> /api/report, muscle-group EXISTS sub-query
-- A fourth index, idx_we_exercise on WorkoutExercises(exercise_id), was
-- dropped during the Stage 3 audit. EXPLAIN QUERY PLAN showed it was never
-- picked: the top-exercise query filters by workout_id first (through the
-- composite PK on WorkoutExercises) and then does a temp B-tree GROUP BY.
-- bench_indexes.py measured the "speedup" at 1.1x (noise). So it's dropped.
CREATE INDEX idx_workouts_date     ON Workouts(workout_date);
CREATE INDEX idx_workouts_gym_date ON Workouts(gym_id, workout_date);
CREATE INDEX idx_exercises_muscle  ON Exercises(muscle_group_id);
