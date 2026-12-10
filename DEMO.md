# Stage 2 Demo Script (5 minutes, verbatim)

Read sentence-by-sentence while screen-recording. ~150 words per minute → ~5 minutes total. Stage directions are in `(parentheses)`.

**Setup before recording:**

- Terminal 1: `cd backend && python app.py` (Flask on :5001).
- Terminal 2: `cd frontend && npm run dev` (Vite on :5173).
- Browser tab A: open <http://localhost:5173>.
- Editor tab B: `backend/schema.sql` open.
- Editor tab C: `backend/app.py` open (scroll to line ~56, the lookup endpoints).
- Editor tab D: `frontend/src/main.ts` open (scroll to `fillSelect` and `addExerciseRow`).

---

## 0:00 – 0:30 — Intro

> Hi, this is my CS348 Stage 2 project — a workout tracker. The back end is Flask with raw SQL on SQLite, no ORM, and the front end is vanilla TypeScript with Vite. In this demo I'll cover the database design, then Requirement 1 — adding, editing, and deleting data on a main table and its supporting table through one interface — and then Requirement 2 — a report interface that filters by database-driven inputs and shows statistics, before and after a data change.

## 0:30 – 1:30 — Database design

**(Switch to Editor tab B — `schema.sql`.)**

> Here's my schema. I have five tables. Three are lookups: Gyms, MuscleGroups, and Exercises. Each has an integer primary key, and Exercises has a foreign key into MuscleGroups because every exercise belongs to one muscle group.

> Workouts is my main table — the one Requirement 1 talks about. Each row has a primary-key workout_id, a foreign key into Gyms, a date, a type constrained by a CHECK to Strength, Cardio, or Mixed, a positive duration in minutes, a rating from one to five, and optional notes.

> WorkoutExercises is my supporting table. It has a composite primary key over workout_id and exercise_id, foreign keys to both parents, CHECK constraints on sets, reps, and weight, and — importantly — the foreign key into Workouts is declared ON DELETE CASCADE, so deleting a workout removes its exercise rows automatically.

## 1:30 – 3:00 — Requirement 1: add, edit, delete

**(Switch to the browser.)**

> Requirement 1 says I need one interface to add, edit, and delete data on a main table, along with the related rows in a supporting table. My main table is Workouts, my supporting table is WorkoutExercises, and they're edited together as a single unit. Watch.

**(Click + New workout.)**

> A modal opens. I'll enter today's date, pick Iron Paradise as the gym, type Strength, 45 minutes, rating 4.

**(Fill in the fields.)**

> Now the exercise rows — and this is where my filtered drop-down lives. Watch the Exercise drop-down when I change the Muscle Group next to it.

**(In exercise row 1, click Muscle Group → pick Chest.)**

> I picked Chest, and the Exercise drop-down now only shows chest exercises. Bench Press, 3 sets of 10 at 135 pounds. I'll add a second row.

**(Click + Add exercise, pick Back → Pull Up, 3 x 8.)**

> Back muscle group, Pull Up, 3 sets of 8. Save workout.

**(Click Save. Modal closes. Row appears at top of table.)**

> On the back end, that was one transaction — it inserted one row into Workouts and two rows into WorkoutExercises.

> Now editing. I'll click Edit on the row I just created.

**(Click Edit. Modal reopens pre-filled.)**

> The modal reopens, pre-populated with the workout and its two exercises — and notice each row's Muscle Group drop-down is also pre-selected. I'll bump the duration to 60 and remove the Pull Up row. Update workout.

**(Click Save. Modal closes.)**

> That was another single transaction that updated Workouts and replaced its WorkoutExercises.

> Now delete. Click Delete, confirm.

**(Click Delete, then confirm in the browser dialog.)**

> The row is gone — and because WorkoutExercises has ON DELETE CASCADE, its exercise rows were removed in the same statement. So Requirement 1 is complete: add, edit, and delete on both the main table and the supporting table, in one interface.

## 3:00 – 4:30 — Requirement 2: filter, report, before and after

**(Scroll to the Report section.)**

> Requirement 2 is the report interface. The user picks what to filter on, and sees the matching rows plus some statistics. My form has eight optional inputs: a date range, gym, muscle group, workout type, a duration range, and a minimum rating. Every drop-down is pulled from the database. And the results refresh live as I change inputs.

**(Change Gym to Iron Paradise — table updates on screen.)**

> Live update. Let me scope it: From October 1st, To today, Gym equals Iron Paradise.

**(Set From = 2026-10-01, To = today, Gym = Iron Paradise.)**

> My four statistics are workout count, total minutes, average duration, and average rating — computed over the filtered set using SQL aggregates. Let me click Run report so the timestamp sticks on screen for the before snapshot.

**(Click Run report. "report generated at HH:MM:SS" appears.)**

> Workout count is N, total minutes M, average duration D, average rating R — generated at this time. That's the before.

> Now I'll add one workout that matches those filters.

**(Scroll up. Click + New workout. Fill: today's date, Iron Paradise, any type, 50 min, rating 5, one exercise. Save.)**

> Quick one — today, Iron Paradise, 50 minutes, rating 5. Save.

**(Scroll back to the Report section.)**

> The live update already re-ran — but I'll click Run report again for a fresh timestamp so you can see the after.

**(Click Run report.)**

> Workout count went from N to N plus one. Total minutes went up by 50. Average rating ticked up because I rated the new one five. Timestamp is the new one. That's the before-and-after comparison that Requirement 2 asks for.

> Important note: every filter value in the SQL is bound with a question-mark placeholder — nothing gets concatenated into SQL. If I try `gym_id=1 OR 1=1`, the back end rejects it with a 400.

## 4:30 – 5:00 — Dynamic drop-downs built from the database

**(Switch to Editor tab C — `app.py`, lines ~56–76.)**

> Last point. The rubric requires drop-downs to be built from database data, not hard-coded. Here are my four lookup endpoints — gyms, muscle-groups, exercises, workout-types — each one is a plain SELECT.

**(Switch to Editor tab D — `main.ts`. Point at `fillSelect`.)**

> In the front end, `fillSelect` takes the rows the API returned and builds the option elements at runtime. I call it for every drop-down on both pages.

**(Scroll to `addExerciseRow`, point at the muscle-group `change` handler.)**

> And here's the filtered drop-down you saw earlier. When the user picks a muscle group, I filter the already-loaded exercises array by `muscle_group_id` and rebuild the Exercise options — no extra network call, and nothing about exercises or muscle groups is hard-coded anywhere in the UI. Thanks.

---

## Timing check

Roughly 760 spoken words → about 5 minutes at 150 wpm. If you're running long, trim the intro and the SQL-injection sentence.
