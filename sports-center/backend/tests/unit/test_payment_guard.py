"""Story 3.1 守門：payment 的 INSERT 只在 payments 模組；payments 不 import booking／access／courses。"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

APP = Path(__file__).resolve().parents[2] / "app"
INSERT = re.compile(r"INSERT\s+INTO\s+\\?\"?payment\\?\"?\b", re.IGNORECASE)
FORBIDDEN_IMPORT = re.compile(
    r"^\s*(from|import)\s+app\.modules\.(booking|access|courses)\b", re.MULTILINE
)


def find_insert_violations(root: Path) -> list[str]:
    hits = []
    for p in root.rglob("*.py"):
        rel = p.relative_to(root).as_posix()
        if rel.startswith("modules/payments/"):
            continue
        if INSERT.search(p.read_text(encoding="utf-8")):
            hits.append(rel)
    return hits


def find_import_violations(payments_dir: Path) -> list[str]:
    return [
        p.name for p in payments_dir.rglob("*.py") if FORBIDDEN_IMPORT.search(p.read_text(encoding="utf-8"))
    ]


def test_payment_的_insert_只出現在_payments():
    assert not find_insert_violations(APP)


def test_payments_內確實有_payment_insert():
    hits = [p.name for p in (APP / "modules" / "payments").rglob("*.py") if INSERT.search(p.read_text(encoding="utf-8"))]
    assert hits == ["repository.py"]


def test_payments_不_import_booking_access_courses():
    assert not find_import_violations(APP / "modules" / "payments")


def test_掃描函式能抓到違規(tmp_path):
    (tmp_path / "modules" / "payments").mkdir(parents=True)
    (tmp_path / "modules" / "booking").mkdir(parents=True)
    (tmp_path / "modules" / "payments" / "ok.py").write_text('"INSERT INTO payment (a)"\n', encoding="utf-8")
    (tmp_path / "modules" / "booking" / "bad.py").write_text('"INSERT   INTO\n payment (a)"\n', encoding="utf-8")
    (tmp_path / "modules" / "booking" / "bad2.py").write_text('text("insert into \\"payment\\" (a)")\n', encoding="utf-8")
    assert sorted(find_insert_violations(tmp_path)) == ["modules/booking/bad.py", "modules/booking/bad2.py"]

    (tmp_path / "modules" / "payments" / "imp1.py").write_text("from app.modules.booking.public import x\n", encoding="utf-8")
    (tmp_path / "modules" / "payments" / "imp2.py").write_text("import app.modules.courses\n", encoding="utf-8")
    (tmp_path / "modules" / "payments" / "imp3.py").write_text("    from app.modules.access import y\n", encoding="utf-8")
    assert sorted(find_import_violations(tmp_path / "modules" / "payments")) == ["imp1.py", "imp2.py", "imp3.py"]
