from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import date

import httpx

from cert_bot.models import CertMetadata, ExamSession


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}

_FULL_DATE_RE = re.compile(r"(\d{4})[.\-/년\s]+(\d{1,2})[.\-/월\s]+(\d{1,2})일?")
_MD_RANGE_RE = re.compile(
    r"(\d{1,2})\.(\d{1,2})\s*(?:\([가-힣]+\))?\s*~\s*(?:(\d{1,2})\.)?(\d{1,2})\s*(?:\([가-힣]+\))?"
)
_MD_SINGLE_RE = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})(?!\d)")


def clean_whitespace(text: str) -> str:
    """Collapse internal whitespace and strip leading/trailing spaces."""
    return re.sub(r"\s+", " ", text).strip()


def extract_date_range(
    text: str, default_year: int | None = None
) -> tuple[date | None, date | None]:
    """Extract start and end dates from Korean date strings.

    Supports full YYYY.MM.DD strings as well as M.D / M.D~D / M.D~M.D
    when `default_year` is provided.
    """
    matches = _FULL_DATE_RE.findall(text)
    parsed: list[date] = []
    for year_s, month_s, day_s in matches:
        try:
            parsed.append(date(int(year_s), int(month_s), int(day_s)))
        except ValueError:
            continue

    if parsed:
        if len(parsed) == 1:
            return parsed[0], parsed[0]
        return parsed[0], parsed[-1]

    if default_year is None:
        return None, None

    range_match = _MD_RANGE_RE.search(text)
    if range_match:
        m1, d1, m2_opt, d2 = range_match.groups()
        m2 = m2_opt or m1
        try:
            start_d = date(default_year, int(m1), int(d1))
            end_d = date(default_year, int(m2), int(d2))
            return start_d, end_d
        except ValueError:
            return None, None

    md_matches = _MD_SINGLE_RE.findall(text)
    md_parsed: list[date] = []
    for m_s, d_s in md_matches:
        try:
            md_parsed.append(date(default_year, int(m_s), int(d_s)))
        except ValueError:
            continue

    if not md_parsed:
        return None, None
    if len(md_parsed) == 1:
        return md_parsed[0], md_parsed[0]
    return md_parsed[0], md_parsed[-1]


def ensure_year_in_text(text: str, default_year: int | None) -> str:
    """Prefix M.D date strings with `YYYY.` when no 4-digit year is present."""
    cleaned = clean_whitespace(text)
    if not cleaned or cleaned == "-" or default_year is None:
        return cleaned
    if re.search(r"\d{4}", cleaned):
        return cleaned

    # Replace "3.3~9" -> "2026.03.03 ~ 2026.03.09" or "4.4(토)" -> "2026.04.04(토)"
    start_d, end_d = extract_date_range(cleaned, default_year=default_year)
    if start_d is None:
        return f"{default_year}년 {cleaned}"

    if end_d is None or start_d == end_d:
        # Preserve trailing weekday/note like "(토)" if present
        suffix = re.sub(r"^\d{1,2}\.\d{1,2}", "", cleaned).strip()
        return f"{start_d:%Y.%m.%d}{suffix}"

    return f"{start_d:%Y.%m.%d} ~ {end_d:%Y.%m.%d}"


class ScheduleProvider(ABC):
    """Abstract base class for certification schedule providers."""

    cert: CertMetadata

    @abstractmethod
    async def fetch_sessions(self, client: httpx.AsyncClient) -> list[ExamSession]:
        """Fetch exam sessions from live source. Raise on failure for fallback."""
