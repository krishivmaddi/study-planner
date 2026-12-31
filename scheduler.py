"""Plan study blocks in free time. This file doesn't use the database or web pages."""
from datetime import date, datetime, time, timedelta

WEEKDAY_HOURS = time(9), time(21)
WEEKEND_HOURS = time(10), time(18)
BLOCK = timedelta(hours=1)
MAX_PER_DAY = timedelta(hours=4)
MAX_PER_TASK_PER_DAY = timedelta(hours=2)
BREAK = timedelta(minutes=15)  # before and after each class
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}
NO_TIME = timedelta(0)


def round_up(moment):
    """Move a time forward to the next quarter hour, so blocks start at tidy times."""
    midnight = datetime.combine(moment, time())
    quarter = timedelta(minutes=15)
    return midnight + -(-(moment - midnight) // quarter) * quarter


def first_free(day, length, taken, now):
    """Return the earliest start on this day with enough free time, or None."""
    opens, closes = WEEKEND_HOURS if day.weekday() >= 5 else WEEKDAY_HOURS
    start = max(datetime.combine(day, opens), round_up(now))
    for taken_start, taken_end in sorted(taken):
        if start + length <= taken_start:
            break  # it fits before this one
        start = max(start, taken_end)
    return start if start + length <= datetime.combine(day, closes) else None


def make_plan(tasks, busy, now):
    """Give the most urgent task the earliest free time, then the next, and so on.

    tasks: rows with id, due, hours (still to do) and priority
    busy: (start, end) pairs, such as classes
    Returns the study blocks in time order, and the hours that didn't fit for each task id.
    """
    taken = [(start - BREAK, end + BREAK) for start, end in busy]
    studied = {}  # study time planned so far on each day
    blocks, short = [], {}

    for task in sorted(tasks, key=lambda t: (t["due"], PRIORITY_ORDER[t["priority"]])):
        left = timedelta(minutes=round(task["hours"] * 60))
        day = now.date()
        while left and day < date.fromisoformat(task["due"]):  # finish the day before
            today = min(left, MAX_PER_TASK_PER_DAY, MAX_PER_DAY - studied.get(day, NO_TIME))
            while today:
                length = min(BLOCK, today)
                start = first_free(day, length, taken, now)
                if start is None:
                    break
                blocks.append({"task_id": task["id"], "start": start, "end": start + length})
                taken.append((start, start + length))
                studied[day] = studied.get(day, NO_TIME) + length
                today -= length
                left -= length
            day += timedelta(days=1)
        if left:
            short[task["id"]] = left / timedelta(hours=1)

    return sorted(blocks, key=lambda b: b["start"]), short
