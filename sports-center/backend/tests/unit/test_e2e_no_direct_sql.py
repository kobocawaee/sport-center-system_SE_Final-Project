"""Story 10.1 守門：`tests/e2e/` 的測試程式碼不得直接 INSERT／UPDATE（示範流程不手動改資料庫）。"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

E2E_DIR = Path(__file__).resolve().parents[1] / "e2e"
INSERT_SQL = re.compile(r"\bINSERT\s+INTO\b", re.IGNORECASE)
UPDATE_SQL = re.compile(r"\bUPDATE\s+[\w\".]+\s+SET\b", re.IGNORECASE)
SA_IMPORT = re.compile(r"from\s+sqlalchemy(?:\.\w+)*\s+import\s+[^\n]*\b(?:insert|update)\b")


def find_violations(root: Path) -> list[str]:
    hits = []
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for name, pattern in (("INSERT", INSERT_SQL), ("UPDATE", UPDATE_SQL), ("sqlalchemy insert/update", SA_IMPORT)):
            if pattern.search(text):
                hits.append(f"{path.name}: {name}")
    return hits


def test_e2e_沒有直接INSERT_UPDATE():
    assert E2E_DIR.is_dir()
    assert list(E2E_DIR.glob("test_*.py"))  # 目錄存在且有測試，掃描才有意義
    assert find_violations(E2E_DIR) == []


@pytest.mark.parametrize(
    "line",
    [
        'conn.execute(text("INSERT INTO member (name) VALUES (1)"))',
        'conn.execute(text("insert   into member"))',
        'conn.execute(text("UPDATE reservation SET status = 1"))',
        "from sqlalchemy import insert",
        "from sqlalchemy import select, update",
    ],
)
def test_守門能抓到違規(tmp_path, line):
    (tmp_path / "test_bad.py").write_text(line + "\n", encoding="utf-8")
    assert find_violations(tmp_path) != []


def test_守門不誤判一般文字(tmp_path):
    (tmp_path / "test_ok.py").write_text('assert res.json()["updated"] is True\nx = "select 1"\n', encoding="utf-8")
    assert find_violations(tmp_path) == []
