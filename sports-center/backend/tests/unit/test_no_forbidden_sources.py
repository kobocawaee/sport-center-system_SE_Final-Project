"""AD-14 守門：schema 只經 Alembic、測試只連真 PostgreSQL。"""
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
# 以拼接方式寫，避免本檔自己命中
FORBIDDEN = ["create" + "_all", "sql" + "ite"]
SKIP_DIRS = {"__pycache__", ".pytest_cache", "venv", ".venv", "node_modules", "egg-info"}
SUFFIXES = {".py", ".toml", ".ini", ".cfg"}


def _sources():
    for p in BACKEND.rglob("*"):
        if not p.is_file() or any(d in part for part in p.parts for d in SKIP_DIRS):
            continue
        if p.suffix in SUFFIXES or p.name == "Dockerfile":
            yield p
    compose = ROOT / "docker-compose.yml"
    if compose.exists():
        yield compose


def test_no_forbidden_strings():
    hits = []
    for p in _sources():
        text = p.read_text(encoding="utf-8", errors="ignore").lower()
        hits += [f"{p}: {w}" for w in FORBIDDEN if w in text]
    assert not hits, hits
