"""Plan study blocks in free time. This file doesn't use the database or web pages."""
from collections import Counter
from datetime import date, datetime, time, timedelta

WEEKDAY_HOURS = time(9), time(21)
WEEKEND_HOURS = time(10), time(18)
BLOCK = 60  # minutes
MAX_PER_DAY = 4 * 60
MAX_PER_TASK_PER_DAY = 2 * 60
BREAK = timedelta(minutes=15)  # before and after each class
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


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


def make_plan(tasks, busy, now, done=()):
    """Give the most urgent task the earliest free time, then the next, and so on.

    tasks: rows with id, due, hours (still to do) and priority
    busy: (start, end) pairs, such as classes
    done: finished blocks with task_id, start and end, which count toward the daily limits
    Returns the study blocks in time order, and the hours that didn't fit for each task id.
    """
    taken = [(start - BREAK, end + BREAK) for start, end in busy]
    studied = Counter()  # minutes of study so far, for each day and each (day, task)
    blocks, short = [], {}

    def record(task_id, start, end):
        taken.append((start, end))
        minutes = (end - start) // timedelta(minutes=1)
        studied[start.date()] += minutes
        studied[start.date(), task_id] += minutes

    for block in done:
        record(block["task_id"], block["start"], block["end"])

    for task in sorted(tasks, key=lambda t: (t["due"], PRIORITY_ORDER[t["priority"]])):
        left = round(task["hours"] * 60)  # minutes
        day = now.date()
        # Days are filled in order, so the due date is only used if earlier days are full.
        while left and day <= date.fromisoformat(task["due"]):
            today = min(left, MAX_PER_DAY - studied[day],
                        MAX_PER_TASK_PER_DAY - studied[day, task["id"]])
            while today > 0:
                minutes = min(BLOCK, today)
                length = timedelta(minutes=minutes)
                start = first_free(day, length, taken, now)
                if start is None:
                    break
                blocks.append({"task_id": task["id"], "start": start, "end": start + length})
                record(task["id"], start, start + length)
                today -= minutes
                left -= minutes
            day += timedelta(days=1)
        if left:
            short[task["id"]] = left / 60

    return sorted(blocks, key=lambda b: b["start"]), short
