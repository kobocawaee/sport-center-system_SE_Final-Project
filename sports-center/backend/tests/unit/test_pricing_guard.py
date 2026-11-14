"""Story 4.2 守門：domain/pricing.py 不用 float、不依賴 DB 或時間來源。"""
import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

PRICING = Path(__file__).resolve().parents[2] / "app" / "domain" / "pricing.py"
FORBIDDEN_IMPORT_PREFIXES = ("sqlalchemy", "app.platform.clock", "app.platform.uow", "app.platform.db")


def _tree():
    return ast.parse(PRICING.read_text(encoding="utf-8"))


def test_pricing_程式碼不出現_float():
    nodes = list(ast.walk(_tree()))
    names = [n for n in nodes if isinstance(n, ast.Name) and n.id == "float"]
    consts = [n for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, float)]
    assert not names and not consts


def test_pricing_不_import_DB_或_clock():
    bad = []
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import):
            mods = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            mods = [n.module or ""]
        else:
            continue
        bad += [m for m in mods if m.startswith(FORBIDDEN_IMPORT_PREFIXES)]
    assert not bad
