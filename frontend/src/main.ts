// Workout Tracker frontend. One file: two sections on one page.
// - Requirement 1: Workouts CRUD. Create and Edit both use a <dialog> modal.
// - Requirement 2: Report with 8 filters. Live filtering (results update as
//   inputs change) and an explicit "Run report" button that stamps a time so
//   the before/after comparison is easy to show on camera.
// All drop-downs are built from API calls, never hard-coded. The exercise
// drop-down in each modal row is filtered by a muscle-group drop-down in the
// same row (a classic DB-driven filtered dropdown).

import './style.css'

type Gym = { gym_id: number; name: string; city: string }
type MuscleGroup = { muscle_group_id: number; name: string }
type Exercise = { exercise_id: number; name: string; muscle_group_id: number }
type WType = 'Strength' | 'Cardio' | 'Mixed'

type WorkoutRow = {
  workout_id: number; workout_date: string; workout_type: WType
  duration_min: number; rating: number; notes: string | null
  gym_id: number; gym_name: string
}
type WExerciseIn = { exercise_id: number; sets: number; reps: number; weight_lbs: number }
type WorkoutDetail = WorkoutRow & { exercises: WExerciseIn[] }
type ReportResp = {
  stats: {
    workout_count: number; total_minutes: number
    avg_duration: number; avg_rating: number
    total_volume: number
    top_exercise: { exercise_name: string; total_sets: number } | null
  }
  workouts: Array<{
    workout_id: number; workout_date: string; workout_type: WType
    duration_min: number; rating: number; gym_name: string
  }>
}

const esc = (s: string) =>
  s.replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!))

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  const text = await res.text()
  const data: unknown = text ? JSON.parse(text) : null
  if (!res.ok) {
    const msg = data && typeof data === 'object' && 'error' in data
      ? String((data as { error: unknown }).error)
      : `HTTP ${res.status}`
    throw new Error(msg)
  }
  return data as T
}

// Lookup data, loaded once at startup.
let gyms: Gym[] = []
let muscleGroups: MuscleGroup[] = []
let exercises: Exercise[] = []
let wtypes: WType[] = []

// Modal state.
let editingId: number | null = null

const app = document.querySelector<HTMLDivElement>('#app')!
app.innerHTML = `
  <h1>Workout Tracker</h1>

  <section class="card">
    <div class="card-header">
      <h2>All workouts</h2>
      <button id="new-btn">+ New workout</button>
    </div>
    <div id="workouts-table">Loading…</div>
  </section>

  <section class="card">
    <h2>Report</h2>
    <form id="rf">
      <div class="grid">
        <label>From <input id="r-start" type="date"></label>
        <label>To <input id="r-end" type="date"></label>
        <label>Gym <select id="r-gym"></select></label>
        <label>Muscle group <select id="r-mg"></select></label>
        <label>Type <select id="r-type"></select></label>
        <label>Min duration <input id="r-mindur" type="number" min="1"></label>
        <label>Max duration <input id="r-maxdur" type="number" min="1"></label>
        <label>Min rating
          <select id="r-minrating">
            <option value="">Any</option>
            <option value="1">1</option><option value="2">2</option>
            <option value="3">3</option><option value="4">4</option><option value="5">5</option>
          </select>
        </label>
      </div>
      <div class="actions">
        <button type="submit">Run report</button>
        <button type="button" id="r-clear">Clear</button>
        <span id="rf-msg" class="msg"></span>
      </div>
    </form>
    <div id="r-stats"></div>
    <div id="r-table">Loading…</div>
  </section>

  <dialog id="workout-modal">
    <form id="wf" method="dialog">
      <h2 id="form-title">New workout</h2>
      <div class="grid">
        <label>Date <input id="f-date" type="date" required></label>
        <label>Gym <select id="f-gym" required></select></label>
        <label>Type <select id="f-type" required></select></label>
        <label>Duration (min) <input id="f-duration" type="number" min="1" required></label>
        <label>Rating
          <select id="f-rating" required>
            <option value="1">1</option><option value="2">2</option>
            <option value="3">3</option><option value="4">4</option><option value="5">5</option>
          </select>
        </label>
        <label class="wide">Notes <input id="f-notes" type="text"></label>
      </div>
      <h3>Exercises</h3>
      <div id="ex-rows"></div>
      <div class="actions">
        <button type="button" id="add-ex">+ Add exercise</button>
      </div>
      <div class="actions">
        <button type="button" id="cancel-btn">Cancel</button>
        <button type="submit" id="save-btn">Save workout</button>
      </div>
      <div id="wf-msg" class="msg"></div>
    </form>
  </dialog>
`

