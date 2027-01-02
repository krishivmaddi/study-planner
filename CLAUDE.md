# Study Planner

A web app that organizes classes, deadlines and study time, and puts them on my calendar. Later it will also schedule my IRONMAN training. It is a portfolio project for internship applications.

## How to work with me
- I'm a first-year Computer Engineering student and new to Git, GitHub and web development.
- Give one step at a time, in plain language. I'm on Windows, using VS Code and GitHub Desktop.
- Explain each change so I can defend it in an interview.
- Show me the plan before editing files.

## Stack and commands
- Python, Flask, SQLite (`planner.db`, which must stay out of Git)
- Install: `python -m pip install -r requirements.txt`
- Test: `python -m pytest`
- Run: `python -m flask --app app run --debug`, then open http://127.0.0.1:5000

## Status (as of Jan 1, 2027)
- Done: stages 0 to 4. Tasks, recurring classes, weekly view, input checks, `.ics` export, pytest tests, README with screenshots, and the auto-scheduler (`scheduler.py`, saved study blocks, Busy times).
- Still to add: my ECE110 lab (alternating Thursdays), on the Classes page once I know its first date.
- Done: stage 5, Google Calendar sync (`google_sync.py`, `google_calendar.py`, sync button). I confirmed it with a real sync on Jan 1, 2027.
- Done: soft indigo redesign, in light and dark. Pages are in `templates/`, and all colors are named once in `static/style.css`. New pages should use them.
- Google sign-in files are in `C:\Users\krish\.study-planner`, outside the project. Renew the sign-in with `python google_calendar.py`.
- Next: stage 6, IRONMAN training. Design it first.

## Stages (basic version, stages 0-3, targeted for Jan 2)
0. Setup (done)
1. Tasks: add, edit, delete, complete
2. Weekly view with FullCalendar, including recurring lectures and labs (needs my winter timetable)
3. `.ics` export, input validation, pytest tests, README with screenshots
4. Auto-scheduler: study blocks in free time, by due date, priority and hours (design first)
5. Google Calendar sync to a separate "Study Planner" calendar, without duplicates
6. IRONMAN training: swim, bike, run and strength sessions, with rest and equipment limits

## Safety rules
- The repo is public. Never commit `planner.db`, `credentials.json` or `token.json`; add them to `.gitignore` first.
- Don't deploy a version connected to my calendar without a login.
