"""Make a Google calendar match the planner without creating duplicates.

This file works out what to change. It doesn't sign in to Google or use the database.
"""
from collections import Counter
from datetime import date, timedelta
import hashlib
import json

TIME_ZONE = "America/Toronto"


def all_day_event(title, due):
    """Describe a deadline. due is text like 2027-01-20."""
    next_day = date.fromisoformat(due) + timedelta(days=1)  # Google's end isn't included
    return {"summary": title, "start": {"date": due}, "end": {"date": next_day.isoformat()}}


def timed_event(title, start, end, location=""):
    """Describe one event, such as a study block."""
    return {"summary": title, "location": location,
            "start": {"dateTime": start.isoformat(), "timeZone": TIME_ZONE},
            "end": {"dateTime": end.isoformat(), "timeZone": TIME_ZONE}}


def repeating_event(title, times, every_weeks, location=""):
    """Describe a class as one repeating event.

    times: the (start, end) of every meeting, in order, with days off already left out
    """
    first, last = times[0][0], times[-1][0]
    step = timedelta(weeks=every_weeks)
    every_date = [first + step * n for n in range((last - first) // step + 1)]
    meets = {start for start, _ in times}
    skipped = [f"{day:%Y%m%dT%H%M%S}" for day in every_date if day not in meets]

    event = timed_event(title, *times[0], location)
    event["recurrence"] = [f"RRULE:FREQ=WEEKLY;INTERVAL={every_weeks};COUNT={len(every_date)}"]
    if skipped:
        event["recurrence"].append(f"EXDATE;TZID={TIME_ZONE}:{','.join(skipped)}")
    return event


def add_labels(key, event):
    """Add hidden labels: which planner item this is, and a fingerprint of its details."""
    details = json.dumps(event, sort_keys=True)
    fingerprint = hashlib.sha256(details.encode()).hexdigest()
    return {**event, "extendedProperties": {
        "private": {"planner_key": key, "fingerprint": fingerprint}}}


def get_labels(event):
    return event.get("extendedProperties", {}).get("private", {})


def find_changes(wanted, existing):
    """Compare the planner with Google.

    wanted: {key: event} for everything that should be in Google
    existing: the events that are in Google now
    Returns events to add, (id, event) pairs to update, and ids to delete.
    """
    add, update, delete = [], [], []
    found = set()
    for old in existing:
        key = get_labels(old).get("planner_key")
        # Leave events the planner didn't make, and single edited dates of a repeating class.
        if key is None or "recurringEventId" in old:
            continue
        if key not in wanted or key in found:  # no longer needed, or a duplicate
            delete.append(old["id"])
            continue
        found.add(key)
        new = add_labels(key, wanted[key])
        if get_labels(new) != get_labels(old):
            update.append((old["id"], new))
    for key, event in wanted.items():
        if key not in found:
            add.append(add_labels(key, event))
    return add, update, delete


def sync(calendar, wanted):
    """Make the calendar match, and return how many events were added, updated and deleted.

    calendar needs four methods: list_events(), add(event), update(id, event), delete(id)
    """
    add, update, delete = find_changes(wanted, calendar.list_events())
    for event in add:
        calendar.add(event)
    for event_id, event in update:
        calendar.update(event_id, event)
    for event_id in delete:
        calendar.delete(event_id)
    return Counter(added=len(add), updated=len(update), deleted=len(delete))