// ---------- helpers ----------
function $<T extends HTMLElement>(sel: string): T {
  return document.querySelector<T>(sel)!
}

function fillSelect<T>(sel: HTMLSelectElement, rows: T[],
                       val: (r: T) => string | number, label: (r: T) => string,
                       withAll = false): void {
  sel.innerHTML = ''
  if (withAll) {
    const o = document.createElement('option'); o.value = ''; o.textContent = 'All'
    sel.appendChild(o)
  }
  for (const r of rows) {
    const o = document.createElement('option')
    o.value = String(val(r))
    o.textContent = label(r)
    sel.appendChild(o)
  }
}

function setMsg(id: string, text: string, isErr = false): void {
  const n = $(`#${id}`)
  n.textContent = text
  n.className = 'msg' + (isErr ? ' err' : text ? ' ok' : '')
}

// ---------- modal form: dynamic exercise rows with filtered dropdown ----------
function addExerciseRow(initial?: WExerciseIn): void {
  const wrap = $('#ex-rows') as HTMLDivElement
  const row = document.createElement('div')
  row.className = 'ex-row'

  // Muscle-group selector (with "All"). Filters this row's exercise dropdown.
  const mgSel = document.createElement('select')
  const allOpt = document.createElement('option')
  allOpt.value = ''; allOpt.textContent = 'All'
  mgSel.appendChild(allOpt)
  for (const mg of muscleGroups) {
    const o = document.createElement('option')
    o.value = String(mg.muscle_group_id); o.textContent = mg.name
    mgSel.appendChild(o)
  }

  // Exercise selector (filtered when muscle-group changes).
  const exSel = document.createElement('select')
  exSel.required = true
  const refillExercises = (mgId: number | null, preserveId?: number): void => {
    exSel.innerHTML = ''
    const list = mgId === null ? exercises : exercises.filter(e => e.muscle_group_id === mgId)
    for (const ex of list) {
      const o = document.createElement('option')
      o.value = String(ex.exercise_id); o.textContent = ex.name
      exSel.appendChild(o)
    }
    if (preserveId !== undefined && list.some(e => e.exercise_id === preserveId)) {
      exSel.value = String(preserveId)
    }
  }
  refillExercises(null)

  mgSel.addEventListener('change', () => {
    const v = mgSel.value
    refillExercises(v === '' ? null : Number(v))
  })

  // If an initial row is given (edit mode), pre-select its muscle group and exercise.
  if (initial) {
    const ex = exercises.find(e => e.exercise_id === initial.exercise_id)
    if (ex) {
      mgSel.value = String(ex.muscle_group_id)
      refillExercises(ex.muscle_group_id, initial.exercise_id)
    } else {
      exSel.value = String(initial.exercise_id)
    }
  }

  const sets = numInput('sets', initial?.sets ?? 3)
  const reps = numInput('reps', initial?.reps ?? 10)
  const weight = numInput('weight', initial?.weight_lbs ?? 0, 0, 0.5)

  const rm = document.createElement('button')
  rm.type = 'button'; rm.textContent = 'Remove'
  rm.addEventListener('click', () => {
    if (wrap.children.length > 1) row.remove()
  })

  row.append(
    labelled('Muscle group', mgSel),
    labelled('Exercise', exSel),
    labelled('Sets', sets),
    labelled('Reps', reps),
    labelled('Weight (lbs)', weight),
    rm,
  )
  wrap.appendChild(row)
}

function labelled(text: string, input: HTMLElement): HTMLElement {
  const l = document.createElement('label')
  l.textContent = text + ' '
  l.appendChild(input)
  return l
}
function numInput(name: string, val: number, min = 1, step = 1): HTMLInputElement {
  const i = document.createElement('input')
  i.type = 'number'; i.name = name; i.required = true
  i.min = String(min); i.step = String(step); i.value = String(val)
  return i
}

function readExerciseRows(): WExerciseIn[] {
  const out: WExerciseIn[] = []
  document.querySelectorAll<HTMLDivElement>('#ex-rows .ex-row').forEach((row) => {
    const sels = row.querySelectorAll<HTMLSelectElement>('select')
    // sels[0] = muscle group filter (not submitted); sels[1] = exercise
    const nums = row.querySelectorAll<HTMLInputElement>('input[type=number]')
    out.push({
      exercise_id: Number(sels[1].value),
      sets: Number(nums[0].value),
      reps: Number(nums[1].value),
      weight_lbs: Number(nums[2].value),
    })
  })
  return out
}

