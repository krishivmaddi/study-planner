"""Tests for the study planner. Run from the project folder: python -m pytest"""
from datetime import date, datetime, timedelta

from icalendar import Calendar
import pytest

from app import DAYS_OFF, app, check_class, check_task, class_dates, query

# Made-up examples. Each test changes only the part it is about.
TASK = {"title": "Essay", "course": "TEST101", "due": "2027-01-20",
        "hours": "2.5", "priority": "High"}
CLASS = {"course": "TEST101", "kind": "Lab", "day": "3",
         "start_time": "11:00", "end_time": "13:00", "room": "Room 1", "instructor": "",
         "first_date": "2027-01-11", "last_date": "2027-04-13", "every_weeks": "1"}


@pytest.fixture(autouse=True)
def client(tmp_path, monkeypatch):
    """Run every test in its own empty folder, so the real planner.db is never used."""
    monkeypatch.chdir(tmp_path)
    return app.test_client()


def dates(day, every_weeks=1, first_date="2027-01-11", kind="Lecture"):
    return class_dates({"kind": kind, "day": day, "every_weeks": every_weeks,
                        "first_date": first_date, "last_date": "2027-04-13"})


# Class dates

def test_weekly_class_starts_and_ends_on_the_right_dates():
    mondays = dates(day=0)
    assert mondays[0] == "2027-01-11"
    assert mondays[-1] == "2027-04-12"
    assert len(mondays) == 13  # 14 Mondays, minus the study break


def test_class_can_meet_on_the_last_day_of_term():
    assert dates(day=1)[-1] == "2027-04-13"


@pytest.mark.parametrize("day", range(5))
def test_no_classes_on_days_off(day):
    assert not set(dates(day)) & DAYS_OFF


def test_study_break_and_good_friday_are_skipped():
    fridays = dates(day=4)
    assert "2027-02-19" not in fridays
    assert "2027-03-26" not in fridays
    assert "2027-03-19" in fridays
    assert "2027-04-02" in fridays


def test_busy_times_still_happen_on_days_off():
    assert DAYS_OFF & set(dates(day=4, kind="Busy")) == {"2027-02-19", "2027-03-26"}


@pytest.mark.parametrize("first_date, expected", [
    ("2027-01-14", ["2027-01-14", "2027-01-28", "2027-02-11", "2027-02-25",
                    "2027-03-11", "2027-03-25", "2027-04-08"]),
    # February 18 is in the study break, so that lab is skipped.
    ("2027-01-21", ["2027-01-21", "2027-02-04", "2027-03-04", "2027-03-18", "2027-04-01"]),
])
def test_alternating_lab_meets_every_second_week(first_date, expected):
    assert dates(day=3, every_weeks=2, first_date=first_date) == expected


# Input checks

@pytest.mark.parametrize("change", [{}, {"course": ""}, {"hours": "0"}, {"hours": "200"},
                                    {"due": "2020-01-01"}])  # overdue tasks are allowed
def test_good_task_has_no_errors(change):
    assert check_task({**TASK, **change}) == []


@pytest.mark.parametrize("change, message", [
    ({"title": ""}, "Enter a task title."),
    ({"due": "banana"}, "Enter a real due date."),
    ({"due": "2027-02-30"}, "Enter a real due date."),
    ({"hours": ""}, "Hours must be a number from 0 to 200."),
    ({"hours": "-5"}, "Hours must be a number from 0 to 200."),
    ({"hours": "nan"}, "Hours must be a number from 0 to 200."),
    ({"hours": "201"}, "Hours must be a number from 0 to 200."),
    ({"priority": "Urgent"}, "Priority must be High, Medium or Low."),
])
def test_bad_task_gives_the_right_message(change, message):
    assert check_task({**TASK, **change}) == [message]


def test_every_problem_is_reported_at_once():
    assert len(check_task({"title": "", "due": "", "hours": "", "priority": ""})) == 4


@pytest.mark.parametrize("change", [{}, {"every_weeks": "2"}, {"room": ""}, {"kind": "Busy"}])
def test_good_class_has_no_errors(change):
    assert check_class({**CLASS, **change}) == []


@pytest.mark.parametrize("change, message", [
    ({"course": ""}, "Enter a course or activity."),
    ({"kind": "Party"}, "Type must be Lecture, Tutorial, Lab or Busy."),
    ({"day": "9"}, "Choose a day of the week."),
    ({"every_weeks": "0"}, "A class must repeat every week or every 2 weeks."),
    ({"start_time": "25:99"}, "Enter a real start and end time."),
    ({"end_time": "10:00"}, "End time must be after the start time."),
    ({"end_time": "11:00"}, "End time must be after the start time."),
    ({"first_date": ""}, "Enter a real first and last date."),
    ({"first_date": "2027-05-01"}, "The last date can't be before the first date."),
    ({"last_date": "9999-12-31"}, "A class can run for one year at most."),
])
def test_bad_class_gives_the_right_message(change, message):
    assert check_class({**CLASS, **change}) == [message]


