from contextlib import closing
from datetime import date, timedelta
import sqlite3

from flask import Flask, abort, redirect, render_template_string, request, url_for

app = Flask(__name__)
FIELDS = ["title", "course", "due", "hours", "priority"]
CLASS_FIELDS = ["course", "kind", "day", "start_time", "end_time", "room",
                "instructor", "first_date", "last_date", "every_weeks"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
KIND_COLORS = {"Lecture": "seagreen", "Tutorial": "chocolate", "Lab": "purple"}

# U of T Engineering, winter 2027: https://engineering.calendar.utoronto.ca/sessional-dates
TERM_START, TERM_END = "2027-01-11", "2027-04-13"
DAYS_OFF = {
    "2027-02-15", "2027-02-16", "2027-02-17", "2027-02-18", "2027-02-19",  # study break
    "2027-03-26",  # Good Friday
}

PAGE = """
<h1>Study Planner</h1>
<p><a href="{{ url_for('week') }}">Weekly view</a> | <a href="{{ url_for('classes') }}">Classes</a></p>
<form method="post" action="{{ url_for('save', task_id=task.id) if task else url_for('add') }}">
  <input name="title" placeholder="Task" required value="{{ task.title if task }}">
  <input name="course" placeholder="Course" value="{{ task.course if task }}">
  <input name="due" type="date" required value="{{ task.due if task }}">
  <input name="hours" type="number" min="0" step="0.5" placeholder="Hours" required value="{{ task.hours if task }}">
  <select name="priority">
    {% for p in ["High", "Medium", "Low"] %}
    <option {{ "selected" if p == (task.priority if task else "Medium") }}>{{ p }}</option>
    {% endfor %}
  </select>
  <button>{{ "Save" if task else "Add" }}</button>
  {% if task %}<a href="/">Cancel</a>{% endif %}
</form>
<ul>
{% for t in tasks %}
  <li>
    {% if t.done %}<s>{% endif %}
    {{ t.title }} ({{ t.course }}): due {{ t.due }}, {{ t.hours }} h, {{ t.priority }}
    {% if t.done %}</s>{% endif %}
    <form method="post" action="{{ url_for('toggle', task_id=t.id) }}" style="display:inline">
      <button>{{ "Undo" if t.done else "Done" }}</button>
    </form>
    <a href="{{ url_for('edit', task_id=t.id) }}">Edit</a>
    <form method="post" action="{{ url_for('delete', task_id=t.id) }}" style="display:inline">
      <button>Delete</button>
    </form>
  </li>
{% endfor %}
</ul>
"""

WEEK_PAGE = """
<!doctype html>
<title>Weekly view</title>
<h1>Weekly view</h1>
<p><a href="{{ url_for('home') }}">Task list</a> | <a href="{{ url_for('classes') }}">Classes</a></p>
<div id="calendar"></div>
<script src="https://cdn.jsdelivr.net/npm/fullcalendar@6.1.19/index.global.min.js"></script>
<script>
  const calendar = new FullCalendar.Calendar(document.getElementById("calendar"), {
    initialView: "timeGridWeek",
    slotMinTime: "08:00",
    slotMaxTime: "22:00",
    height: "auto",
    events: "{{ url_for('events') }}"
  });
  calendar.render();
</script>
"""

CLASSES_PAGE = """
<!doctype html>
<title>Classes</title>
<h1>Classes</h1>
<p><a href="{{ url_for('home') }}">Task list</a> | <a href="{{ url_for('week') }}">Weekly view</a></p>
<form method="post" action="{{ url_for('add_class') }}">
  <input name="course" placeholder="Course" required>
  <select name="kind">
    {% for k in kinds %}<option>{{ k }}</option>{% endfor %}
  </select>
  <select name="day">
    {% for d in days %}<option value="{{ loop.index0 }}">{{ d }}</option>{% endfor %}
  </select>
  <input name="start_time" type="time" aria-label="Start time" required>
  to <input name="end_time" type="time" aria-label="End time" required>
  <input name="room" placeholder="Room">
  <input name="instructor" placeholder="Instructor">
  <br>
  <label>From <input name="first_date" type="date" required value="{{ term_start }}"></label>
  <label>until <input name="last_date" type="date" required value="{{ term_end }}"></label>
  <select name="every_weeks">
    <option value="1">Every week</option>
    <option value="2">Every 2 weeks</option>
  </select>
  <button>Add</button>
</form>
<p>For a class every 2 weeks, set "From" to the date of the first one.</p>
<ul>
{% for c in classes %}
  <li>
    {{ days[c.day] }} {{ c.start_time }}-{{ c.end_time }}: {{ c.course }} {{ c.kind }}
    {% if c.room %}in {{ c.room }}{% endif %}
    {% if c.instructor %}with {{ c.instructor }}{% endif %}
    {% if c.every_weeks == 2 %}(every 2 weeks){% endif %}
    <form method="post" action="{{ url_for('delete_class', class_id=c.id) }}" style="display:inline">
      <button>Delete</button>
    </form>
  </li>
{% endfor %}
</ul>
"""


def query(sql, args=()):
    """Run one SQL statement, save it, and return any rows."""
    with closing(sqlite3.connect("planner.db")) as db:
        db.row_factory = sqlite3.Row
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS items(
                id INTEGER PRIMARY KEY, title TEXT, course TEXT, due TEXT,
                hours REAL, priority TEXT, done INTEGER DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS classes(
                id INTEGER PRIMARY KEY, course TEXT, kind TEXT, day INTEGER,
                start_time TEXT, end_time TEXT, room TEXT, instructor TEXT,
                first_date TEXT, last_date TEXT, every_weeks INTEGER)""")
            return db.execute(sql, args).fetchall()


def class_dates(c):
    """List the dates a class meets, as text like 2027-01-11, skipping days off."""
    day = date.fromisoformat(c["first_date"])
    last = date.fromisoformat(c["last_date"])
    day += timedelta(days=(c["day"] - day.weekday()) % 7)  # move to the right weekday
    dates = []
    while day <= last:
        if day.isoformat() not in DAYS_OFF:
            dates.append(day.isoformat())
        day += timedelta(weeks=c["every_weeks"])
    return dates


def show(task=None):
    tasks = query("SELECT * FROM items ORDER BY done, due")
    return render_template_string(PAGE, tasks=tasks, task=task)


@app.get("/")
def home():
    return show()


@app.get("/week")
def week():
    return render_template_string(WEEK_PAGE)


@app.get("/events")
def events():
    """Return tasks and classes as JSON, using the field names FullCalendar expects."""
    deadlines = [{
        "title": f"{t['course']}: {t['title']}" if t["course"] else t["title"],
        "start": t["due"],
        "url": url_for("edit", task_id=t["id"]),
        "color": "gray" if t["done"] else "royalblue",
    } for t in query("SELECT * FROM items")]
    meetings = [{
        "title": f"{c['course']} {c['kind']} {c['room']}".strip(),
        "start": f"{day}T{c['start_time']}",
        "end": f"{day}T{c['end_time']}",
        "color": KIND_COLORS.get(c["kind"], "gray"),
    } for c in query("SELECT * FROM classes") for day in class_dates(c)]
    return deadlines + meetings


@app.get("/classes")
def classes():
    return render_template_string(
        CLASSES_PAGE, classes=query("SELECT * FROM classes ORDER BY day, start_time"),
        days=DAYS, kinds=KIND_COLORS, term_start=TERM_START, term_end=TERM_END)


@app.post("/classes/add")
def add_class():
    query("""INSERT INTO classes(course, kind, day, start_time, end_time, room,
             instructor, first_date, last_date, every_weeks)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
          [request.form[f] for f in CLASS_FIELDS])
    return redirect(url_for("classes"))


@app.post("/classes/delete/<int:class_id>")
def delete_class(class_id):
    query("DELETE FROM classes WHERE id = ?", [class_id])
    return redirect(url_for("classes"))


@app.post("/add")
def add():
    query("INSERT INTO items(title, course, due, hours, priority) VALUES (?, ?, ?, ?, ?)",
          [request.form[f] for f in FIELDS])
    return redirect("/")


@app.get("/edit/<int:task_id>")
def edit(task_id):
    rows = query("SELECT * FROM items WHERE id = ?", [task_id])
    if not rows:
        abort(404)
    return show(rows[0])


@app.post("/save/<int:task_id>")
def save(task_id):
    query("UPDATE items SET title=?, course=?, due=?, hours=?, priority=? WHERE id=?",
          [request.form[f] for f in FIELDS] + [task_id])
    return redirect("/")


@app.post("/toggle/<int:task_id>")
def toggle(task_id):
    query("UPDATE items SET done = 1 - done WHERE id = ?", [task_id])
    return redirect("/")


@app.post("/delete/<int:task_id>")
def delete(task_id):
    query("DELETE FROM items WHERE id = ?", [task_id])
    return redirect("/")