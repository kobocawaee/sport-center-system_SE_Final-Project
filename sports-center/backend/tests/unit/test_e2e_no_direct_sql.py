"""Story 10.1 守門：`tests/e2e/` 的測試程式碼不得直接 INSERT／UPDATE／DELETE／TRUNCATE（示範流程不手動改資料庫）。

這是對原始碼文字的啟發式掃描：擋住常見寫法，不保證擋住刻意迴避的寫法（例如把 SQL 拆成字串相接）。
註解或字串裡出現同樣的字會被誤判，但那是大聲失敗、改寫即可，不會漏放。
"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

E2E_DIR = Path(__file__).resolve().parents[1] / "e2e"
_WRITE_NAME = r"(?:insert|update|delete)"
_WS = r"(?:\s|\\[nrt])+"  # 空白，或字串字面值裡寫成兩個字元的跳脫（反斜線加 n、t、r）
INSERT_SQL = re.compile(rf"\bINSERT{_WS}INTO\b", re.IGNORECASE)
UPDATE_SQL = re.compile(rf"\bUPDATE{_WS}[\w\".]+{_WS}SET\b", re.IGNORECASE)
DELETE_SQL = re.compile(rf"\bDELETE{_WS}FROM\b", re.IGNORECASE)
TRUNCATE_SQL = re.compile(rf"\bTRUNCATE{_WS}(?:TABLE{_WS})?[\"\w]", re.IGNORECASE)
# from sqlalchemy[.x] import insert, ...（單行，或括號跨多行）
SA_IMPORT = re.compile(
    rf"from\s+sqlalchemy(?:\.\w+)*\s+import\s+(?:\([^)]*?|[^\n(]*?)\b{_WRITE_NAME}\b"
)
# sa.insert(...)、sqlalchemy.update(...)、sqlalchemy.dialects.postgresql.insert(...)
SA_ATTR_CALL = re.compile(rf"\b(?:sa|sqlalchemy)\.(?:\w+\.)*{_WRITE_NAME}\s*\(")

PATTERNS = (
    ("INSERT", INSERT_SQL),
    ("UPDATE", UPDATE_SQL),
    ("DELETE", DELETE_SQL),
    ("TRUNCATE", TRUNCATE_SQL),
    ("sqlalchemy insert/update/delete 匯入", SA_IMPORT),
    ("sqlalchemy insert/update/delete 呼叫", SA_ATTR_CALL),
)


def find_violations(root: Path) -> list[str]:
    hits = []
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for name, pattern in PATTERNS:
            if pattern.search(text):
                hits.append(f"{path.name}: {name}")
    return hits


def test_e2e_沒有直接寫入資料庫():
    assert E2E_DIR.is_dir()
    assert list(E2E_DIR.glob("test_*.py"))  # 目錄存在且有測試，掃描才有意義
    assert find_violations(E2E_DIR) == []


@pytest.mark.parametrize(
    "line",
    [
        'conn.execute(text("INSERT INTO member (name) VALUES (1)"))',
        'conn.execute(text("insert   into member"))',
        'conn.execute(text("INSERT\\n  INTO member"))',
        'conn.execute(text("""\n  insert\n  into member\n"""))',
        'conn.execute(text("UPDATE reservation SET status = 1"))',
        'conn.execute(text("DELETE FROM reservation"))',
        'conn.execute(text("delete   from reservation"))',
        'conn.execute(text("TRUNCATE member CASCADE"))',
        'conn.execute(text("truncate table member"))',
        "from sqlalchemy import insert",
        "from sqlalchemy import select, update",
        "from sqlalchemy import select, delete",
        "from sqlalchemy.dialects.postgresql import insert",
        "from sqlalchemy import (\n    select,\n    insert,\n)",
        "from sqlalchemy import (select,\n  update)",
        "import sqlalchemy as sa\nsa.insert(member)",
        "import sqlalchemy\nsqlalchemy.update(member)",
        "import sqlalchemy\nsqlalchemy.dialects.postgresql.insert(member)",
        "import sqlalchemy as sa\nsa.delete (member)",
    ],
)
def test_守門能抓到違規(tmp_path, line):
    (tmp_path / "test_bad.py").write_text(line + "\n", encoding="utf-8")
    assert find_violations(tmp_path) != []


@pytest.mark.parametrize(
    "line",
    [
        'assert res.json()["updated"] is True\nx = "select 1"',
        "from sqlalchemy import select, text",
        "from sqlalchemy import (\n    select,\n    text,\n)\nupdates = 1",
        "d = {}\nd.update({'a': 1})",
        "truncate_business_tables(engine)",
        "inserted = 1\ndeleted = 2",
        "rows = res.json()['items']  # 只經 HTTP",
    ],
)
def test_守門不誤判一般文字(tmp_path, line):
    (tmp_path / "test_ok.py").write_text(line + "\n", encoding="utf-8")
    assert find_violations(tmp_path) == []
