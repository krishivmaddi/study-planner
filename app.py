from flask import Flask, request, redirect, render_template_string
import sqlite3

app = Flask(__name__)
PAGE = """<form method=post><input name=title required>
<input type=date name=due required><button>Add</button></form>
<ul>{% for t, d in tasks %}<li>{{t}}: {{d}}</li>{% endfor %}</ul>"""

@app.route("/", methods=["GET", "POST"])
def home():
    with sqlite3.connect("planner.db") as db:
        db.execute("CREATE TABLE IF NOT EXISTS tasks(title TEXT, due TEXT)")
        if request.method == "POST":
            db.execute("INSERT INTO tasks VALUES (?, ?)",
                       (request.form["title"], request.form["due"]))
            return redirect("/")
        tasks = db.execute("SELECT * FROM tasks ORDER BY due").fetchall()
    return render_template_string(PAGE, tasks=tasks)