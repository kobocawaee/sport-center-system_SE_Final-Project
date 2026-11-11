"""AD-4 守門：除 clock.py 外，backend/app 不得直接取系統時間。"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

APP = Path(__file__).resolve().parents[2] / "app"
# 以拼接方式寫，避免本檔自己命中
FORBIDDEN = [
    "datetime." + "now(",
    "datetime." + "today(",
    "date." + "today(",
    "utc" + "now(",
    "CURRENT" + "_DATE",
    "CURRENT" + "_TIMESTAMP",
]
# 裸的 SQL now()（前面不是「.」或識別字字元）；clock.now()、self._base.now() 是合法的
BARE_NOW = re.compile(r"(?<![.\w])now" + r"\(\)", re.IGNORECASE)
# SQLAlchemy 的 func.now()、sa.func.now()、sqlalchemy.func.now()：前面雖有「.」，仍是資料庫時間
FUNC_NOW = re.compile(r"\bfunc\s*\.\s*now" + r"\s*\(", re.IGNORECASE)


def find_violations(text: str) -> list[str]:
    """回傳文字中違反「時間只經 Clock」的寫法；呼叫前不需轉小寫。"""
    text = text.lower()
    hits = [w for w in FORBIDDEN if w.lower() in text]
    if BARE_NOW.search(text):
        hits.append("SQL now()")
    if FUNC_NOW.search(text):
        hits.append("func.now()")
    return hits


def test_no_direct_time_calls_outside_clock():
    hits = []
    for p in APP.rglob("*.py"):
        if p.name == "clock.py" and p.parent.name == "platform":
            continue
        hits += [f"{p.relative_to(APP)}: {w}" for w in find_violations(p.read_text(encoding="utf-8"))]
    assert not hits, hits


@pytest.mark.parametrize(
    "code",
    [
        "x = datetime." + "now(TAIPEI)",
        "x = datetime." + "today()",
        "x = date." + "today()",
        "x = func." + "now()",
        "x = sa.func." + "now()",
        "x = sqlalchemy.func." + "now()",
        "server_default=text('now" + "()')",
        "x = now" + "()",
    ],
)
def test_guard_catches_violations(code):
    assert find_violations(code), code


@pytest.mark.parametrize(
    "code",
    [
        "x = clock.now()",
        "x = self._base.now()",
        "x = request.app.state.clock.now()",
        "x = (clock_var.get() or fallback).now().isoformat()",
    ],
)
def test_guard_allows_clock_calls(code):
    assert not find_violations(code), code
