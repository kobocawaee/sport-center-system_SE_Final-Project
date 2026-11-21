"""Story 10.1／10.2 守門：`tests/e2e/` 的測試程式碼不得直接寫資料庫（示範流程不手動改資料庫）。

兩層：
1. **禁止匯入資料庫存取套件**（Story 10.2 起，以 AST 判斷，不靠文字比對）：`sqlalchemy`（含 ORM、`text`、`insert`／`update`）、
   `psycopg`／`psycopg2`／`asyncpg`、Python 內建的輕量資料庫模組、`app.platform.db`／`app.platform.uow`，以及 `importlib.import_module`／`__import__`
   （避免動態匯入繞過）。e2e 沒有 session、連線，就沒有 ORM 或 `.execute(` 可用，根本擋住 10.1 留下的「ORM 寫法」缺口。
   Story 10.2 code review 補強：另禁 `importlib`（含 `import_module as 別名`）、`exec`／`eval`／`compile`、
   任何 `*repository` 模組（repository 函式吃 session／連線，不需匯入 sqlalchemy 就能寫庫）、
   以及測試取得連線的兩條路：要 `migrated_engine` 等資料庫 fixture、讀 `.engine` 屬性（如 `e2e.app.state.engine`）。
   `conftest.py` 本身是前置準備（清表、建 app），只豁免 fixture／屬性這兩項，匯入規則照樣適用。
   **這是啟發式守門**：用字串拼接屬性名（`getattr(x, "eng" + "ine")`）之類的刻意寫法擋不住，目的是擋住誤用，不是防惡意。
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
BANNED_MODULES = (
    "sqlalchemy", "psycopg", "psycopg2", "asyncpg", "sql" + "ite3", "app.platform.db", "app.platform.uow", "importlib",
)
BANNED_ATTR_CALLS = ("import_module", "__import__")  # importlib.import_module(...)、x.__import__(...)
BANNED_NAME_CALLS = ("import_module", "__import__", "exec", "eval", "compile")  # 只看單純名稱，不擋 re.compile 這類屬性呼叫
BANNED_FIXTURE_ARGS = ("migrated_engine", "clean_engine", "engine", "test_database_url", "db_session", "session")
BANNED_ATTRS = ("engine",)  # e2e.app.state.engine

PATTERNS = (
    ("INSERT", INSERT_SQL),
    ("UPDATE", UPDATE_SQL),
    ("DELETE", DELETE_SQL),
    ("TRUNCATE", TRUNCATE_SQL),
)


def _is_banned(module: str) -> bool:
    return any(module == m or module.startswith(m + ".") for m in BANNED_MODULES)


def _is_repository(module: str) -> bool:
    return module.rsplit(".", 1)[-1].endswith("repository")


def import_violations(source: str, *, is_conftest: bool = False) -> list[str]:
    """AST 掃描：匯入被禁模組或 repository、動態匯入／exec／eval，以及（非 conftest）資料庫 fixture 與 `.engine`。
    語法錯誤直接拋出（大聲失敗）。"""
    hits = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            hits += [f"匯入 {a.name}" for a in node.names if _is_banned(a.name) or _is_repository(a.name)]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level == 0:
                names = [module] + [f"{module}.{a.name}" for a in node.names]
                if any(_is_banned(n) or _is_repository(n) for n in names):
                    hits.append(f"匯入 {module}")
        elif isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute) and f.attr in BANNED_ATTR_CALLS:
                hits.append(f"動態匯入 {f.attr}")
            elif isinstance(f, ast.Name) and f.id in BANNED_NAME_CALLS:
                hits.append(f"動態匯入或執行字串 {f.id}")
        elif not is_conftest and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            hits += [f"取得資料庫連線 fixture {a.arg}" for a in args if a.arg in BANNED_FIXTURE_ARGS]
        elif not is_conftest and isinstance(node, ast.Attribute) and node.attr in BANNED_ATTRS:
            hits.append(f"讀取 .{node.attr}")
    return hits


def find_violations(root: Path) -> list[str]:
    hits = []
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for name, pattern in PATTERNS:
            if pattern.search(text):
                hits.append(f"{path.name}: {name}")
        hits += [f"{path.name}: {h}" for h in import_violations(text, is_conftest=path.name == "conftest.py")]
    return hits


def test_e2e_沒有直接寫入資料庫():
    assert E2E_DIR.is_dir()
    assert list(E2E_DIR.glob("test_*.py"))  # 目錄存在且有測試，掃描才有意義
    assert find_violations(E2E_DIR) == []


def seed_bypass(source: str, seed_name: str) -> list[str]:
    """回傳沒有呼叫 `e2e.<seed_name>()` 的測試函式名（前置資料必須經 CLI，不可在測試裡自己湊）。"""
    hits = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            called = any(
                isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == seed_name
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "e2e"
                for n in ast.walk(node)
            )
            if not called:
                hits.append(node.name)
    return hits


def test_e2e_流程C每個測試都經_seed_flow_c_前置():
    """Story 10.3（AC6）：`seed_flow_c` 不被繞過——test_flow_c.py 的每個測試函式都呼叫 `e2e.seed_flow_c()`。"""
    source = (E2E_DIR / "test_flow_c.py").read_text(encoding="utf-8")
    assert "def test_" in source
    assert seed_bypass(source, "seed_flow_c") == []


def test_seed_bypass_自測():
    ok = "def test_a(e2e):\n    e2e.seed_flow_c()\n"
    assert seed_bypass(ok, "seed_flow_c") == []
    assert seed_bypass("def test_a(e2e):\n    pass\n", "seed_flow_c") == ["test_a"]
    assert seed_bypass("def test_a(e2e):\n    other.seed_flow_c()\n", "seed_flow_c") == ["test_a"]  # 不是 e2e 的呼叫
    assert seed_bypass(ok + "def test_b(e2e):\n    e2e.tick()\n", "seed_flow_c") == ["test_b"]



def test_e2e_三條流程都在掃描範圍內(tmp_path):
    """Story 10.3（AC6）：流程 A、B、C 的測試檔都在被掃描的目錄裡；在其中任一檔加入寫庫寫法都會被抓到。"""
    names = {p.name for p in E2E_DIR.glob("test_flow_*.py")}
    assert {"test_flow_a.py", "test_flow_b.py", "test_flow_c.py"} <= names
    for name in ("test_flow_a.py", "test_flow_b.py", "test_flow_c.py"):
        (tmp_path / name).write_text("from sqlalchemy import text", encoding="utf-8")
        assert find_violations(tmp_path) == [f"{name}: 匯入 sqlalchemy"]
        (tmp_path / name).unlink()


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
    # Story 10.2 code review 補強
    "from importlib import import_module as im\nim('sqlalchemy')",  # 別名繞過
    "import importlib.util\nimportlib.util.find_spec('x')",
    "import importlib\ngetattr(importlib, 'import_' + 'module')('sqlalchemy')",
    "exec('import sqlalchemy')",
    "eval(\"__import__('os')\")",
    "compile('x', 'f', 'exec')",
    "from app.modules.identity import repository as r",  # repository 吃連線，不需匯入 sqlalchemy
    "from app.modules.identity.repository import insert_member",
    "from app.modules.identity.staff_repository import create_staff",
    "import app.modules.access.repository",
    "def test_x(migrated_engine):\n    pass",
    "def test_x(e2e, test_database_url):\n    pass",
    "async def test_x(*, engine):\n    pass",
    "def test_x(e2e):\n    e2e.app.state.engine.begin()",
    "x = obj.import_module('a')",  # 屬性式動態匯入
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
        "import re\nP = re.compile('x')",  # 只擋單純名稱的 compile，不擋 re.compile
        "from app.modules.identity import public",  # 只擋 repository，public 吃 uow、e2e 拿不到
        "def test_x(e2e):\n    e2e.client()",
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


def test_守門_conftest只豁免fixture與屬性不豁免匯入(tmp_path):
    (tmp_path / "conftest.py").write_text(
        "def e2e(migrated_engine, test_database_url):\n    return migrated_engine.engine\n", encoding="utf-8"
    )
    assert find_violations(tmp_path) == []  # 前置準備要建連線，允許
    (tmp_path / "conftest.py").write_text("import sqlalchemy\n", encoding="utf-8")
    assert find_violations(tmp_path) != []  # 匯入規則照樣適用
    (tmp_path / "conftest.py").unlink()
    (tmp_path / "test_x.py").write_text("def test_x(migrated_engine):\n    pass\n", encoding="utf-8")
    assert find_violations(tmp_path) != []  # 非 conftest 不豁免
