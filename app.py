from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import re
import sqlite3
from zoneinfo import ZoneInfo

from flask import Flask, Response, abort, redirect, render_template_string, request, url_for
from icalendar import Calendar, Event

import google_calendar
from google_sync import all_day_event, repeating_event, sync, timed_event
from scheduler import make_plan

app = Flask(__name__)
TORONTO = ZoneInfo("America/Toronto")
FIELDS = ["title", "course", "due", "hours", "priority"]
CLASS_FIELDS = ["course", "kind", "day", "start_time", "end_time", "room",
                "instructor", "first_date", "last_date", "every_weeks"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
PRIORITIES = ["High", "Medium", "Low"]
KIND_COLORS = {"Lecture": "seagreen", "Tutorial": "chocolate", "Lab": "purple",
               "Busy": "slategray"}

# U of T Engineering, winter 2027: https://engineering.calendar.utoronto.ca/sessional-dates
TERM_START, TERM_END = "2027-01-11", "2027-04-13"
DAYS_OFF = {
    "2027-02-15", "2027-02-16", "2027-02-17", "2027-02-18", "2027-02-19",  # study break
    "2027-03-26",  # Good Friday
}

PAGE = """
<h1>Study Planner</h1>
<p><a href="{{ url_for('week') }}">Weekly view</a> | <a href="{{ url_for('classes') }}">Classes</a> | <a href="{{ url_for('export') }}">Export calendar</a></p>
{% for e in errors %}<p style="color:crimson" role="alert">{{ e }}</p>{% endfor %}
<form method="post" action="{{ url_for('save', task_id=task.id) if task.id else url_for('add') }}">
  <input name="title" placeholder="Task" required value="{{ task.title if task }}">
  <input name="course" placeholder="Course" value="{{ task.course if task }}">
  <input name="due" type="date" required value="{{ task.due if task }}">
  <input name="hours" type="number" min="0" step="0.5" placeholder="Hours" required value="{{ task.hours if task }}">
  <select name="priority">
    {% for p in priorities %}
    <option {{ "selected" if p == (task.priority if task else "Medium") }}>{{ p }}</option>
    {% endfor %}
  </select>
  <button>{{ "Save" if task.id else "Add" }}</button>
  {% if task.id %}<a href="/">Cancel</a>{% endif %}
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
<p><a href="{{ url_for('home') }}">Task list</a> | <a href="{{ url_for('classes') }}">Classes</a> | <a href="{{ url_for('export') }}">Export calendar</a></p>
<form method="post" action="{{ url_for('plan') }}">
  <button>Make study plan</button>
  Tick off finished blocks first. Unfinished ones are replaced.
</form>
<form method="post" action="{{ url_for('sync_google') }}">
  <button>Sync to Google Calendar</button>
  Updates your separate Study Planner calendar. The first sync can take a little while.
</form>
{% if message %}<p role="status"><strong>{{ message }}</strong></p>{% endif %}
{% for t in unplanned %}
<p style="color:crimson">{{ t.name }}: {{ "%g"|format(t.hours) }} h not planned (due {{ t.due }})</p>
{% endfor %}
<div id="calendar"></div>
<h2>Study blocks</h2>
<ul>
{% for b in blocks %}
  <li>
    {% if b.done %}<s>{% endif %}
    {{ b.when }}: {{ b.name }}
    {% if b.done %}</s>{% endif %}
    <form method="post" action="{{ url_for('toggle_block', block_id=b.id) }}" style="display:inline">
      <button>{{ "Undo" if b.done else "Done" }}</button>
    </form>
  </li>
{% else %}
  <li>No study blocks yet.</li>
{% endfor %}
</ul>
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
{% for e in errors %}<p style="color:crimson" role="alert">{{ e }}</p>{% endfor %}
<form method="post" action="{{ url_for('add_class') }}">
  <input name="course" placeholder="Course or activity" required value="{{ form.course }}">
  <select name="kind">
    {% for k in kinds %}<option {{ "selected" if k == form.kind }}>{{ k }}</option>{% endfor %}
  </select>
  <select name="day">
    {% for d in days %}<option value="{{ loop.index0 }}" {{ "selected" if loop.index0|string == form.day }}>{{ d }}</option>{% endfor %}
  </select>
  <input name="start_time" type="time" aria-label="Start time" required value="{{ form.start_time }}">
  to <input name="end_time" type="time" aria-label="End time" required value="{{ form.end_time }}">
  <input name="room" placeholder="Room" value="{{ form.room }}">
  <input name="instructor" placeholder="Instructor" value="{{ form.instructor }}">
  <br>
  <label>From <input name="first_date" type="date" required value="{{ form.first_date }}"></label>
  <label>until <input name="last_date" type="date" required value="{{ form.last_date }}"></label>
  <select name="every_weeks">
    <option value="1">Every week</option>
    <option value="2" {{ "selected" if form.every_weeks == "2" }}>Every 2 weeks</option>
  </select>
  <button>Add</button>
</form>
<p>For a class every 2 weeks, set "From" to the date of the first one.</p>
<ul>
{% for c in classes %}
  <li>
    {{ days[c.day] }} {{ c.start_time }}-{{ c.end_time }}: {{ class_name(c) }}
    {% if c.kind == "Busy" %}(busy){% endif %}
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
            db.execute("""CREATE TABLE IF NOT EXISTS blocks(
                id INTEGER PRIMARY KEY, task_id INTEGER, starts TEXT, ends TEXT,
                done INTEGER DEFAULT 0)""")
            return db.execute(sql, args).fetchall()


def current_time():
    """The time now in Toronto, whatever the computer's own time zone is."""
    return datetime.now(TORONTO).replace(tzinfo=None)


def task_name(t):
    return f"{t['course']}: {t['title']}" if t["course"] else t["title"]


def class_name(c):
    return c["course"] if c["kind"] == "Busy" else f"{c['course']} {c['kind']}"


def class_dates(c):
    """List the dates a class meets, as text like 2027-01-11, skipping days off.

    Busy times still happen on days off."""
    day = date.fromisoformat(c["first_date"])
    last = date.fromisoformat(c["last_date"])
    day += timedelta(days=(c["day"] - day.weekday()) % 7)  # move to the right weekday
    dates = []
    while day <= last:
        if c["kind"] == "Busy" or day.isoformat() not in DAYS_OFF:
            dates.append(day.isoformat())
        day += timedelta(weeks=c["every_weeks"])
    return dates


def meetings(c):
    """List the start and end of every time a class meets."""
    return [(datetime.fromisoformat(f"{day}T{c['start_time']}"),
             datetime.fromisoformat(f"{day}T{c['end_time']}")) for day in class_dates(c)]


def get_blocks():
    """Return every study block with its task's details, in time order."""
    rows = query("""SELECT blocks.*, items.title, items.course, items.due
                    FROM blocks JOIN items ON items.id = blocks.task_id ORDER BY starts""")
    blocks = []
    for row in rows:
        start, end = datetime.fromisoformat(row["starts"]), datetime.fromisoformat(row["ends"])
        name = task_name(row)
        if row["starts"][:10] == row["due"]:
            name += " (due that day)"
        blocks.append({"id": row["id"], "task_id": row["task_id"], "done": row["done"],
                       "start": start, "end": end, "name": name,
                       "when": f"{start:%a %b} {start.day}, {start:%H:%M}-{end:%H:%M}"})
    return blocks


def hours_left(blocks):
    """Return unfinished tasks, with the time in these blocks taken off their hours."""
    tasks = []
    for t in query("SELECT * FROM items WHERE done = 0 ORDER BY due"):
        used = sum((b["end"] - b["start"]) / timedelta(hours=1)
                   for b in blocks if b["task_id"] == t["id"])
        tasks.append({**dict(t), "name": task_name(t),
                      "hours": round(max(t["hours"] - used, 0), 2)})
    return tasks


def read_form(fields):
    """Copy the named fields from the submitted form, without extra spaces."""
    return {f: request.form[f].strip() for f in fields}


def matches(text, pattern):
    """Check that text is a real date or time written exactly in this pattern."""
    try:
        return datetime.strptime(text, pattern).strftime(pattern) == text
    except ValueError:
        return False


def check_task(form):
    """Return a list of problems with a task. An empty list means it is valid."""
    errors = []
    if not form["title"]:
        errors.append("Enter a task title.")
    if not matches(form["due"], "%Y-%m-%d"):
        errors.append("Enter a real due date.")
    if not re.fullmatch(r"[0-9]*\.?[0-9]+", form["hours"]) or float(form["hours"]) > 200:
        errors.append("Hours must be a number from 0 to 200.")
    if form["priority"] not in PRIORITIES:
        errors.append("Priority must be High, Medium or Low.")
    return errors


def check_class(form):
    """Return a list of problems with a class. An empty list means it is valid."""
    errors = []
    if not form["course"]:
        errors.append("Enter a course or activity.")
    if form["kind"] not in KIND_COLORS:
        errors.append("Type must be Lecture, Tutorial, Lab or Busy.")
    if form["day"] not in ["0", "1", "2", "3", "4", "5", "6"]:
        errors.append("Choose a day of the week.")
    if form["every_weeks"] not in ["1", "2"]:
        errors.append("A class must repeat every week or every 2 weeks.")

    start, end = form["start_time"], form["end_time"]
    if not (matches(start, "%H:%M") and matches(end, "%H:%M")):
        errors.append("Enter a real start and end time.")
    elif end <= start:
        errors.append("End time must be after the start time.")

    first, last = form["first_date"], form["last_date"]
    if not (matches(first, "%Y-%m-%d") and matches(last, "%Y-%m-%d")):
        errors.append("Enter a real first and last date.")
    elif last < first:
        errors.append("The last date can't be before the first date.")
    elif date.fromisoformat(last) - date.fromisoformat(first) > timedelta(days=366):
        errors.append("A class can run for one year at most.")
    return errors


def show(task=None, errors=()):
    tasks = query("SELECT * FROM items ORDER BY done, due")
    return render_template_string(PAGE, tasks=tasks, task=task, errors=errors,
                                  priorities=PRIORITIES)


def show_classes(form, errors=()):
    return render_template_string(
        CLASSES_PAGE, classes=query("SELECT * FROM classes ORDER BY day, start_time"),
        days=DAYS, kinds=KIND_COLORS, class_name=class_name, form=form, errors=errors)


@app.get("/")
def home():
    return show()


def show_week(message=""):
    now, blocks = current_time(), get_blocks()
    # Missed blocks don't count as planned, so their hours show up here again.
    unplanned = [t for t in hours_left([b for b in blocks if b["done"] or b["end"] > now])
                 if t["hours"]]
    recent = [b for b in blocks if b["start"] > now - timedelta(days=7)]
    return render_template_string(WEEK_PAGE, unplanned=unplanned, blocks=recent, message=message)


@app.get("/week")
def week():
    return show_week()


@app.post("/plan")
def plan():
    """Keep finished blocks, then replace the rest with a new plan from now on."""
    done = [b for b in get_blocks() if b["done"]]
    busy = [m for c in query("SELECT * FROM classes") for m in meetings(c)]
    blocks, _ = make_plan(hours_left(done), busy, current_time(), done)
    query("DELETE FROM blocks WHERE done = 0")
    for b in blocks:
        query("INSERT INTO blocks(task_id, starts, ends) VALUES (?, ?, ?)",
              [b["task_id"], b["start"].isoformat(), b["end"].isoformat()])
    return redirect(url_for("week"))


@app.post("/blocks/toggle/<int:block_id>")
def toggle_block(block_id):
    query("UPDATE blocks SET done = 1 - done WHERE id = ?", [block_id])
    return redirect(url_for("week"))


def google_events():
    """Describe everything that should be in Google Calendar, each with a lasting key."""
    wanted = {}
    for t in query("SELECT * FROM items WHERE done = 0"):
        wanted[f"task-{t['id']}"] = all_day_event(task_name(t), t["due"])
    for c in query("SELECT * FROM classes WHERE kind != 'Busy'"):
        times = meetings(c)
        if times:
            wanted[f"class-{c['id']}"] = repeating_event(
                class_name(c), times, c["every_weeks"], c["room"])
    for b in get_blocks():
        title = f"{'Done' if b['done'] else 'Study'}: {b['name']}"
        wanted[f"study-{b['task_id']}-{b['start'].isoformat()}"] = timed_event(
            title, b["start"], b["end"])
    return wanted


@app.post("/sync")
def sync_google():
    try:
        changes = sync(google_calendar.connect(), google_events())
    except google_calendar.SignInNeeded:
        return show_week("Sign in to Google first. Run this in the project folder: "
                         "python google_calendar.py")
    except google_calendar.CONNECTION_ERRORS as error:
        app.logger.warning("Google Calendar sync failed: %s", error)
        return show_week("The sync didn't finish. Check your internet connection, then sync "
                         "again to pick up where it stopped."), 502
    return show_week("Google Calendar is up to date. Added {added}, updated {updated}, "
                     "deleted {deleted}.".format(**changes))


@app.get("/events")
def events():
    """Return tasks, classes and study blocks as JSON, using the field names FullCalendar expects."""
    deadlines = [{
        "title": task_name(t),
        "start": t["due"],
        "url": url_for("edit", task_id=t["id"]),
        "color": "gray" if t["done"] else "royalblue",
    } for t in query("SELECT * FROM items")]
    lessons = [{
        "title": f"{class_name(c)} {c['room']}".strip(),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "color": KIND_COLORS.get(c["kind"], "gray"),
    } for c in query("SELECT * FROM classes") for start, end in meetings(c)]
    study = [{
        "title": f"{'Done' if b['done'] else 'Study'}: {b['name']}",
        "start": b["start"].isoformat(),
        "end": b["end"].isoformat(),
        "color": "gray" if b["done"] else "mediumvioletred",
    } for b in get_blocks()]
    return deadlines + lessons + study


def make_event(uid, title, start, end, location=""):
    """Build one calendar event. A plain date means all day."""
    event = Event()
    event.add("uid", f"{uid}@study-planner")
    event.add("dtstamp", datetime.now(timezone.utc))
    event.add("summary", title)
    event.add("dtstart", start)
    event.add("dtend", end)
    if location:
        event.add("location", location)
    return event


@app.get("/export.ics")
def export():
    """Download classes, unfinished tasks and coming study blocks as a calendar file."""
    calendar = Calendar()
    calendar.add("prodid", "-//Study Planner//EN")
    calendar.add("version", "2.0")
    for t in query("SELECT * FROM items WHERE done = 0"):
        due = date.fromisoformat(t["due"])
        # An all-day event ends on the next day, because the end is not included.
        calendar.add_component(
            make_event(f"task-{t['id']}", task_name(t), due, due + timedelta(days=1)))
    for c in query("SELECT * FROM classes WHERE kind != 'Busy'"):
        for start, end in meetings(c):
            calendar.add_component(make_event(
                f"class-{c['id']}-{start:%Y-%m-%d}", class_name(c),
                start.replace(tzinfo=TORONTO), end.replace(tzinfo=TORONTO), c["room"]))
    for b in get_blocks():
        if not b["done"] and b["end"] > current_time():
            calendar.add_component(make_event(
                f"study-{b['task_id']}-{b['start']:%Y-%m-%dT%H%M}", f"Study: {b['name']}",
                b["start"].replace(tzinfo=TORONTO), b["end"].replace(tzinfo=TORONTO)))
    calendar.add_missing_timezones()
    return Response(calendar.to_ical(), mimetype="text/calendar", headers={
        "Content-Disposition": "attachment; filename=study-planner.ics"})


@app.get("/classes")
def classes():
    return show_classes({"first_date": TERM_START, "last_date": TERM_END})


@app.post("/classes/add")
def add_class():
    form = read_form(CLASS_FIELDS)
    errors = check_class(form)
    if errors:
        return show_classes(form, errors), 400
    query("""INSERT INTO classes(course, kind, day, start_time, end_time, room,
             instructor, first_date, last_date, every_weeks)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
          [form[f] for f in CLASS_FIELDS])
    return redirect(url_for("classes"))


@app.post("/classes/delete/<int:class_id>")
def delete_class(class_id):
    query("DELETE FROM classes WHERE id = ?", [class_id])
    return redirect(url_for("classes"))


@app.post("/add")
def add():
    form = read_form(FIELDS)
    errors = check_task(form)
    if errors:
        return show(form, errors), 400
    query("INSERT INTO items(title, course, due, hours, priority) VALUES (?, ?, ?, ?, ?)",
          [form[f] for f in FIELDS])
    return redirect("/")


@app.get("/edit/<int:task_id>")
def edit(task_id):
    rows = query("SELECT * FROM items WHERE id = ?", [task_id])
    if not rows:
        abort(404)
    return show(rows[0])


@app.post("/save/<int:task_id>")
def save(task_id):
    if not query("SELECT id FROM items WHERE id = ?", [task_id]):
        abort(404)
    form = read_form(FIELDS)
    errors = check_task(form)
    if errors:
        return show({**form, "id": task_id}, errors), 400
    query("UPDATE items SET title=?, course=?, due=?, hours=?, priority=? WHERE id=?",
          [form[f] for f in FIELDS] + [task_id])
    return redirect("/")


@app.post("/toggle/<int:task_id>")
def toggle(task_id):
    query("UPDATE items SET done = 1 - done WHERE id = ?", [task_id])
    query("""DELETE FROM blocks WHERE done = 0
             AND task_id IN (SELECT id FROM items WHERE done = 1)""")
    return redirect("/")


@app.post("/delete/<int:task_id>")
def delete(task_id):
    query("DELETE FROM blocks WHERE task_id = ?", [task_id])
    query("DELETE FROM items WHERE id = ?", [task_id])
    return redirect("/")