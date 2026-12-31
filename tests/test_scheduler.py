"""Tests for the study block planner. Run from the project folder: python -m pytest"""
from datetime import datetime, timedelta

import pytest

from scheduler import make_plan

MONDAY = datetime(2027, 1, 11, 8)  # 8:00, before study hours start


def at(day, hour, minute=0):
    return datetime(2027, 1, day, hour, minute)


def task(id=1, due="2027-01-20", hours=1, priority="Medium"):
    return {"id": id, "due": due, "hours": hours, "priority": priority}


def starts(tasks, busy=(), now=MONDAY):
    """Plan the tasks and return (task id, start time) for each block."""
    blocks, _ = make_plan(tasks, busy, now)
    return [(b["task_id"], b["start"]) for b in blocks]


def test_no_tasks_gives_an_empty_plan():
    assert make_plan([], [], MONDAY) == ([], {})


def test_first_block_starts_when_study_hours_start():
    assert starts([task()]) == [(1, at(11, 9))]


def test_long_task_is_split_and_spread_over_days():
    # 5 hours at no more than 2 hours a day
    assert starts([task(hours=5)]) == [
        (1, at(11, 9)), (1, at(11, 10)), (1, at(12, 9)), (1, at(12, 10)), (1, at(13, 9))]


def test_leftover_half_hour_gets_a_short_block():
    blocks, short = make_plan([task(hours=1.5)], [], MONDAY)
    assert [b["end"] - b["start"] for b in blocks] == [
        timedelta(hours=1), timedelta(minutes=30)]
    assert short == {}


def test_blocks_keep_a_break_around_classes():
    # The gap from 10:00 to 11:00 is too short once both breaks are taken out.
    busy = [(at(11, 9), at(11, 10)), (at(11, 11), at(11, 12))]
    assert starts([task()], busy) == [(1, at(11, 12, 15))]


def test_block_uses_a_gap_that_is_just_big_enough():
    busy = [(at(11, 9), at(11, 10)), (at(11, 11, 30), at(11, 12))]
    assert starts([task()], busy) == [(1, at(11, 10, 15))]


def test_overlapping_classes_are_handled():
    busy = [(at(11, 9), at(11, 14)), (at(11, 10), at(11, 11))]
    assert starts([task()], busy) == [(1, at(11, 14, 15))]


def test_earlier_due_date_goes_first_even_with_lower_priority():
    tasks = [task(id=1, due="2027-01-20", priority="High"),
             task(id=2, due="2027-01-13", priority="Low")]
    assert starts(tasks) == [(2, at(11, 9)), (1, at(11, 10))]


def test_priority_breaks_a_tie():
    tasks = [task(id=1, priority="Low"), task(id=2, priority="High"), task(id=3)]
    assert [task_id for task_id, _ in starts(tasks)] == [2, 3, 1]


def test_no_more_than_four_hours_a_day():
    tasks = [task(id=n, hours=2) for n in (1, 2, 3)]
    days = [start.day for _, start in starts(tasks)]
    assert days == [11, 11, 11, 11, 12, 12]


def test_work_is_finished_the_day_before_it_is_due():
    blocks, short = make_plan([task(due="2027-01-13", hours=10)], [], MONDAY)
    assert {b["start"].day for b in blocks} == {11, 12}
    assert short == {1: 6}  # 2 days at 2 hours leaves 6 of the 10 hours


@pytest.mark.parametrize("due", ["2027-01-11", "2027-01-05"])
def test_task_due_today_or_overdue_is_reported_as_not_fitting(due):
    assert make_plan([task(due=due, hours=2)], [], MONDAY) == ([], {1: 2})


def test_weekend_hours_are_shorter():
    saturday = at(16, 8)
    assert starts([task()], now=saturday) == [(1, at(16, 10))]
    busy = [(at(16, 10), at(16, 17))]  # free from 17:15, but weekends end at 18:00
    assert starts([task()], busy, saturday) == [(1, at(17, 10))]


def test_nothing_is_planned_in_the_past():
    assert starts([task()], now=at(11, 14, 7)) == [(1, at(11, 14, 15))]
    assert starts([task()], now=at(11, 20, 30)) == [(1, at(12, 9))]
