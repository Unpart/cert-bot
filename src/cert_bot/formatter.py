from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import discord

from cert_bot.models import ExamSession, ScheduleResult

KST = timezone(timedelta(hours=9))

_SOURCE_LABELS = {
    "live": "공식 사이트 실시간",
    "cache": "캐시 (최근 조회)",
    "builtin": "내장 공식 일정",
    "fallback": "백업 일정 (실시간 조회 실패)",
}

_CATEGORY_COLORS = {
    "IT/데이터": 0x3B82F6,
    "보안": 0xEF4444,
    "어학": 0x10B981,
}


def today_kst() -> date:
    """Return current date in KST (UTC+9)."""
    return datetime.now(KST).date()


def format_dday(session: ExamSession, today: date) -> str:
    """Compute human-readable D-day badge for an ExamSession."""
    if session.start_date is None:
        return ""
    end_d = session.end_date or session.start_date
    if session.start_date <= today <= end_d:
        return " `[시험 진행 중]`"
    diff = (session.start_date - today).days
    if diff == 0:
        return " `[D-Day]`"
    if diff > 0:
        return f" `[D-{diff}]`"
    return " `[종료]`"


def filter_upcoming_sessions(
    sessions: list[ExamSession],
    today: date,
    limit: int = 4,
    include_past: bool = False,
) -> list[ExamSession]:
    """Filter sessions to upcoming/ongoing ones unless include_past is True."""
    if include_past:
        return sessions[:limit]

    upcoming = [
        s
        for s in sessions
        if s.end_date is None or s.end_date >= today
    ]
    return upcoming[:limit]


def build_schedule_embed(
    result: ScheduleResult,
    today: date | None = None,
    limit: int = 4,
) -> discord.Embed:
    """Build a Discord Embed summarizing upcoming exam sessions."""
    ref_today = today or today_kst()
    cert = result.cert
    color = _CATEGORY_COLORS.get(cert.category, 0x6366F1)

    desc = f"주관: **{cert.organizer}** | 분야: `{cert.category}`"
    if cert.fee:
        desc += f"\n응시료: **{cert.fee}**"

    embed = discord.Embed(
        title=f"📅 {cert.name}",
        url=cert.official_url,
        description=desc,
        color=color,
    )

    upcoming = filter_upcoming_sessions(result.sessions, ref_today, limit=limit)
    if not upcoming:
        embed.add_field(
            name="📅 차기 시험 일정: 미정",
            value=(
                f"{ref_today.year}년 {ref_today.month}월 {ref_today.day}일 이후로 확정된 시험 일정이 아직 없습니다.\n"
                f"공식 홈페이지([바로가기]({cert.official_url}))에 신규 일정이 올라오면 자동으로 반영됩니다."
            ),
            inline=False,
        )
    else:
        for session in upcoming:
            dday = format_dday(session, ref_today)
            lines = [
                f"• **원서접수:** {session.registration}",
                f"• **시험일:** {session.exam_date}",
                f"• **결과발표:** {session.result_date}",
            ]
            if session.note:
                lines.append(f"• **참고:** {session.note}")
            embed.add_field(
                name=f"{session.round_name}{dday}",
                value="\n".join(lines),
                inline=False,
            )

    source_label = _SOURCE_LABELS.get(result.source, result.source)
    footer_text = f"출처: {source_label}"
    if result.error_message and result.source == "fallback":
        footer_text += " • 공식 사이트 연결 지연으로 백업 데이터를 표시합니다"
    embed.set_footer(text=footer_text)
    return embed