// ---------- modal open / close ----------
async function openModal(id: number | null): Promise<void> {
  const dialog = $<HTMLDialogElement>('#workout-modal')
  editingId = id
  setMsg('wf-msg', '')
  $('#ex-rows').innerHTML = ''

  if (id === null) {
    ;(document.querySelector<HTMLFormElement>('#wf')!).reset()
    $('#form-title').textContent = 'New workout'
    $<HTMLButtonElement>('#save-btn').textContent = 'Save workout'
    addExerciseRow()
  } else {
    try {
      const w = await api<WorkoutDetail>(`/api/workouts/${id}`)
      $<HTMLInputElement>('#f-date').value = w.workout_date
      $<HTMLSelectElement>('#f-gym').value = String(w.gym_id)
      $<HTMLSelectElement>('#f-type').value = w.workout_type
      $<HTMLInputElement>('#f-duration').value = String(w.duration_min)
      $<HTMLSelectElement>('#f-rating').value = String(w.rating)
      $<HTMLInputElement>('#f-notes').value = w.notes ?? ''
      for (const ex of w.exercises) addExerciseRow(ex)
      if (w.exercises.length === 0) addExerciseRow()
      $('#form-title').textContent = `Editing workout #${id}`
      $<HTMLButtonElement>('#save-btn').textContent = 'Update workout'
    } catch (e) {
      alert((e as Error).message)
      return
    }
  }
  dialog.showModal()
}

function closeModal(): void {
  $<HTMLDialogElement>('#workout-modal').close()
}

// ---------- workouts table ----------
async function refreshWorkouts(): Promise<void> {
  const rows = await api<WorkoutRow[]>('/api/workouts')
  const table = $('#workouts-table')
  if (rows.length === 0) { table.innerHTML = '<p>No workouts yet.</p>'; return }
  const head = '<tr><th>Date</th><th>Gym</th><th>Type</th><th>Duration</th>' +
    '<th>Rating</th><th>Notes</th><th></th></tr>'
  const body = rows.map((w) => `
    <tr>
      <td>${esc(w.workout_date)}</td>
      <td>${esc(w.gym_name)}</td>
      <td>${esc(w.workout_type)}</td>
      <td>${w.duration_min} min</td>
      <td>${w.rating}</td>
      <td>${esc(w.notes ?? '')}</td>
      <td>
        <button data-edit="${w.workout_id}">Edit</button>
        <button data-del="${w.workout_id}">Delete</button>
      </td>
    </tr>`).join('')
  table.innerHTML = `<table><thead>${head}</thead><tbody>${body}</tbody></table>`
}

// ---------- report ----------
async function runReport(fromButton = false): Promise<void> {
  const qs = new URLSearchParams()
  const put = (k: string, v: string) => { if (v) qs.set(k, v) }
  put('start_date', $<HTMLInputElement>('#r-start').value)
  put('end_date',   $<HTMLInputElement>('#r-end').value)
  put('gym_id',          $<HTMLSelectElement>('#r-gym').value)
  put('muscle_group_id', $<HTMLSelectElement>('#r-mg').value)
  put('workout_type',    $<HTMLSelectElement>('#r-type').value)
  put('min_duration', $<HTMLInputElement>('#r-mindur').value)
  put('max_duration', $<HTMLInputElement>('#r-maxdur').value)
  put('min_rating',   $<HTMLSelectElement>('#r-minrating').value)

  try {
    const data = await api<ReportResp>(`/api/report${qs.toString() ? '?' + qs : ''}`)
    const s = data.stats
    const top = s.top_exercise
      ? `${esc(s.top_exercise.exercise_name)} (${s.top_exercise.total_sets} sets)`
      : '—'
    $('#r-stats').innerHTML =
      `<p><b>${s.workout_count}</b> workouts · ` +
      `total <b>${s.total_minutes}</b> min · ` +
      `avg duration <b>${s.avg_duration.toFixed(1)}</b> min · ` +
      `avg rating <b>${s.avg_rating.toFixed(2)}</b> · ` +
      `volume <b>${s.total_volume.toFixed(0)}</b> lbs · ` +
      `top exercise <b>${top}</b></p>`
    const table = $('#r-table')
    if (data.workouts.length === 0) {
      table.innerHTML = '<p>No workouts match these filters.</p>'
    } else {
      const head = '<tr><th>Date</th><th>Gym</th><th>Type</th><th>Duration</th><th>Rating</th></tr>'
      const body = data.workouts.map((w) => `
        <tr><td>${esc(w.workout_date)}</td><td>${esc(w.gym_name)}</td>
        <td>${esc(w.workout_type)}</td><td>${w.duration_min} min</td>
        <td>${w.rating}</td></tr>`).join('')
      table.innerHTML = `<table><thead>${head}</thead><tbody>${body}</tbody></table>`
    }
    if (fromButton) {
      setMsg('rf-msg', `report generated at ${new Date().toLocaleTimeString()}`)
    }
  } catch (e) {
    setMsg('rf-msg', (e as Error).message, true)
  }
}