# Tasks in the app

def test_add_task_saves_it_and_shows_it(client):
    client.post("/add", data={**TASK, "title": "  Essay  "})
    assert query("SELECT title FROM items")[0]["title"] == "Essay"
    assert "Essay (TEST101)" in client.get("/").text


def test_edit_task(client):
    client.post("/add", data=TASK)
    assert 'value="Essay"' in client.get("/edit/1").text
    client.post("/save/1", data={**TASK, "title": "Report"})
    rows = query("SELECT * FROM items")
    assert [row["title"] for row in rows] == ["Report"]


def test_mark_task_done_and_undo(client):
    client.post("/add", data=TASK)
    client.post("/toggle/1")
    assert query("SELECT done FROM items")[0]["done"] == 1
    client.post("/toggle/1")
    assert query("SELECT done FROM items")[0]["done"] == 0


def test_delete_removes_only_that_task(client):
    client.post("/add", data=TASK)
    client.post("/add", data={**TASK, "title": "Keep me"})
    client.post("/delete/1")
    assert [row["title"] for row in query("SELECT * FROM items")] == ["Keep me"]


def test_missing_task_is_not_found(client):
    assert client.get("/edit/99").status_code == 404
    assert client.post("/save/99", data=TASK).status_code == 404


# Bad input in the app

def test_bad_new_task_is_not_saved_and_keeps_what_was_typed(client):
    response = client.post("/add", data={**TASK, "hours": "-5"})
    assert response.status_code == 400
    assert "Hours must be a number" in response.text
    assert 'value="Essay"' in response.text
    assert query("SELECT * FROM items") == []


def test_bad_edit_leaves_the_saved_task_alone(client):
    client.post("/add", data=TASK)
    response = client.post("/save/1", data={**TASK, "title": "   "})
    assert response.status_code == 400
    assert query("SELECT title FROM items")[0]["title"] == "Essay"


def test_bad_class_is_not_saved_and_keeps_what_was_typed(client):
    response = client.post("/classes/add", data={**CLASS, "end_time": "10:00"})
    assert response.status_code == 400
    assert "End time must be after the start time." in response.text
    assert 'value="TEST101"' in response.text
    assert query("SELECT * FROM classes") == []


# Classes and calendar data

def test_add_and_delete_class(client):
    client.post("/classes/add", data=CLASS)
    assert "Thursday 11:00-13:00: TEST101 Lab" in client.get("/classes").text
    client.post("/classes/delete/1")
    assert query("SELECT * FROM classes") == []


def test_events_include_deadlines_and_classes(client):
    client.post("/add", data=TASK)
    client.post("/classes/add", data={**CLASS, "last_date": "2027-01-14"})
    assert client.get("/events").json == [
        {"title": "TEST101: Essay", "start": "2027-01-20", "url": "/edit/1",
         "color": "royalblue"},
        {"title": "TEST101 Lab Room 1", "start": "2027-01-14T11:00:00",
         "end": "2027-01-14T13:00:00", "color": "purple"},
    ]


def test_finished_task_is_gray_on_the_calendar(client):
    client.post("/add", data=TASK)
    client.post("/toggle/1")
    assert client.get("/events").json[0]["color"] == "gray"


# Calendar export

def exported_events(client):
    """Download the export and read it back, the way a calendar app would."""
    return Calendar.from_ical(client.get("/export.ics").data).walk("VEVENT")


def test_export_downloads_as_a_calendar_file(client):
    response = client.get("/export.ics")
    assert response.status_code == 200
    assert response.mimetype == "text/calendar"
    assert "study-planner.ics" in response.headers["Content-Disposition"]


def test_exported_deadline_lasts_all_day(client):
    client.post("/add", data={**TASK, "title": "Essay, part 1; draft"})
    [event] = exported_events(client)
    assert event["summary"] == "TEST101: Essay, part 1; draft"
    assert event["dtstart"].dt == date(2027, 1, 20)
    assert event["dtend"].dt == date(2027, 1, 21)


def test_finished_task_is_not_exported(client):
    client.post("/add", data=TASK)
    client.post("/toggle/1")
    assert exported_events(client) == []


def test_exported_class_stays_at_11_when_the_clocks_change(client):
    client.post("/classes/add", data={**CLASS, "first_date": "2027-03-11",
                                      "last_date": "2027-03-18"})
    before, after = exported_events(client)
    assert before["location"] == "Room 1"
    assert before["dtstart"].dt.replace(tzinfo=None) == datetime(2027, 3, 11, 11)
    assert after["dtstart"].dt.replace(tzinfo=None) == datetime(2027, 3, 18, 11)
    assert before["dtstart"].dt.utcoffset() == timedelta(hours=-5)
    assert after["dtstart"].dt.utcoffset() == timedelta(hours=-4)
    assert before["dtend"].dt - before["dtstart"].dt == timedelta(hours=2)


