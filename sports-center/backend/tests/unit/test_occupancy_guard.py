"""Story 5.6 守門（AD-8）：在場人數是派生值，只由 `access.occupancy()` 現算；不存欄位、不快取。"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
MIGRATIONS = ROOT / "migrations" / "versions"
# 任何像「目前人數」的欄位名稱
COLUMN = re.compile(
    r"""["'](occupancy|occupants?|head_?count|current_(count|people|occupancy|visitors?)|inside_count|in_venue_count|people_count)["']""",
    re.IGNORECASE,
)
CACHE = re.compile(r"\b(lru_cache|functools\.cache|cachetools)\b|@cache\b")


def find_column_violations(root: Path) -> list[str]:
    return [p.name for p in root.rglob("*.py") if COLUMN.search(p.read_text(encoding="utf-8"))]


def find_cache_violations(root: Path) -> list[str]:
    return [p.name for p in root.rglob("*.py") if CACHE.search(p.read_text(encoding="utf-8"))]


def test_migration_沒有任何儲存目前人數的欄位():
    assert not find_column_violations(MIGRATIONS)


def test_access_沒有快取():
    assert not find_cache_violations(APP / "modules" / "access")


def test_occupancy_只由entry未離場筆數計算():
    src = (APP / "modules" / "access" / "repository.py").read_text(encoding="utf-8")
    assert "SELECT COUNT(*) FROM entry WHERE venue_id = :v AND exit_at IS NULL" in src


def test_掃描函式能抓到違規(tmp_path):
    (tmp_path / "bad.py").write_text('op.add_column("venue", sa.Column("current_count", sa.Integer))\n', encoding="utf-8")
    (tmp_path / "cache.py").write_text("@functools.lru_cache\ndef occupancy(): ...\n", encoding="utf-8")
    assert find_column_violations(tmp_path) == ["bad.py"]
    assert find_cache_violations(tmp_path) == ["cache.py"]
