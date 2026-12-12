# CS348 Workout Tracker

A database-backed workout tracker built with Flask, SQLite (raw SQL through Python's `sqlite3`, no ORM) and a Vite + TypeScript frontend.

**Live app:** <http://34.61.67.109> (hosted on a Google Cloud Compute Engine VM through 12/23/2026)

## Run locally

Backend (in `backend/`):

```
venv\Scripts\activate          # Windows; use `source venv/bin/activate` elsewhere
pip install -r requirements.txt
python init_db.py              # creates workout.db with sample data
python app.py                  # runs on http://localhost:5001
```

Frontend (in `frontend/`):

```
npm install
npm run dev                    # http://localhost:5173
```

Open <http://localhost:5173>. The **Workouts** page adds, edits and deletes workouts, and the **Report** page filters workouts and shows statistics.

## Database

The schema is in `backend/schema.sql`. `Workouts` is the main table, and `WorkoutExercises` holds the exercises for each workout. Deleting a workout also deletes its exercise rows through `ON DELETE CASCADE`.

- **SQL injection:** every query in `backend/app.py` uses `?` placeholders, and user input is never added to SQL text.
- **Indexes:** each index is matched to the report or feature it supports in `STAGE3_DEMO.md`.
- **Transactions:** writes use `BEGIN IMMEDIATE / COMMIT / ROLLBACK`, the report's queries run in one read transaction, and WAL mode is on.

## AI Usage

I used Claude throughout this project to get support with basic debugging and deploying the app to Google Cloud, as well as writing the README.md and formatting other files for cleanliness. 

To check this work, I ran the app locally and went through the full workflow myself: adding, editing and deleting workouts, and confirming that the report's numbers changed after each change. After the deployment, I opened the live site at <http://34.61.67.109> and confirmed that it loads and works the same way.
