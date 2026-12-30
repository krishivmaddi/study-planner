# Study Planner

A web app that organizes classes, deadlines and study time, and puts them on my calendar. Later it will also schedule my IRONMAN training. It is a portfolio project for internship applications.

## How to work with me
- I'm a first-year Computer Engineering student and new to Git, GitHub and web development.
- Give one step at a time, in plain language. I'm on Windows, using VS Code and GitHub Desktop.
- Explain each change so I can defend it in an interview.
- Show me the plan before editing files.

## Stack and commands
- Python, Flask, SQLite (`planner.db`, which must stay out of Git)
- Install: `python -m pip install flask`
- Run: `python -m flask --app app run --debug`, then open http://127.0.0.1:5000

## Status (as of Dec 30, 2026)
- Done: stage 0 (setup) and stage 1 (tasks have a course, due date, hours and priority, and can be added, edited, deleted and marked done).
- In progress: stage 2. `/week` shows task deadlines on a FullCalendar page, using JSON from `/events`.
- Next: add recurring lectures and labs to the weekly view (needs my winter timetable).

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
