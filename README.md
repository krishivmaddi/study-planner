# Study Planner

A web app that puts classes and deadlines on one weekly calendar, plans study time around them, and exports it all to Google Calendar, Outlook or Apple Calendar.

![Weekly calendar with study blocks planned around classes and dinner, and deadlines along the top](docs/weekly-view.png)

*The screenshots use made-up courses.*

> **Status:** works on your own computer. Next is Google Calendar sync.

## Why I'm building this

As a first-year engineering student, I was tracking deadlines across course sites, emails, and notes. I wanted one place that tells me what to work on this week and puts it straight into my calendar.

## Features

- **Tasks:** add, edit, delete and complete tasks, each with a course, due date, estimated hours and priority. Unfinished tasks come first, sorted by due date.
- **Classes:** add lectures, tutorials and labs that repeat every week or every two weeks. Holidays and the study break are skipped.
- **Weekly view:** see classes by the hour, with deadlines along the top.
- **Study plan:** one click fills free time with study blocks. Tick off finished blocks, and a new plan reschedules only what's left. Work that doesn't fit is listed.
- **Busy times:** block off meals, commuting or training, so no study is planned then.
- **Calendar export:** download classes, unfinished tasks and coming study blocks as an `.ics` file.
- **Input checks:** the server rejects invalid entries, explains the problem and keeps what you typed.

![Task list with due dates, hours and priorities](docs/task-list.png)

![Class form showing the message "End time must be after the start time"](docs/input-check.png)

## Tech stack

| Part | Choice | Why |
|------|--------|-----|
| Backend | Python + Flask | Small and easy to read |
| Database | SQLite | No setup, and the data stays in one local file |
| Calendar | FullCalendar | Handles date layouts and week navigation |
| Export | icalendar | Follows the `.ics` format rules |
| Testing | pytest | Quick checks after every change |

## How to run

You need [Python](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). I tested these steps with Python 3.15 on Windows.

```powershell
git clone https://github.com/krishivmaddi/study-planner.git
cd study-planner
python -m pip install -r requirements.txt
python -m flask --app app run
```

Then open http://127.0.0.1:5000. The app creates its database, `planner.db`, the first time you open it. The weekly view needs an internet connection to load FullCalendar.

## How to test

```powershell
python -m pytest
```

Each test runs in its own temporary folder with an empty database, so testing never touches your real data.

## How it works

- **Repeating classes:** the database stores one row per weekly meeting. `class_dates` works out the actual dates and skips days off. The weekly view, the study plan and the export all use it, so they always agree.
- **Study plan:** `scheduler.py` uses a greedy algorithm. It takes the task with the earliest due date, using priority to break ties, and gives it the earliest free time. Study hours, daily limits and breaks are set at the top of the file. It doesn't use the database or web pages, so it can be tested on its own.
- **Input checks:** browser forms can be bypassed, so the server checks every entry before saving. Without this, one invalid date could stop the whole calendar from loading.
- **Time zones:** exported classes use Toronto time, so an 11:00 class stays at 11:00 when the clocks change in March.

## Limits

- The study plan doesn't update by itself. After changing a task or class, make a new plan.
- Due dates have no time of day. Work planned on the due date is labelled, so you can check that it's early enough.
- Term dates and days off are set in `app.py` for University of Toronto Engineering, winter 2027.
- There are no user accounts, so the app is meant to run on your own computer.
- An export is a snapshot. Later changes in the planner don't reach your other calendar.

## Project structure

```
study-planner/
├── app.py                  # Routes, database, input checks and page templates
├── scheduler.py            # Study plan logic
├── tests/
│   ├── test_app.py
│   └── test_scheduler.py
├── docs/                   # Screenshots
├── requirements.txt        # Python packages
└── README.md
```

## Roadmap

- [x] Tasks with priorities and due dates
- [x] Weekly view with repeating classes
- [x] Input checks, tests and `.ics` export
- [x] Auto-scheduler: study blocks in free time, based on due date, priority and hours
- [ ] Google Calendar sync without duplicates
- [ ] IRONMAN training sessions planned around classes
- [ ] Login and a live demo
