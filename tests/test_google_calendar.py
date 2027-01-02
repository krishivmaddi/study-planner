"""Tests for the sync button and the Google connection. Nothing here contacts Google."""
from datetime import datetime
import json

from google.auth.exceptions import RefreshError
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import HttpMockSequence
import pytest

from app import app
import google_calendar
from google_calendar import GoogleCalendar, SignInNeeded
from test_google_sync import PretendCalendar

TASK = {"title": "Essay", "course": "TEST101", "due": "2027-01-20",
        "hours": "1", "priority": "High"}
CLASS = {"course": "TEST101", "kind": "Lab", "day": "3",
         "start_time": "11:00", "end_time": "13:00", "room": "Room 1", "instructor": "",
         "first_date": "2027-01-11", "last_date": "2027-04-13", "every_weeks": "1"}


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    """Use an empty folder for every test, so real data and sign-ins are never used."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(google_calendar, "FOLDER", tmp_path)
    return tmp_path


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("app.current_time", lambda: datetime(2027, 1, 11, 8))
    return app.test_client()


@pytest.fixture
def calendar(monkeypatch):
    pretend = PretendCalendar()
    monkeypatch.setattr(google_calendar, "connect", lambda: pretend)
    return pretend


# The sync button

def test_sync_sends_everything_except_busy_times(client, calendar):
    client.post("/add", data=TASK)
    client.post("/classes/add", data=CLASS)
    client.post("/classes/add", data={**CLASS, "course": "Lunch", "kind": "Busy"})
    client.post("/plan")
    page = client.post("/sync").text
    assert "Added 3, updated 0, deleted 0" in page
    assert calendar.titles() == ["Study: TEST101: Essay", "TEST101 Lab", "TEST101: Essay"]
    assert "Added 0, updated 0, deleted 0" in client.post("/sync").text


def test_finished_work_loses_its_deadline_but_keeps_its_study_block(client, calendar):
    client.post("/add", data=TASK)
    client.post("/plan")
    client.post("/sync")
    client.post("/blocks/toggle/1")
    client.post("/toggle/1")
    assert "Added 0, updated 1, deleted 1" in client.post("/sync").text
    assert calendar.titles() == ["Done: TEST101: Essay"]


def test_class_that_never_meets_is_skipped(client, calendar):
    only_day_off = {**CLASS, "day": "4", "first_date": "2027-03-26", "last_date": "2027-03-26"}
    client.post("/classes/add", data=only_day_off)
    assert "Added 0, updated 0, deleted 0" in client.post("/sync").text


def test_missing_sign_in_explains_what_to_do(client):
    response = client.post("/sync")
    assert "python google_calendar.py" in response.text


def test_lost_connection_shows_a_message(client, calendar):
    client.post("/add", data=TASK)
    calendar.changes_before_failure = 0
    response = client.post("/sync")
    assert response.status_code == 502
    assert "sync again" in response.text


# The saved sign-in

def save_token(folder, expiry):
    (folder / "token.json").write_text(json.dumps({
        "token": "pretend", "refresh_token": "pretend", "client_id": "pretend",
        "client_secret": "pretend", "expiry": expiry}))


def test_current_sign_in_is_used_as_it_is(folder):
    save_token(folder, "2999-01-01T00:00:00Z")
    assert google_calendar.load_sign_in().token == "pretend"


def test_expired_sign_in_asks_for_a_new_one(folder, monkeypatch):
    def refuse(self, request):
        raise RefreshError("expired")
    monkeypatch.setattr(google_calendar.Credentials, "refresh", refuse)
    save_token(folder, "2020-01-01T00:00:00Z")
    with pytest.raises(SignInNeeded):
        google_calendar.load_sign_in()


# Talking to Google, using prepared replies

def google(*replies):
    """Connect to Google's real library, with prepared (status, content) replies."""
    http = HttpMockSequence([({"status": str(status)}, json.dumps(content))
                             for status, content in replies])
    return GoogleCalendar(build("calendar", "v3", http=http)), http


def requests(http):
    return [(method, uri.split("/v3/")[1].split("?")[0])
            for uri, method, _, _ in http.request_sequence]


def test_first_connection_creates_and_remembers_the_calendar(folder):
    calendar, http = google((200, {"id": "new"}))
    assert calendar.calendar_id == "new"
    assert (folder / "calendar_id.txt").read_text() == "new"
    assert requests(http) == [("POST", "calendars")]


def test_next_connection_uses_the_same_calendar(folder):
    (folder / "calendar_id.txt").write_text("saved")
    calendar, http = google((200, {"id": "saved"}))
    assert calendar.calendar_id == "saved"
    assert requests(http) == [("GET", "calendars/saved")]


def test_deleted_calendar_is_replaced(folder):
    (folder / "calendar_id.txt").write_text("deleted")
    calendar, _ = google((404, {}), (200, {"id": "new"}))
    assert calendar.calendar_id == "new"


def test_other_google_errors_do_not_create_a_second_calendar(folder):
    (folder / "calendar_id.txt").write_text("saved")
    with pytest.raises(HttpError):
        google((401, {}))
    assert (folder / "calendar_id.txt").read_text() == "saved"


def test_every_page_of_events_is_read():
    calendar, _ = google((200, {"id": "c"}),
                         (200, {"items": [{"id": "1"}], "nextPageToken": "more"}),
                         (200, {"items": [{"id": "2"}]}))
    assert [event["id"] for event in calendar.list_events()] == ["1", "2"]


def test_changes_are_sent_to_the_right_event():
    calendar, http = google((200, {"id": "c"}), (200, {}), (200, {}), (204, {}))
    calendar.add({"summary": "Essay"})
    calendar.update("7", {"summary": "Report"})
    calendar.delete("8")
    assert requests(http)[1:] == [("POST", "calendars/c/events"),
                                  ("PUT", "calendars/c/events/7"),
                                  ("DELETE", "calendars/c/events/8")]


def test_deleting_an_event_that_is_already_gone_is_fine():
    calendar, _ = google((200, {"id": "c"}), (410, {}))
    calendar.delete("8")
