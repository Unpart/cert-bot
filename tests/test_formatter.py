from __future__ import annotations

from datetime import date

from cert_bot.formatter import filter_upcoming_sessions, format_dday
from cert_bot.models import ExamSession


def test_format_dday() -> None:
    today = date(2027, 1, 10)

    upcoming = ExamSession(
        round_name="제587회",
        registration="-",
        exam_date="2027-01-16",
        start_date=date(2027, 1, 16),
        end_date=date(2027, 1, 16),
    )
    assert format_dday(upcoming, today) == " `[D-6]`"

    ongoing = ExamSession(
        round_name="제1회 필기",
        registration="-",
        exam_date="2027-01-05 ~ 2027-01-15",
        start_date=date(2027, 1, 5),
        end_date=date(2027, 1, 15),
    )
    assert format_dday(ongoing, today) == " `[시험 진행 중]`"


def test_filter_upcoming_sessions() -> None:
    today = date(2027, 2, 1)
    sessions = [
        ExamSession("지난회차", "-", "2027-01-16", start_date=date(2027, 1, 16), end_date=date(2027, 1, 16)),
        ExamSession("다음회차", "-", "2027-02-14", start_date=date(2027, 2, 14), end_date=date(2027, 2, 14)),
        ExamSession("상시", "-", "상시 시행"),
    ]
    filtered = filter_upcoming_sessions(sessions, today)
    assert [s.round_name for s in filtered] == ["다음회차", "상시"]
