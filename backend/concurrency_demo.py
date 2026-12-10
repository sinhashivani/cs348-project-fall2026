"""Concurrency demo: two sqlite3 connections to the same workout.db.

Shows three things from the Stage 3 rubric:
  (a) a second writer gets "database is locked" (or waits) while the first
      holds BEGIN IMMEDIATE
  (b) a reader inside a transaction keeps seeing its snapshot while another
      connection commits a change (WAL isolation / snapshot semantics)
  (c) a failed INSERT in the middle of a workout rolls back completely --
      no orphan WorkoutExercises rows remain

Docs (see STAGE3_DEMO.md for the full reading list):
  https://sqlite.org/lang_transaction.html
  https://sqlite.org/isolation.html
  https://sqlite.org/wal.html

Run from backend/:  python concurrency_demo.py
"""
import os
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "workout.db")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, isolation_level=None, timeout=0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    # timeout=0 here on purpose: we WANT the "locked" error to surface fast
    # so we can show it. In app.py we use busy_timeout=5000 so real callers wait.
    return conn


def section(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# ---------------------------------------------------------------------------
def demo_a_writer_blocks_writer() -> None:
    section("(a) writer vs writer: second BEGIN IMMEDIATE sees 'database is locked'")
    c1 = connect()
    c2 = connect()
    c1.execute("BEGIN IMMEDIATE")
    print("  conn1: BEGIN IMMEDIATE (write lock acquired)")
    try:
        c2.execute("BEGIN IMMEDIATE")
        print("  conn2: BEGIN IMMEDIATE -- UNEXPECTEDLY succeeded")
    except sqlite3.OperationalError as e:
        print(f"  conn2: BEGIN IMMEDIATE -> OperationalError: {e}")
    c1.execute("COMMIT")
    print("  conn1: COMMIT (lock released)")
    c2.execute("BEGIN IMMEDIATE")
    c2.execute("COMMIT")
    print("  conn2: BEGIN IMMEDIATE / COMMIT now succeeds")
    c1.close(); c2.close()


# ---------------------------------------------------------------------------
def demo_b_reader_snapshot() -> None:
    section("(b) reader snapshot: conn1 sees the pre-change count after conn2 commits")
    c1 = connect()
    c2 = connect()

    # Ensure a known row exists; pick any Workouts row id.
    row = c1.execute("SELECT workout_id, duration_min FROM Workouts ORDER BY workout_id LIMIT 1").fetchone()
    if row is None:
        print("  (empty DB -- run init_db.py first)")
        c1.close(); c2.close()
        return
    wid, original_dur = row["workout_id"], row["duration_min"]
    print(f"  starting state: workout #{wid} duration = {original_dur}")

    # conn1: start a read transaction and read the duration
    c1.execute("BEGIN")
    dur_before = c1.execute("SELECT duration_min FROM Workouts WHERE workout_id = ?", (wid,)).fetchone()[0]
    print(f"  conn1 BEGIN, reads duration = {dur_before}")

    # conn2: commit a change
    new_dur = original_dur + 999
    c2.execute("BEGIN IMMEDIATE")
    c2.execute("UPDATE Workouts SET duration_min = ? WHERE workout_id = ?", (new_dur, wid))
    c2.execute("COMMIT")
    print(f"  conn2: UPDATE ... SET duration_min = {new_dur} / COMMIT")

    # conn1: still inside its transaction -- should see the OLD value
    dur_still = c1.execute("SELECT duration_min FROM Workouts WHERE workout_id = ?", (wid,)).fetchone()[0]
    print(f"  conn1 (still in BEGIN) reads duration = {dur_still}  <-- unchanged snapshot")
    c1.execute("COMMIT")
    dur_after = c1.execute("SELECT duration_min FROM Workouts WHERE workout_id = ?", (wid,)).fetchone()[0]
    print(f"  conn1 COMMIT, fresh read duration = {dur_after}  <-- now sees conn2's change")

    # restore
    c1.execute("UPDATE Workouts SET duration_min = ? WHERE workout_id = ?", (original_dur, wid))
    c1.close(); c2.close()


# ---------------------------------------------------------------------------
def demo_c_rollback_no_orphans() -> None:
    section("(c) failed insert in the middle of a workout rolls back completely")
    c = connect()

    gym_id = c.execute("SELECT gym_id FROM Gyms LIMIT 1").fetchone()[0]
    good_ex = c.execute("SELECT exercise_id FROM Exercises LIMIT 1").fetchone()[0]
    bad_ex = 999999  # no such exercise -> FK violation

    before_w  = c.execute("SELECT COUNT(*) FROM Workouts").fetchone()[0]
    before_we = c.execute("SELECT COUNT(*) FROM WorkoutExercises").fetchone()[0]
    print(f"  before: Workouts={before_w}  WorkoutExercises={before_we}")

    try:
        c.execute("BEGIN IMMEDIATE")
        cur = c.execute(
            "INSERT INTO Workouts(workout_date, gym_id, workout_type, duration_min, rating, notes) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("2026-11-01", gym_id, "Strength", 30, 4, "demo_c"),
        )
        wid = cur.lastrowid
        # First exercise OK
        c.execute(
            "INSERT INTO WorkoutExercises(workout_id, exercise_id, sets, reps, weight_lbs) "
            "VALUES (?, ?, ?, ?, ?)",
            (wid, good_ex, 3, 10, 100),
        )
        # Second insert fails -> FK violation
        c.execute(
            "INSERT INTO WorkoutExercises(workout_id, exercise_id, sets, reps, weight_lbs) "
            "VALUES (?, ?, ?, ?, ?)",
            (wid, bad_ex, 3, 10, 100),
        )
        c.execute("COMMIT")
        print("  UNEXPECTEDLY committed")
    except sqlite3.IntegrityError as e:
        c.execute("ROLLBACK")
        print(f"  caught IntegrityError: {e}")
        print("  -> ROLLBACK issued")

    after_w  = c.execute("SELECT COUNT(*) FROM Workouts").fetchone()[0]
    after_we = c.execute("SELECT COUNT(*) FROM WorkoutExercises").fetchone()[0]
    print(f"  after:  Workouts={after_w}  WorkoutExercises={after_we}")
    assert (after_w, after_we) == (before_w, before_we), "rollback left orphans!"
    print("  no orphan rows. Rollback is all-or-nothing.")
    c.close()


def main() -> None:
    if not os.path.exists(DB_PATH):
        raise SystemExit(f"{DB_PATH} not found. Run `python init_db.py` first.")
    demo_a_writer_blocks_writer()
    demo_b_reader_snapshot()
    demo_c_rollback_no_orphans()
    print("\nAll three scenarios ran.")


if __name__ == "__main__":
    main()
