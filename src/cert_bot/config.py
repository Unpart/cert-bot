from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


@dataclass(frozen=True)
class BotConfig:
    """Runtime configuration loaded from environment variables."""

    discord_token: str
    guild_id: int | None
    allowed_channel_id: int | None
    cache_ttl_seconds: int
    favorites_path: Path
    default_schedules_path: Path


def load_config() -> BotConfig:
    """Load configuration from `.env` and environment variables."""
    load_dotenv(PROJECT_ROOT / ".env")

    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError(
            "DISCORD_BOT_TOKEN 환경변수가 설정되지 않았습니다. .env 파일을 확인하세요."
        )

    guild_raw = os.getenv("DISCORD_GUILD_ID", "").strip()
    guild_id = int(guild_raw) if guild_raw.isdigit() else None

    channel_raw = os.getenv("ALLOWED_CHANNEL_ID", "").strip()
    allowed_channel_id = int(channel_raw) if channel_raw.isdigit() else None

    ttl_raw = os.getenv("CACHE_TTL_SECONDS", "3600").strip()
    cache_ttl = int(ttl_raw) if ttl_raw.isdigit() else 3600

    return BotConfig(
        discord_token=token,
        guild_id=guild_id,
        allowed_channel_id=allowed_channel_id,
        cache_ttl_seconds=cache_ttl,
        favorites_path=DATA_DIR / "favorites.json",
        default_schedules_path=DATA_DIR / "default_schedules.json",
    )
