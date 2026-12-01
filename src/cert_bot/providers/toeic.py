from __future__ import annotations

import re
from bs4 import BeautifulSoup
import httpx

from cert_bot.models import CertMetadata, ExamSession
from cert_bot.providers.base import (
    DEFAULT_HEADERS,
    ScheduleProvider,
    clean_whitespace,
    extract_date_range,
)

TOEIC_SCHEDULE_URL = "https://exam.toeic.co.kr/receipt/examSchList.php"
_ROUND_RE = re.compile(r"제?\s*\d{3,4}회")


def parse_toeic_html(html: str) -> list[ExamSession]:
    """Parse YBM TOEIC exam schedule table."""
    soup = BeautifulSoup(html, "html.parser")
    sessions: list[ExamSession] = []

    for tr in soup.select("table tr"):
        tds = tr.find_all("td")
        if len(tds) < 4:
            continue

        round_text = clean_whitespace(tds[0].get_text(" ", strip=True))
        if not _ROUND_RE.search(round_text):
            continue

        exam_date = clean_whitespace(tds[1].get_text(" ", strip=True))
        result_date = clean_whitespace(tds[2].get_text(" ", strip=True))

        reg_parts = [
            clean_whitespace(p.get_text(" ", strip=True))
            for p in tds[3].select("p.exam_schedule_date")
        ]
        if reg_parts:
            registration = " / ".join(p for p in reg_parts if p)
        else:
            registration = clean_whitespace(tds[3].get_text(" ", strip=True))

        start_d, end_d = extract_date_range(exam_date)
        sessions.append(
            ExamSession(
                round_name=round_text,
                registration=registration or "-",
                exam_date=exam_date or "-",
                result_date=result_date or "-",
                start_date=start_d,
                end_date=end_d,
            )
        )

    return sessions


class ToeicProvider(ScheduleProvider):
    """Live schedule provider for YBM TOEIC."""

    def __init__(self, cert: CertMetadata) -> None:
        self.cert = cert

    async def fetch_sessions(self, client: httpx.AsyncClient) -> list[ExamSession]:
        response = await client.get(
            TOEIC_SCHEDULE_URL,
            headers=DEFAULT_HEADERS,
            timeout=10.0,
            follow_redirects=True,
        )
        response.raise_for_status()
        sessions = parse_toeic_html(response.text)
        if not sessions:
            raise ValueError("TOEIC 공식 페이지에서 시험 일정을 파싱하지 못했습니다.")
        return sessions
