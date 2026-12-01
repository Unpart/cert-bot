from __future__ import annotations

import re

from bs4 import BeautifulSoup
import httpx

from cert_bot.models import CertMetadata, ExamSession
from cert_bot.providers.base import (
    DEFAULT_HEADERS,
    ScheduleProvider,
    clean_whitespace,
    ensure_year_in_text,
    extract_date_range,
)

DATAQ_SCHEDULE_URL = "https://www.dataq.or.kr/www/accept/schedule.do"
_YEAR_RE = re.compile(r"(20\d{2})\s*년")


def _detect_schedule_year(soup: BeautifulSoup) -> int | None:
    """Detect the schedule year from heading or table caption."""
    for selector in ("h4.text-header", "#tab0 table.table_schdule_all caption", "caption"):
        el = soup.select_one(selector)
        if el:
            m = _YEAR_RE.search(el.get_text(" ", strip=True))
            if m:
                return int(m.group(1))
    return None


def parse_dataq_html(html: str, subject_keyword: str) -> list[ExamSession]:
    """Parse K-Data schedule HTML table handling rowspan cells and page year."""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("#tab0 table.table_schdule_all") or soup.select_one(
        "table.table_schdule_all"
    )
    if table is None:
        raise ValueError("K-Data 시험일정 테이블을 찾을 수 없습니다.")

    base_year = _detect_schedule_year(soup)
    sessions: list[ExamSession] = []
    current_subject = ""
    current_round = ""

    for tr in table.select("tbody tr, tr"):
        cells = tr.find_all(["td", "th"], recursive=False)
        if not cells or all(c.name == "th" for c in cells):
            continue

        texts = [clean_whitespace(c.get_text(" ", strip=True)) for c in cells]
        if not texts:
            continue

        col_count = len(texts)
        if col_count >= 7:
            current_subject = texts[0]
            current_round = texts[1]
            exam_type = texts[2]
            registration = texts[3]
            exam_date = texts[5]
            result_date = texts[6] if col_count > 6 else "-"
        elif col_count == 6:
            if "회" in texts[0]:
                current_round = texts[0]
                exam_type = texts[1]
                registration = texts[2]
                exam_date = texts[4]
                result_date = texts[5]
            else:
                exam_type = texts[0]
                registration = texts[1]
                exam_date = texts[3]
                result_date = texts[4]
        elif col_count == 5:
            exam_type = texts[0]
            registration = texts[1]
            exam_date = texts[3]
            result_date = texts[4]
        else:
            continue

        if subject_keyword not in current_subject.replace(" ", ""):
            continue

        round_label = f"{current_round} {exam_type}".strip()
        start_d, end_d = extract_date_range(exam_date, default_year=base_year)

        sessions.append(
            ExamSession(
                round_name=round_label,
                registration=ensure_year_in_text(registration, base_year) or "-",
                exam_date=ensure_year_in_text(exam_date, base_year) or "-",
                result_date=ensure_year_in_text(result_date, base_year) or "-",
                start_date=start_d,
                end_date=end_d,
            )
        )

    return sessions


class DataQProvider(ScheduleProvider):
    """Live schedule provider for K-Data certifications (빅데이터분석기사, SQLD, ADsP)."""

    def __init__(self, cert: CertMetadata, subject_keyword: str) -> None:
        self.cert = cert
        self.subject_keyword = subject_keyword.replace(" ", "")

    async def fetch_sessions(self, client: httpx.AsyncClient) -> list[ExamSession]:
        response = await client.get(
            DATAQ_SCHEDULE_URL,
            headers=DEFAULT_HEADERS,
            timeout=10.0,
            follow_redirects=True,
        )
        response.raise_for_status()
        sessions = parse_dataq_html(response.text, self.subject_keyword)
        if not sessions:
            raise ValueError(f"K-Data에서 '{self.cert.name}' 일정을 찾지 못했습니다.")
        return sessions
