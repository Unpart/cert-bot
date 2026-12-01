from __future__ import annotations

import httpx

from cert_bot.models import CertMetadata, ExamSession
from cert_bot.providers.base import ScheduleProvider


class BuiltinScheduleProvider(ScheduleProvider):
    """Provider backed by curated official schedules in default_schedules.json.

    Used for exams whose official portals do not expose a static HTML schedule table
    (e.g., KCA 정보보안기사) or always-open exams (e.g., OPIc).
    """

    def __init__(self, cert: CertMetadata) -> None:
        self.cert = cert

    async def fetch_sessions(self, client: httpx.AsyncClient) -> list[ExamSession]:
        # Intentionally delegates to curated default_schedules.json in ScheduleService
        raise LookupError(f"'{self.cert.name}'은(는) 내장 공식 일정 데이터를 사용합니다.")
