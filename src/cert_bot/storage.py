from __future__ import annotations

import asyncio
import json
from pathlib import Path


class FavoriteStore:
    """Per-user favorite certification storage backed by a JSON file."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = asyncio.Lock()

    def _read_all_sync(self) -> dict[str, list[str]]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    str(k): list(v) for k, v in data.items() if isinstance(v, list)
                }
        except (json.JSONDecodeError, OSError):
            pass
        return {}

    def _write_all_sync(self, data: dict[str, list[str]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self.path)

    async def get_favorites(self, user_id: int) -> list[str]:
        async with self._lock:
            data = self._read_all_sync()
            return list(data.get(str(user_id), []))

    async def add_favorite(self, user_id: int, cert_id: str) -> bool:
        """Add cert_id to user's favorites. Returns False if already present."""
        async with self._lock:
            data = self._read_all_sync()
            key = str(user_id)
            items = data.get(key, [])
            if cert_id in items:
                return False
            items.append(cert_id)
            data[key] = items
            self._write_all_sync(data)
            return True

    async def remove_favorite(self, user_id: int, cert_id: str) -> bool:
        """Remove cert_id from user's favorites. Returns False if not found."""
        async with self._lock:
            data = self._read_all_sync()
            key = str(user_id)
            items = data.get(key, [])
            if cert_id not in items:
                return False
            data[key] = [item for item in items if item != cert_id]
            self._write_all_sync(data)
            return True

    async def clear_favorites(self, user_id: int) -> int:
        """Clear all favorites for a user. Returns removed count."""
        async with self._lock:
            data = self._read_all_sync()
            key = str(user_id)
            count = len(data.get(key, []))
            if count > 0:
                data[key] = []
                self._write_all_sync(data)
            return count
