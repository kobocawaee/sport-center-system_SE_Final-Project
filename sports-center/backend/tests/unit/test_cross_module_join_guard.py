"""Story 9.1 守門（AD-1）：跨模組讀取（JOIN 或單表 FROM 他模組的表）只允許出現在 reporting 模組。

人工決定 (a)（刻意偏離 epics.md 最後一條 AC）：現況 access、booking、compliance、courses、payments 的 repository.py
已直接 JOIN 他模組的表，全面改寫要動 Epic 1～8，範圍太大。故：
- reporting 不受限；
- 其他模組「現有」的跨模組讀取列在 `ALLOWED`（檔案＋被讀取的他模組表）；
- 白名單以外出現新的跨模組讀取，本測試失敗。
- code review（2026-11-20）決定 D1：掃描範圍從「只掃 JOIN」擴大到「單表 `FROM 他模組表`」（例如 payments 的 `SELECT member_no FROM member`）。
  實測單表讀取只有 `(payments/repository.py, member)` 一處，已在白名單內，故白名單不需增項。
白名單由 `find_cross_module_joins(APP / "modules")` 實際掃描產生，不憑印象；清掉舊 JOIN 後請同步縮減白名單
（`test_白名單沒有過期項目`）。

判定：掃描各模組內所有字串字面值；其中 `FROM`／`JOIN`（含 `FROM a, b` 逗號寫法）的表若屬於另一個模組就算跨模組讀取。
限制：只認寫在字串字面值裡的 SQL（各模組目前都用 `text()` 原生 SQL）；若改用 ORM 的 `.join()` 或以變數拼表名，掃不到。
表所屬模組以該模組 repository 實際寫入（INSERT／UPDATE）的表為準，見 `OWNER`。
"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
MODULES = ROOT / "app" / "modules"
MIGRATIONS = ROOT / "migrations" / "versions"

UNRESTRICTED = {"reporting"}  # 唯一可直接 JOIN 多模組資料表者（唯讀查詢）

# 資料表 → 擁有它的模組（platform 的共用表不屬任何業務模組，JOIN 它也算跨模組）
OWNER: dict[str, str] = {
    "venue": "venues",
    "ticket_type": "access", "member_ticket": "access", "entry": "access",
    "reservation": "booking", "price_rule": "booking",
    "payment": "payments",
    "member": "identity", "staff": "identity", "category_application": "identity",
    "category_discount": "identity", "notification": "identity",
    "violation": "compliance", "suspension": "compliance",
    "course": "courses", "course_session": "courses", "enrollment": "courses",
    "rule_parameter": "rules", "rule_parameter_log": "rules", "login_throttle": "platform",
}

# 現有的跨模組讀取：(模組內檔案, 被讀取的他模組表)。由實際掃描產生（2026-11-19；D1 擴大後 2026-11-20 重掃，無增項）；identity 沒有跨模組讀取。
ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        ("access/repository.py", "venue"),
        ("booking/repository.py", "venue"),
        ("compliance/repository.py", "staff"),
        ("courses/repository.py", "staff"),
        ("courses/repository.py", "venue"),
        ("payments/repository.py", "member"),
        ("payments/repository.py", "staff"),
    }
)

_LITERAL = re.compile(r'"""(.*?)"""|"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'', re.S)
_TABLE = re.compile(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)", re.I)
_COMMA = re.compile(r"\bFROM\s+[a-z_]\w*(?:\s+(?:AS\s+)?[a-z_]\w*)?\s*,\s*([a-z_][a-z0-9_]*)", re.I)
_ADJACENT = re.compile(r'"\s*\n\s*f?"')  # 相鄰字串字面值（隱式接合）併成同一段 SQL


def find_cross_module_joins(modules_dir: Path) -> set[tuple[str, str]]:
    """回傳 {(相對 modules_dir 的檔案, 被 JOIN／FROM 的他模組表)}；reporting 略過。"""
    found: set[tuple[str, str]] = set()
    for path in sorted(modules_dir.rglob("*.py")):
        rel = path.relative_to(modules_dir)
        module = rel.parts[0]
        if module in UNRESTRICTED:
            continue
        text = _ADJACENT.sub("", path.read_text(encoding="utf-8"))
        for m in _LITERAL.finditer(text):
            sql = next(g for g in m.groups() if g is not None)
            tables = {t.lower() for t in _TABLE.findall(sql)} | {t.lower() for t in _COMMA.findall(sql)}
            found |= {(rel.as_posix(), t) for t in tables if t in OWNER and OWNER[t] != module}
    return found


def test_非_reporting_模組沒有白名單以外的跨模組讀取():
    new = sorted(find_cross_module_joins(MODULES) - ALLOWED)
    assert not new, (
        "AD-1：跨模組讀取（JOIN／FROM 他模組的表）只能出現在 reporting 模組。這些檔案新增了跨模組讀取，"
        f"請改走對方模組的 public.py，或把查詢移到 reporting：{new}"
    )


def test_白名單沒有過期項目():
    stale = sorted(ALLOWED - find_cross_module_joins(MODULES))
    assert not stale, f"白名單內這些項目已不存在，請從 ALLOWED 移除：{stale}"


def test_白名單只含既有模組檔案且不含_reporting():
    for rel, table in ALLOWED:
        assert (MODULES / rel).is_file(), rel
        assert rel.split("/")[0] not in UNRESTRICTED
        assert table in OWNER


def test_migration_建立的每張表都有所屬模組():
    created = set()
    for p in MIGRATIONS.glob("*.py"):
        created |= set(re.findall(r'create_table\(\s*"([a-z_]+)"', p.read_text(encoding="utf-8")))
    assert created, "沒有掃到任何 create_table，掃描規則失效"
    missing = sorted(created - set(OWNER))
    assert not missing, f"這些表未登記所屬模組（會漏掃它們的跨模組 JOIN），請補進 OWNER：{missing}"


def test_掃描函式能抓到違規與放行(tmp_path):
    (tmp_path / "booking").mkdir()
    (tmp_path / "reporting").mkdir()
    (tmp_path / "booking" / "repository.py").write_text(
        'A = "SELECT r.id FROM reservation r JOIN venue v ON v.id = r.venue_id"\n'  # 他模組 venue → 違規
        'B = ("SELECT 1 FROM reservation r "\n     "JOIN price_rule p ON p.id = r.id")\n'  # 同模組 → 放行
        'C = "SELECT 1 FROM reservation r, member m WHERE m.id = r.member_id"\n'  # 逗號寫法 → 違規
        'D = "SELECT 1 FROM staff WHERE id = 1"\n'  # 單表 FROM 他模組表（無 JOIN）→ 違規
        'E = "SELECT 1 FROM reservation WHERE id = 1"\n',  # 單表 FROM 自己模組的表 → 放行
        encoding="utf-8",
    )
    (tmp_path / "booking" / "service.py").write_text(
        'X = ("SELECT 1 FROM reservation r "\n     "LEFT JOIN staff s ON s.id = r.id")\n', encoding="utf-8"
    )  # 跨行字串接合後仍要抓到
    (tmp_path / "reporting" / "queries.py").write_text(
        'Q = "SELECT 1 FROM payment p JOIN member m ON m.id = p.member_id"\n', encoding="utf-8"
    )  # reporting 不受限
    assert find_cross_module_joins(tmp_path) == {
        ("booking/repository.py", "venue"),
        ("booking/repository.py", "member"),
        ("booking/repository.py", "staff"),
        ("booking/service.py", "staff"),
    }
