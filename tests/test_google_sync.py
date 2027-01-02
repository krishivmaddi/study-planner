"""Tests for the Google Calendar sync. They use a pretend calendar, never a real one."""
from datetime import datetime

from dateutil.rrule import rrulestr
import pytest

from app import meetings
from google_sync import all_day_event, repeating_event, sync, timed_event

ESSAY = all_day_event("Essay", "2027-01-20")
REPORT = all_day_event("Report", "2027-01-22")


class PretendCalendar:
    """Stores events in memory and can fail partway, like a lost connection."""

    def __init__(self):
        self.events = {}
        self.next_id = 1
        self.changes_before_failure = None

    def change(self):
        if self.changes_before_failure == 0:
            raise ConnectionError("The connection was lost")
        if self.changes_before_failure:
            self.changes_before_failure -= 1

    def list_events(self):
        return [{"id": event_id, **event} for event_id, event in self.events.items()]

    def add(self, event):
        self.change()
        self.events[str(self.next_id)] = event
        self.next_id += 1

    def update(self, event_id, event):
        self.change()
        self.events[event_id] = event

    def delete(self, event_id):
        self.change()
        del self.events[event_id]

    def titles(self):
        return sorted(event["summary"] for event in self.events.values())


@pytest.fixture
def calendar():
    return PretendCalendar()


# Keeping the calendar in step

def test_first_sync_adds_everything(calendar):
    assert sync(calendar, {"task-1": ESSAY, "task-2": REPORT}) == {
        "added": 2, "updated": 0, "deleted": 0}
    assert calendar.titles() == ["Essay", "Report"]


def test_second_sync_changes_nothing(calendar):
    sync(calendar, {"task-1": ESSAY, "task-2": REPORT})
    calendar.changes_before_failure = 0  # any change at all would now fail
    assert sync(calendar, {"task-1": ESSAY, "task-2": REPORT}) == {
        "added": 0, "updated": 0, "deleted": 0}


def test_changed_item_updates_the_same_event(calendar):
    sync(calendar, {"task-1": ESSAY})
    moved = all_day_event("Essay", "2027-01-25")
    assert sync(calendar, {"task-1": moved}) == {"added": 0, "updated": 1, "deleted": 0}
    assert list(calendar.events) == ["1"]
    assert calendar.events["1"]["start"] == {"date": "2027-01-25"}


def test_removed_item_is_deleted(calendar):
    sync(calendar, {"task-1": ESSAY, "task-2": REPORT})
    assert sync(calendar, {"task-2": REPORT}) == {"added": 0, "updated": 0, "deleted": 1}
    assert calendar.titles() == ["Report"]


def test_items_with_the_same_details_stay_separate(calendar):
    sync(calendar, {"task-1": ESSAY, "task-2": ESSAY})
    assert calendar.titles() == ["Essay", "Essay"]


def test_sync_finishes_after_a_lost_connection(calendar):
    wanted = {"task-1": ESSAY, "task-2": REPORT}
    calendar.changes_before_failure = 1
    with pytest.raises(ConnectionError):
        sync(calendar, wanted)
    assert calendar.titles() == ["Essay"]
    calendar.changes_before_failure = None
    assert sync(calendar, wanted)["added"] == 1
    assert calendar.titles() == ["Essay", "Report"]


def test_extra_copy_is_removed(calendar):
    sync(calendar, {"task-1": ESSAY})
    calendar.add(calendar.events["1"])
    assert sync(calendar, {"task-1": ESSAY}) == {"added": 0, "updated": 0, "deleted": 1}


def test_events_the_planner_did_not_make_are_left_alone(calendar):
    calendar.add({"summary": "Dentist"})
    sync(calendar, {"task-1": ESSAY})
    sync(calendar, {})
    assert calendar.titles() == ["Dentist"]


def test_one_edited_date_of_a_class_is_not_treated_as_a_copy(calendar):
    sync(calendar, {"class-1": ESSAY})
    calendar.add({**calendar.events["1"], "recurringEventId": "1"})
    assert sync(calendar, {"class-1": ESSAY}) == {"added": 0, "updated": 0, "deleted": 0}


# Describing events

def test_study_block_uses_toronto_time():
    event = timed_event("Study: Essay", datetime(2027, 1, 11, 9), datetime(2027, 1, 11, 10))
    assert event["start"] == {"dateTime": "2027-01-11T09:00:00", "timeZone": "America/Toronto"}
    assert event["end"] == {"dateTime": "2027-01-11T10:00:00", "timeZone": "America/Toronto"}


def test_deadline_ends_the_next_day():
    event = all_day_event("Essay", "2027-01-31")
    assert (event["start"], event["end"]) == ({"date": "2027-01-31"}, {"date": "2027-02-01"})


def dates_from_rule(event):
    """Work out the dates of a repeating event, the way a calendar app would."""
    start = datetime.fromisoformat(event["start"]["dateTime"])
    lines = [line.replace(";TZID=America/Toronto", "") for line in event["recurrence"]]
    return list(rrulestr("\n".join(lines), dtstart=start, forceset=True))


@pytest.mark.parametrize("day, every_weeks, first_date", [
    (0, 1, "2027-01-11"),  # a Monday is lost to the study break
    (4, 1, "2027-01-11"),  # Fridays also lose Good Friday
    (3, 2, "2027-01-14"),
    (3, 2, "2027-01-21"),
    (0, 1, "2027-02-15"),  # the first date is a day off
])
def test_repeating_event_has_the_same_dates_as_the_planner(day, every_weeks, first_date):
    times = meetings({"kind": "Lab", "day": day, "every_weeks": every_weeks,
                      "first_date": first_date, "last_date": "2027-04-13",
                      "start_time": "11:00", "end_time": "13:00"})
    event = repeating_event("TEST101 Lab", times, every_weeks, "Room 1")
    assert dates_from_rule(event) == [start for start, _ in times]


def test_class_without_days_off_has_no_skipped_dates():
    times = [(datetime(2027, 1, 11, 9), datetime(2027, 1, 11, 10))]
    assert repeating_event("TEST101 Lecture", times, 1)["recurrence"] == [
        "RRULE:FREQ=WEEKLY;INTERVAL=1;COUNT=1"]
