"""AD-2 守門：Router 與 Repository 不得 commit（commit 只在 platform/uow.py）。"""
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

APP = Path(__file__).resolve().parents[2] / "app"
TARGET_NAMES = {"router.py", "repository.py"}
# 以拼接方式寫，避免本檔自己命中；允許 commit 與括號間有空白
NEEDLE = re.compile("commit" + r"\s*\(")


def find_commit_violations(root: Path) -> list[str]:
    hits = []
    for p in root.rglob("*.py"):
        if p.name in TARGET_NAMES and NEEDLE.search(p.read_text(encoding="utf-8")):
            hits.append(str(p.relative_to(root)))
    return hits


def test_router_repository_不含_commit():
    assert not find_commit_violations(APP)


def test_掃描函式確實能抓到_commit(tmp_path):
    (tmp_path / "mod").mkdir()
    (tmp_path / "mod" / "router.py").write_text("session." + "commit()\n", encoding="utf-8")
    (tmp_path / "mod" / "repository.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "mod" / "service.py").write_text("session." + "commit()\n", encoding="utf-8")
    (tmp_path / "mod" / "spaced").mkdir()
    (tmp_path / "mod" / "spaced" / "repository.py").write_text("session." + "commit ()\n", encoding="utf-8")
    assert sorted(find_commit_violations(tmp_path)) == sorted(
        [str(Path("mod") / "router.py"), str(Path("mod") / "spaced" / "repository.py")]
    )