// ---------- startup ----------
async function main(): Promise<void> {
  try {
    ;[gyms, muscleGroups, exercises, wtypes] = await Promise.all([
      api<Gym[]>('/api/gyms'),
      api<MuscleGroup[]>('/api/muscle-groups'),
      api<Exercise[]>('/api/exercises'),
      api<WType[]>('/api/workout-types'),
    ])
  } catch (e) {
    $('#workouts-table').textContent = `Failed to load lookups: ${(e as Error).message}`
    return
  }

  fillSelect($<HTMLSelectElement>('#f-gym'),  gyms,   (g) => g.gym_id, (g) => `${g.name} (${g.city})`)
  fillSelect($<HTMLSelectElement>('#f-type'), wtypes, (t) => t,        (t) => t)
  fillSelect($<HTMLSelectElement>('#r-gym'),  gyms,   (g) => g.gym_id, (g) => g.name, true)
  fillSelect($<HTMLSelectElement>('#r-mg'),   muscleGroups, (m) => m.muscle_group_id, (m) => m.name, true)
  fillSelect($<HTMLSelectElement>('#r-type'), wtypes, (t) => t,        (t) => t, true)

  await refreshWorkouts()
  await runReport()  // populate the report with no filters on first load

  // Wire modal open/close.
  $('#new-btn').addEventListener('click', () => { void openModal(null) })
  $('#cancel-btn').addEventListener('click', closeModal)

  $<HTMLFormElement>('#wf').addEventListener('submit', async (ev) => {
    ev.preventDefault()
    const payload = {
      workout_date: $<HTMLInputElement>('#f-date').value,
      gym_id: Number($<HTMLSelectElement>('#f-gym').value),
      workout_type: $<HTMLSelectElement>('#f-type').value as WType,
      duration_min: Number($<HTMLInputElement>('#f-duration').value),
      rating: Number($<HTMLSelectElement>('#f-rating').value),
      notes: $<HTMLInputElement>('#f-notes').value,
      exercises: readExerciseRows(),
    }
    try {
      if (editingId === null) {
        await api('/api/workouts', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
      } else {
        await api(`/api/workouts/${editingId}`, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
      }
      closeModal()
      await refreshWorkouts()
      await runReport()  // keep the report in sync after a data change
    } catch (e) {
      setMsg('wf-msg', (e as Error).message, true)
    }
  })

  $('#add-ex').addEventListener('click', () => addExerciseRow())

  $('#workouts-table').addEventListener('click', async (ev) => {
    const t = ev.target as HTMLElement
    if (t.dataset.edit) { await openModal(Number(t.dataset.edit)); return }
    if (t.dataset.del) {
      const id = Number(t.dataset.del)
      if (!confirm(`Delete workout #${id}?`)) return
      try {
        await api(`/api/workouts/${id}`, { method: 'DELETE' })
        await refreshWorkouts()
        await runReport()
      } catch (e) {
        alert((e as Error).message)
      }
    }
  })

  // Live filtering: any report input change re-runs the query (no timestamp).
  const filterIds = ['#r-start', '#r-end', '#r-gym', '#r-mg', '#r-type',
                     '#r-mindur', '#r-maxdur', '#r-minrating']
  for (const id of filterIds) {
    $(id).addEventListener('change', () => { void runReport() })
  }

  // Explicit "Run report" button stamps a time → used for before/after demo.
  $<HTMLFormElement>('#rf').addEventListener('submit', (ev) => {
    ev.preventDefault(); void runReport(true)
  })
  $('#r-clear').addEventListener('click', () => {
    (document.querySelector<HTMLFormElement>('#rf')!).reset()
    void runReport()
  })
}

void main()
