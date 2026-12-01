from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

from cert_bot.models import CertMetadata, ExamSession, ScheduleResult
from cert_bot.providers.base import ScheduleProvider, extract_date_range
from cert_bot.providers.builtin import BuiltinScheduleProvider
from cert_bot.providers.dataq import DataQProvider
from cert_bot.providers.toeic import ToeicProvider


SUPPORTED_CERTS: tuple[CertMetadata, ...] = (
    CertMetadata(
        cert_id="bigdata",
        name="빅데이터분석기사",
        organizer="한국데이터산업진흥원 (K-Data)",
        official_url="https://www.dataq.or.kr/www/accept/schedule.do",
        category="IT/데이터",
        aliases=("빅데이터", "빅분기", "bigdata", "빅데이터분석기사"),
        fee="필기 17,800원 / 실기 40,800원",
    ),
    CertMetadata(
        cert_id="infosec",
        name="정보보안기사",
        organizer="한국방송통신전파진흥원 (KCA)",
        official_url="https://www.cq.or.kr",
        category="보안",
        aliases=("정세기", "정보보안", "infosec", "정보보안기사"),
        fee="필기 19,400원 / 실기 약 22,600원",
    ),
    CertMetadata(
        cert_id="toeic",
        name="토익 (TOEIC)",
        organizer="YBM 한국TOEIC위원회",
        official_url="https://exam.toeic.co.kr/receipt/examSchList.php",
        category="어학",
        aliases=("토익", "toeic", "토익시험"),
        fee="정기 52,500원 (특별추가 57,700원)",
    ),
    CertMetadata(
        cert_id="opic",
        name="오픽 (OPIc)",
        organizer="멀티캠퍼스",
        official_url="https://www.opic.or.kr",
        category="어학",
        aliases=("오픽", "opic", "오픽시험"),
        is_always_open=True,
        fee="84,000원",
    ),
    CertMetadata(
        cert_id="sqld",
        name="SQLD (SQL 개발자)",
        organizer="한국데이터산업진흥원 (K-Data)",
        official_url="https://www.dataq.or.kr/www/accept/schedule.do",
        category="IT/데이터",
        aliases=("sqld", "sql개발자", "sql"),
        fee="50,000원",
    ),
    CertMetadata(
        cert_id="adsp",
        name="ADsP (데이터분석 준전문가)",
        organizer="한국데이터산업진흥원 (K-Data)",
        official_url="https://www.dataq.or.kr/www/accept/schedule.do",
        category="IT/데이터",
        aliases=("adsp", "데이터분석준전문가", "데이터분석"),
        fee="50,000원",
    ),
    CertMetadata(
        cert_id="linuxmaster",
        name="리눅스마스터 (1·2급)",
        organizer="한국정보통신진흥협회 (KAIT)",
        official_url="https://www.ihd.or.kr/guidecert1.do",
        category="IT/데이터",
        aliases=("리눅스마스터", "리눅스", "리마", "linuxmaster", "linux"),
        fee="2급 33,000원·55,000원 / 1급 60,000원·100,000원",
    ),
    CertMetadata(
        cert_id="comhwal",
        name="컴퓨터활용능력 (컴활)",
        organizer="대한상공회의소",
        official_url="https://license.korcham.net",
        category="IT/사무",
        aliases=("컴활", "컴퓨터활용능력", "컴활1급", "컴활2급", "comhwal"),
        is_always_open=True,
        fee="필기 20,500원 / 실기 25,000원",
    ),
    CertMetadata(
        cert_id="aice_associate",
        name="AICE Associate",
        organizer="KT · 한국경제신문",
        official_url="https://aice.study",
        category="IT/데이터",
        aliases=("aice", "aiceassociate", "에이스", "에이스어소시에이트"),
        fee="80,000원 (제휴대학 30% 할인 가능)",
    ),
    CertMetadata(
        cert_id="claude_cert",
        name="Anthropic Claude 자격증",
        organizer="Anthropic (Pearson VUE)",
        official_url="https://www.pearsonvue.com",
        category="IT/데이터",
        aliases=("클로드", "claude", "앤트로픽", "anthropic", "ccar", "ccdv", "ccao"),
        is_always_open=True,
        fee="Associate $99 / Developer $125 / Architect $125~$175",
    ),
)


