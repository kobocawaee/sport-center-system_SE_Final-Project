"""AD-4 守門：除 clock.py 外，backend/app 不得直接取系統時間。"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

APP = Path(__file__).resolve().parents[2] / "app"
# 以拼接方式寫，避免本檔自己命中
FORBIDDEN = [
    "datetime." + "now(",
    "date." + "today(",
    "utc" + "now(",
    "CURRENT" + "_DATE",
    "CURRENT" + "_TIMESTAMP",
]
# 裸的 SQL now()（前面不是「.」；clock.now() 是合法的）
SQL_NOW = re.compile(r"(?<![.\w])now" + r"\(\)", re.IGNORECASE)


def test_no_direct_time_calls_outside_clock():
    hits = []
    for p in APP.rglob("*.py"):
        if p.name == "clock.py" and p.parent.name == "platform":
            continue
        text = p.read_text(encoding="utf-8").lower()
        hits += [f"{p.relative_to(APP)}: {w}" for w in FORBIDDEN if w.lower() in text]
        if SQL_NOW.search(text):
            hits.append(f"{p.relative_to(APP)}: SQL now()")
    assert not hits, hits
