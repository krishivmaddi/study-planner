from contextlib import closing
import sqlite3

from flask import Flask, abort, redirect, render_template_string, request, url_for

app = Flask(__name__)
FIELDS = ["title", "course", "due", "hours", "priority"]

PAGE = """
<h1>Study Planner</h1>
<p><a href="{{ url_for('week') }}">Weekly view</a></p>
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
<p><a href="{{ url_for('home') }}">Task list</a></p>
<div id="calendar"></div>
<script src="https://cdn.jsdelivr.net/npm/fullcalendar@6.1.19/index.global.min.js"></script>
<script>
  const calendar = new FullCalendar.Calendar(document.getElementById("calendar"), {
    initialView: "dayGridWeek",
    height: "auto",
    events: "{{ url_for('events') }}"
  });
  calendar.render();
</script>
"""


def query(sql, args=()):
    """Run one SQL statement, save it, and return any rows."""
    with closing(sqlite3.connect("planner.db")) as db:
        db.row_factory = sqlite3.Row
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS items(
                id INTEGER PRIMARY KEY, title TEXT, course TEXT, due TEXT,
                hours REAL, priority TEXT, done INTEGER DEFAULT 0)""")
            return db.execute(sql, args).fetchall()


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
    """Return every task as JSON, using the field names FullCalendar expects."""
    return [{
        "title": f"{t['course']}: {t['title']}" if t["course"] else t["title"],
        "start": t["due"],
        "url": url_for("edit", task_id=t["id"]),
        "color": "gray" if t["done"] else "royalblue",
    } for t in query("SELECT * FROM items")]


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