def _build_providers() -> dict[str, ScheduleProvider]:
    cert_map = {c.cert_id: c for c in SUPPORTED_CERTS}
    return {
        "bigdata": DataQProvider(cert_map["bigdata"], subject_keyword="빅데이터분석기사"),
        "sqld": DataQProvider(cert_map["sqld"], subject_keyword="SQL"),
        "adsp": DataQProvider(cert_map["adsp"], subject_keyword="데이터분석"),
        "toeic": ToeicProvider(cert_map["toeic"]),
        "infosec": BuiltinScheduleProvider(cert_map["infosec"]),
        "opic": BuiltinScheduleProvider(cert_map["opic"]),
        "linuxmaster": BuiltinScheduleProvider(cert_map["linuxmaster"]),
        "comhwal": BuiltinScheduleProvider(cert_map["comhwal"]),
        "aice_associate": BuiltinScheduleProvider(cert_map["aice_associate"]),
        "claude_cert": BuiltinScheduleProvider(cert_map["claude_cert"]),
    }


class ScheduleService:
    """Hybrid schedule service: TTL cache -> live web crawling -> fallback JSON."""

    def __init__(
        self,
        default_schedules_path: Path,
        cache_ttl_seconds: int = 3600,
    ) -> None:
        self.default_schedules_path = default_schedules_path
        self.cache_ttl_seconds = cache_ttl_seconds
        self.providers: dict[str, ScheduleProvider] = _build_providers()
        self._cache: dict[str, tuple[float, list[ExamSession]]] = {}
        self._defaults = self._load_defaults()

    def _load_defaults(self) -> dict[str, list[ExamSession]]:
        if not self.default_schedules_path.exists():
            return {}
        raw = json.loads(self.default_schedules_path.read_text(encoding="utf-8"))
        parsed: dict[str, list[ExamSession]] = {}
        for cert_id, payload in raw.items():
            sessions: list[ExamSession] = []
            for item in payload.get("sessions", []):
                start_d, end_d = extract_date_range(item.get("exam_date", ""))
                sessions.append(
                    ExamSession(
                        round_name=item["round_name"],
                        registration=item.get("registration", "-"),
                        exam_date=item.get("exam_date", "-"),
                        result_date=item.get("result_date", "-"),
                        note=item.get("note", ""),
                        start_date=start_d,
                        end_date=end_d,
                    )
                )
            parsed[cert_id] = sessions
        return parsed

    def list_certs(self) -> list[CertMetadata]:
        return [p.cert for p in self.providers.values()]

    def resolve_cert(self, query: str) -> CertMetadata | None:
        """Resolve a user query (cert_id, exact name, or alias) to CertMetadata."""
        normalized = query.strip().lower().replace(" ", "")
        if not normalized:
            return None

        for provider in self.providers.values():
            cert = provider.cert
            if normalized == cert.cert_id.lower():
                return cert
            if normalized == cert.name.lower().replace(" ", ""):
                return cert
            if any(normalized == alias.lower().replace(" ", "") for alias in cert.aliases):
                return cert

        # Partial match fallback
        for provider in self.providers.values():
            cert = provider.cert
            if normalized in cert.name.lower().replace(" ", ""):
                return cert
        return None

    async def get_schedule(
        self, cert_id: str, force_refresh: bool = False
    ) -> ScheduleResult:
        provider = self.providers.get(cert_id)
        if provider is None:
            raise KeyError(f"지원하지 않는 자격증 ID입니다: {cert_id}")

        now = time.monotonic()
        if not force_refresh and cert_id in self._cache:
            cached_at, cached_sessions = self._cache[cert_id]
            if now - cached_at < self.cache_ttl_seconds:
                return ScheduleResult(
                    cert=provider.cert,
                    sessions=cached_sessions,
                    source="cache",
                )

        if isinstance(provider, BuiltinScheduleProvider):
            fallback_sessions = self._defaults.get(cert_id, [])
            return ScheduleResult(
                cert=provider.cert,
                sessions=fallback_sessions,
                source="builtin",
            )

        try:
            async with httpx.AsyncClient() as client:
                sessions = await provider.fetch_sessions(client)
            self._cache[cert_id] = (now, sessions)
            return ScheduleResult(
                cert=provider.cert,
                sessions=sessions,
                source="live",
            )
        except Exception as exc:
            fallback_sessions = self._defaults.get(cert_id, [])
            return ScheduleResult(
                cert=provider.cert,
                sessions=fallback_sessions,
                source="fallback",
                error_message=str(exc),
            )
