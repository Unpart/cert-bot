from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class CertMetadata:
    """Static metadata describing a supported certification or language exam."""

    cert_id: str
    name: str
    organizer: str
    official_url: str
    category: str  # e.g. "IT/데이터", "보안", "어학"
    aliases: tuple[str, ...] = ()
    is_always_open: bool = False
    fee: str = ""


@dataclass(frozen=True)
class ExamSession:
    """A single exam round (or always-open rule) for a certification."""

    round_name: str
    registration: str
    exam_date: str
    result_date: str = "-"
    note: str = ""
    start_date: date | None = None
    end_date: date | None = None


@dataclass(frozen=True)
class ScheduleResult:
    """Result returned by the schedule service for a certification."""

    cert: CertMetadata
    sessions: list[ExamSession] = field(default_factory=list)
    source: str = "live"  # "live" | "cache" | "fallback"
    error_message: str | None = None
