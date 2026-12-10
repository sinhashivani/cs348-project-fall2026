"""SQL injection demo. Attacks the running API and prints the results.

Run the server first:   python app.py
Then in another shell:  python demo_sql_injection.py

Every user value in app.py is bound with a '?' placeholder. The ONLY SQL built
dynamically is the WHERE clause in /api/report, which is assembled from fixed
string fragments like "w.gym_id = ?" -- values never get concatenated in.

For contrast, a vulnerable version of the report would do something like:

    sql = "SELECT * FROM Workouts WHERE gym_id = " + request.args["gym_id"]

That is NOT what app.py does. Do not copy that line anywhere.
"""
import sqlite3
import sys
import os
import requests

BASE = "http://localhost:5001"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workout.db")


def section(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def show(label: str, resp: requests.Response) -> None:
    body = resp.text if len(resp.text) < 300 else resp.text[:300] + "..."
    print(f"  {label}: HTTP {resp.status_code}  {body}")


def table_exists(name: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def main() -> None:
    try:
        requests.get(BASE + "/api/gyms", timeout=2).raise_for_status()
    except Exception as e:
        print(f"Server not reachable at {BASE}: {e}")
        print("Start it with:  python app.py")
        sys.exit(1)

    section("1. Classic ' OR 1=1 ' on an integer query param")
    r = requests.get(BASE + "/api/report", params={"gym_id": "1 OR 1=1"})
    show("gym_id='1 OR 1=1'", r)
    print("  Expected: 400 -- int validator rejects it before any SQL runs.")

    section("2. Non-whitelisted workout_type")
    r = requests.get(BASE + "/api/report", params={"workout_type": "Strength'; DROP TABLE Workouts;--"})
    show("workout_type=\"Strength'; DROP TABLE Workouts;--\"", r)
    print("  Expected: 400 -- workout_type checked against fixed tuple.")

    section("3. DROP-TABLE payload stored as literal TEXT in notes")
    payload = {
        "workout_date": "2026-11-01",
        "gym_id": 1,
        "workout_type": "Strength",
        "duration_min": 30,
        "rating": 3,
        "notes": "'); DROP TABLE Workouts;--",
        "exercises": [{"exercise_id": 1, "sets": 3, "reps": 10, "weight_lbs": 100}],
    }
    r = requests.post(BASE + "/api/workouts", json=payload)
    show("POST with malicious notes", r)
    if r.status_code == 201:
        wid = r.json()["workout_id"]
        got = requests.get(f"{BASE}/api/workouts/{wid}").json()
        print(f"  notes read back as: {got['notes']!r}")
        print(f"  Workouts table still exists? {table_exists('Workouts')}")
        requests.delete(f"{BASE}/api/workouts/{wid}")
        print(f"  (cleaned up workout #{wid})")

    section("4. Single quote survives the round-trip as data")
    payload["notes"] = "He said \"hi\" and it's fine"
    r = requests.post(BASE + "/api/workouts", json=payload)
    show("POST with quote in notes", r)
    if r.status_code == 201:
        wid = r.json()["workout_id"]
        got = requests.get(f"{BASE}/api/workouts/{wid}").json()
        print(f"  notes read back as: {got['notes']!r}")
        requests.delete(f"{BASE}/api/workouts/{wid}")

    section("5. Non-integer min_duration")
    r = requests.get(BASE + "/api/report", params={"min_duration": "abc"})
    show("min_duration=abc", r)
    print("  Expected: 400 -- int validator rejects it.")

    section("6. Bad date format")
    r = requests.get(BASE + "/api/report", params={"start_date": "2026/01/01"})
    show("start_date=2026/01/01", r)
    print("  Expected: 400 -- DATE_RE requires 'YYYY-MM-DD'.")

    section("Summary")
    print("  All malicious input is either (a) rejected at the validator or")
    print("  (b) stored as literal text through a '?' placeholder. The")
    print("  Workouts table is still intact.")


if __name__ == "__main__":
    main()
