# Study Planner

A web app that puts classes and deadlines on one weekly calendar, plans study time around them, and exports it all to Google Calendar, Outlook or Apple Calendar.

![Week page with today's study blocks and next deadlines above a color-coded calendar](docs/weekly-view.png)

*The screenshots use made-up courses.*

> **Status:** works on your own computer. Next is planning IRONMAN training around classes.

## Why I'm building this

As a first-year engineering student, I was tracking deadlines across course sites, emails, and notes. I wanted one place that tells me what to work on this week and puts it straight into my calendar.

## Features

- **Tasks:** add, edit, delete and complete tasks, each with a course, due date, estimated hours and priority. Unfinished tasks come first, sorted by due date.
- **Classes:** add lectures, tutorials and labs that repeat every week or every two weeks. Holidays and the study break are skipped.
- **Week page:** see today's study blocks and next deadlines first, then classes by the hour. On small screens, the calendar becomes a list.
- **Light and dark mode:** follows your computer's setting.
- **Study plan:** one click fills free time with study blocks. Tick off finished blocks, and a new plan reschedules only what's left. Work that doesn't fit is listed.
- **Busy times:** block off meals, commuting or training, so no study is planned then.
- **Google Calendar sync:** one click updates a separate Study Planner calendar, without creating duplicates.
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
| Sync | Google Calendar API | Official libraries for sign-in and calendar changes |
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

## Google Calendar sync (optional)

1. In [Google Cloud](https://console.cloud.google.com/), create a project and turn on the Google Calendar API.
2. Set up the OAuth consent screen and add yourself as a test user.
3. Create an OAuth client of type **Desktop app** and download its file.
4. Save the file as `.study-planner/credentials.json` in your home folder, not in this project.
5. Sign in with `python google_calendar.py`, then click **Sync to Google Calendar** in the weekly view.

While the Google project is in Testing mode, the sign-in expires after 7 days. Run step 5 again to renew it.

## How to test

```powershell
python -m pytest
```

Each test runs in its own temporary folder with an empty database, so testing never touches your real data or your Google account.

## How it works

- **Repeating classes:** the database stores one row per weekly meeting. `class_dates` works out the actual dates and skips days off. The weekly view, the study plan and the export all use it, so they always agree.
- **Study plan:** `scheduler.py` uses a greedy algorithm. It takes the task with the earliest due date, using priority to break ties, and gives it the earliest free time. Study hours, daily limits and breaks are set at the top of the file. It doesn't use the database or web pages, so it can be tested on its own.
- **Input checks:** browser forms can be bypassed, so the server checks every entry before saving. Without this, one invalid date could stop the whole calendar from loading.
- **Sync without duplicates:** each Google event has a hidden label naming its planner item and a fingerprint of its details. `google_sync.py` compares these with the planner and sends only the differences, so an interrupted sync can be run again.
- **One set of colors:** `static/style.css` names each color once, with a light and a dark value. Pages and the calendar use the names, so changing the palette means editing one list.
- **Limited access:** the app asks Google for permission to use only the calendars it creates, so it can't read or change your main calendar.
- **Time zones:** exported classes use Toronto time, so an 11:00 class stays at 11:00 when the clocks change in March.

## Limits

- The study plan doesn't update by itself. After changing a task or class, make a new plan.
- Due dates have no time of day. Work planned on the due date is labelled, so you can check that it's early enough.
- Term dates and days off are set in `app.py` for University of Toronto Engineering, winter 2027.
- There are no user accounts, so the app is meant to run on your own computer.
- The Google sync goes one way. Edits made in the Study Planner calendar don't come back, and may be overwritten.
- An export is a snapshot. Later changes in the planner don't reach your other calendar.

## Project structure

```
study-planner/
├── app.py                  # Routes, database and input checks
├── scheduler.py            # Study plan logic
├── google_sync.py          # Works out what to change in Google Calendar
├── google_calendar.py      # Google sign-in and calendar changes
├── templates/              # HTML pages, which share base.html
├── static/
│   └── style.css           # Colors and layout for every page
├── tests/                  # One test file for each Python file above
├── docs/                   # Screenshots
├── requirements.txt        # Python packages
└── README.md
```

## Roadmap

- [x] Tasks with priorities and due dates
- [x] Weekly view with repeating classes
- [x] Input checks, tests and `.ics` export
- [x] Auto-scheduler: study blocks in free time, based on due date, priority and hours
- [x] Google Calendar sync without duplicates
- [ ] IRONMAN training sessions planned around classes
- [ ] Login and a live demo
