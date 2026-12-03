# Study Planner

A web app that turns your courses, deadlines, tests, and commitments into a prioritized weekly task list, and exports it as an `.ics` file for Google Calendar or Outlook.

> **Status:** in development. See the roadmap below for what works today.

## Why I'm building this

As a first-year engineering student, I was tracking deadlines across course sites, emails, and notes. I wanted one place that tells me what to work on this week and puts it straight into my calendar.

## Features

**Core (v1)**
- [ ] Add, edit, and delete tasks (title, course, due date, estimated hours)
- [ ] Priority levels (high / medium / low)
- [ ] Weekly view that sorts tasks by due date and priority
- [ ] Export the week as an `.ics` calendar file

**Later (only if time allows)**
- [ ] Recurring commitments (lectures, labs, meetings)
- [ ] Mark tasks as done and show weekly progress
- [ ] Simple login so classmates can have their own planners

## Tech stack

| Part | Choice | Why |
|------|--------|-----|
| Backend | Python + Flask | Small, easy to read, quick to deploy |
| Database | SQLite | No setup, fine for a project this size |
| Frontend | HTML, CSS, a little JavaScript | Keeps the focus on the backend logic |
| Testing | pytest | Unit tests for task logic and `.ics` output |
| Hosting | Free tier host (decide in late December) | Gives me a live demo link |

## Planned structure

```
study-planner/
├── app.py            # Flask app and routes
├── models.py         # SQLite access / task logic
├── ics_export.py     # .ics generation
├── templates/        # HTML templates
├── static/           # CSS / JS
├── tests/            # pytest tests
├── requirements.txt
└── README.md
```

## How to run (will be filled in once the app runs)

```bash
git clone https://github.com/<your-username>/study-planner.git
cd study-planner
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
flask run
```

## Roadmap

- [x] Plan features and stack
- [ ] Add / edit / delete tasks
- [ ] Priority levels and weekly view
- [ ] `.ics` export
- [ ] Input validation and unit tests
- [ ] Screenshots, deploy, and feedback from 5 classmates

## What I'm learning

*(Fill this in as you build: Flask routing, SQLite queries, the `.ics` format, testing, etc.)*

## Feedback from users

*(Add classmates' feedback here once they've tried it.)*
