from __future__ import annotations

from pathlib import Path
import pytest

from cert_bot.storage import FavoriteStore


@pytest.mark.asyncio
async def test_favorite_store_crud(tmp_path: Path) -> None:
    store = FavoriteStore(tmp_path / "favorites.json")
    uid = 123456789

    assert await store.get_favorites(uid) == []
    assert await store.add_favorite(uid, "bigdata") is True
    assert await store.add_favorite(uid, "bigdata") is False
    assert await store.add_favorite(uid, "toeic") is True
    assert await store.get_favorites(uid) == ["bigdata", "toeic"]

    assert await store.remove_favorite(uid, "bigdata") is True
    assert await store.remove_favorite(uid, "bigdata") is False
    assert await store.get_favorites(uid) == ["toeic"]

    assert await store.clear_favorites(uid) == 1
    assert await store.get_favorites(uid) == []
