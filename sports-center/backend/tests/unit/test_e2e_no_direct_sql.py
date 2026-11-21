"""Story 10.1／10.2 守門：`tests/e2e/` 的測試程式碼不得直接寫資料庫（示範流程不手動改資料庫）。

兩層：
1. **禁止匯入資料庫存取套件**（Story 10.2 起，以 AST 判斷，不靠文字比對）：`sqlalchemy`（含 ORM、`text`、`insert`／`update`）、
   `psycopg`／`psycopg2`／`asyncpg`、Python 內建的輕量資料庫模組、`app.platform.db`／`app.platform.uow`，以及 `importlib.import_module`／`__import__`
   （避免動態匯入繞過）。e2e 沒有 session、連線，就沒有 ORM 或 `.execute(` 可用，根本擋住 10.1 留下的「ORM 寫法」缺口。
   清表等前置經 `tests/conftest.py` 的 `truncate_business_tables`（該檔不在掃描範圍），fixture 以函式名稱呼叫，不需匯入 sqlalchemy。
2. **SQL 文字掃描**（沿用 10.1，啟發式）：擋 `INSERT INTO`、`UPDATE … SET`、`DELETE FROM`、`TRUNCATE`，作為經其他途徑拿到連線時的後盾。
   註解或字串裡出現同樣的字會被誤判，但那是大聲失敗、改寫即可，不會漏放。
"""
import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

E2E_DIR = Path(__file__).resolve().parents[1] / "e2e"
_WS = r"(?:\s|\\[nrt])+"  # 空白，或字串字面值裡寫成兩個字元的跳脫（反斜線加 n、t、r）
INSERT_SQL = re.compile(rf"\bINSERT{_WS}INTO\b", re.IGNORECASE)
UPDATE_SQL = re.compile(rf"\bUPDATE{_WS}[\w\".]+{_WS}SET\b", re.IGNORECASE)
DELETE_SQL = re.compile(rf"\bDELETE{_WS}FROM\b", re.IGNORECASE)
TRUNCATE_SQL = re.compile(rf"\bTRUNCATE{_WS}(?:TABLE{_WS})?[\"\w]", re.IGNORECASE)
# 禁止匯入的模組（含其子模組）
BANNED_MODULES = ("sqlalchemy", "psycopg", "psycopg2", "asyncpg", "sql" + "ite3", "app.platform.db", "app.platform.uow")
BANNED_CALLS = ("import_module", "__import__")  # importlib.import_module(...)、__import__(...)

PATTERNS = (
    ("INSERT", INSERT_SQL),
    ("UPDATE", UPDATE_SQL),
    ("DELETE", DELETE_SQL),
    ("TRUNCATE", TRUNCATE_SQL),
)


def _is_banned(module: str) -> bool:
    return any(module == m or module.startswith(m + ".") for m in BANNED_MODULES)


def import_violations(source: str) -> list[str]:
    """AST 掃描：匯入被禁模組、或動態匯入。語法錯誤直接拋出（大聲失敗）。"""
    hits = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            hits += [f"匯入 {a.name}" for a in node.names if _is_banned(a.name)]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level == 0 and (_is_banned(module) or any(_is_banned(f"{module}.{a.name}") for a in node.names)):
                hits.append(f"匯入 {module}")
        elif isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in BANNED_CALLS:
                hits.append(f"動態匯入 {name}")
    return hits


def find_violations(root: Path) -> list[str]:
    hits = []
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for name, pattern in PATTERNS:
            if pattern.search(text):
                hits.append(f"{path.name}: {name}")
        hits += [f"{path.name}: {h}" for h in import_violations(text)]
    return hits


def test_e2e_沒有直接寫入資料庫():
    assert E2E_DIR.is_dir()
    assert list(E2E_DIR.glob("test_*.py"))  # 目錄存在且有測試，掃描才有意義
    assert find_violations(E2E_DIR) == []


SQL_VIOLATIONS = [
    'conn.execute(text("INSERT INTO member (name) VALUES (1)"))',
    'conn.execute(text("insert   into member"))',
    'conn.execute(text("INSERT\\n  INTO member"))',
    'conn.execute(text("""\\n  insert\\n  into member\\n"""))',
    'conn.execute(text("UPDATE reservation SET status = 1"))',
    'conn.execute(text("DELETE FROM reservation"))',
    'conn.execute(text("delete   from reservation"))',
    'conn.execute(text("TRUNCATE member CASCADE"))',
    'conn.execute(text("truncate table member"))',
]
# 10.2：只要匯入就擋（不論用 insert／update／text／ORM Session 或別名）
IMPORT_VIOLATIONS = [
    "from sqlalchemy import insert",
    "from sqlalchemy import select, update",
    "from sqlalchemy import select, delete",
    "from sqlalchemy import select, text",  # 10.1 守門漏的：text 也能 execute 任意字串
    "from sqlalchemy import (\n    select,\n    text,\n)",
    "from sqlalchemy.dialects.postgresql import insert",
    "from sqlalchemy.orm import Session",  # ORM 寫法（session.add／merge）
    "from sqlalchemy.orm import Session as S",
    "import sqlalchemy",
    "import sqlalchemy as sa\nsa.insert(member)",
    "import sqlalchemy.orm",
    "import os, sqlalchemy",
    "import psycopg",
    "import psycopg2",
    "from psycopg import connect",
    "import sql" + "ite3",
    "import asyncpg",
    "from app.platform.db import make_engine",
    "from app.platform import db",
    "from app.platform.uow import open_uow",
    "from app.platform import uow",
    "import importlib\nimportlib.import_module('sqlalchemy')",
    "from importlib import import_module\nimport_module('sqlalchemy')",
    "__import__('sqlalchemy')",
    "def f():\n    from sqlalchemy import text  # 函式內匯入也要擋",
]


@pytest.mark.parametrize("line", SQL_VIOLATIONS + IMPORT_VIOLATIONS)
def test_守門能抓到違規(tmp_path, line):
    (tmp_path / "test_bad.py").write_text(line + "\n", encoding="utf-8")
    assert find_violations(tmp_path) != []


@pytest.mark.parametrize(
    "line",
    [
        'assert res.json()["updated"] is True\nx = "select 1"',
        "d = {}\nd.update({'a': 1})",
        "truncate_business_tables(engine)",
        "inserted = 1\ndeleted = 2",
        "rows = res.json()['items']  # 只經 HTTP",
        "from fastapi.testclient import TestClient\nfrom app.cli.main import main\nfrom app.platform.settings import Settings",
        "from app.platform.clock import FixedClock, OffsetClock\nfrom tests.conftest import truncate_business_tables",
        "import sqlalchemy_like_name",  # 只擋模組本身與其子模組，不擋名稱相近者
        "from app.platform.dbx import x",
        "from . import sqlalchemy",  # 相對匯入是本專案自己的檔案，不是套件
        "from .sqlalchemy import helper",  # 同上：module 名叫 sqlalchemy 但 level>0，也不是套件
    ],
)
def test_守門不誤判一般寫法(tmp_path, line):
    (tmp_path / "test_ok.py").write_text(line + "\n", encoding="utf-8")
    assert find_violations(tmp_path) == []


def test_守門掃描子目錄(tmp_path):
    sub = tmp_path / "fixtures" / "deep"
    sub.mkdir(parents=True)
    (sub / "helper.py").write_text("import sqlalchemy\n", encoding="utf-8")
    assert find_violations(tmp_path) != []