def test_export_skips_days_off_and_gives_every_event_its_own_id(client):
    client.post("/classes/add", data=CLASS)
    client.post("/classes/add", data={**CLASS, "day": "4"})
    client.post("/add", data=TASK)
    events = exported_events(client)
    assert not {str(e["dtstart"].dt)[:10] for e in events} & DAYS_OFF
    assert len({e["uid"] for e in events}) == len(events) == 24  # 12 Thursdays, 11 Fridays, 1 task


def test_event_ids_stay_the_same_between_exports(client):
    client.post("/classes/add", data=CLASS)
    first = [e["uid"] for e in exported_events(client)]
    assert first == [e["uid"] for e in exported_events(client)]


# Study plan

@pytest.fixture
def set_time(monkeypatch):
    """Let a test choose what time the app thinks it is, starting on a Monday morning."""
    def change(*parts):
        monkeypatch.setattr("app.current_time", lambda: datetime(*parts))
    change(2027, 1, 11, 8)
    return change


def saved_blocks():
    return [(row["task_id"], row["starts"], row["done"])
            for row in query("SELECT * FROM blocks ORDER BY starts")]


def test_plan_puts_blocks_around_classes_and_busy_times(client, set_time):
    client.post("/classes/add", data={**CLASS, "day": "0", "start_time": "09:00",
                                      "end_time": "10:00"})
    client.post("/classes/add", data={**CLASS, "course": "Lunch", "kind": "Busy", "day": "0",
                                      "start_time": "12:00", "end_time": "13:00"})
    client.post("/add", data={**TASK, "hours": "2"})
    assert "TEST101: Essay: 2 h not planned" in client.get("/week").text
    client.post("/plan")
    assert saved_blocks() == [(1, "2027-01-11T10:15:00", 0), (1, "2027-01-11T13:15:00", 0)]
    page = client.get("/week").text
    assert "not planned" not in page
    assert "Mon Jan 11, 10:15-11:15: TEST101: Essay" in page


def test_new_plan_keeps_finished_blocks_and_moves_missed_ones(client, set_time):
    client.post("/add", data={**TASK, "hours": "2"})
    client.post("/plan")
    client.post("/blocks/toggle/1")
    set_time(2027, 1, 12, 8)  # the 10:00 block on Monday was missed
    assert "1 h not planned" in client.get("/week").text
    client.post("/plan")
    assert saved_blocks() == [(1, "2027-01-11T09:00:00", 1), (1, "2027-01-12T09:00:00", 0)]


def test_making_the_same_plan_twice_changes_nothing(client, set_time):
    client.post("/add", data=TASK)
    client.post("/plan")
    first = saved_blocks()
    client.post("/plan")
    assert saved_blocks() == first and len(first) == 3


def test_finished_block_can_be_undone(client, set_time):
    client.post("/add", data=TASK)
    client.post("/plan")
    client.post("/blocks/toggle/1")
    assert "Done: TEST101: Essay" in [e["title"] for e in client.get("/events").json]
    client.post("/blocks/toggle/1")
    assert "Done: TEST101: Essay" not in [e["title"] for e in client.get("/events").json]


def test_work_that_does_not_fit_is_shown(client, set_time):
    client.post("/add", data={**TASK, "due": "2027-01-11", "hours": "3"})
    client.post("/plan")
    page = client.get("/week").text
    assert "TEST101: Essay: 1 h not planned" in page
    assert "TEST101: Essay (due that day)" in page


def test_finishing_a_task_removes_only_its_unfinished_blocks(client, set_time):
    client.post("/add", data=TASK)
    client.post("/plan")
    client.post("/blocks/toggle/1")
    client.post("/toggle/1")
    assert saved_blocks() == [(1, "2027-01-11T09:00:00", 1)]


def test_deleting_a_task_removes_only_its_blocks(client, set_time):
    client.post("/add", data={**TASK, "hours": "1"})
    client.post("/add", data={**TASK, "hours": "1"})
    client.post("/plan")
    client.post("/delete/1")
    assert [task_id for task_id, _, _ in saved_blocks()] == [2]


def test_export_has_study_blocks_but_not_busy_times(client, set_time):
    client.post("/add", data={**TASK, "hours": "1"})
    client.post("/classes/add", data={**CLASS, "course": "Lunch", "kind": "Busy"})
    client.post("/plan")
    assert [str(e["summary"]) for e in exported_events(client)] == [
        "TEST101: Essay", "Study: TEST101: Essay"]
