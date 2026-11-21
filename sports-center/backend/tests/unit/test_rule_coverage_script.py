"""Story 10.4：backend/tools/rule_coverage.py（規則 × 測試對照表）的行為，以及「真實專案 R1～R16 都有測試」的守門。"""
import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SCRIPTS = Path(__file__).resolve().parents[2] / "tools"  # backend/tools/（容器內為 /srv/backend/tools）
ALL = [f"R{i}" for i in range(1, 17)]


@pytest.fixture(scope="module")
def mod():
    path = SCRIPTS / "rule_coverage.py"
    assert path.exists(), f"找不到 {path}"
    spec = importlib.util.spec_from_file_location("rule_coverage_under_test", path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPTS))
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def isolated(mod, monkeypatch):
    """關掉真實的邊界案例與 NFR 對應，只測掃描與判定本身。"""
    monkeypatch.setattr(mod, "BOUNDARIES", {})
    monkeypatch.setattr(mod, "NFR", [])
    return mod


def _tree(tmp_path, body: str) -> Path:
    tests = tmp_path / "backend" / "tests"
    tests.mkdir(parents=True)
    (tests / "test_sample.py").write_text("import pytest\n" + body, encoding="utf-8")
    return tests


def _run(mod, tests: Path, tmp_path, *extra):
    out = tmp_path / "out" / "rule-coverage.md"
    code = mod.main(["--tests-dir", str(tests), "--output", str(out), *extra])
    return code, out


def _all_rules_body(skip: str | None = None) -> str:
    lines = []
    for r in ALL:
        if r == skip:
            continue
        lines.append(f'@pytest.mark.rule("{r}")\ndef test_{r.lower()}():\n    pass\n')
    return "\n".join(lines)


def test_全部規則都有測試_結束碼0並輸出表格(isolated, tmp_path, capsys):
    code, out = _run(isolated, _tree(tmp_path, _all_rules_body()), tmp_path)
    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "規則覆蓋：16／16" in text
    for r in ALL:
        assert f"| {r} |" in text


def test_某條規則沒有測試_結束碼非0_仍輸出檔案並標示(isolated, tmp_path, capsys):
    code, out = _run(isolated, _tree(tmp_path, _all_rules_body(skip="R10")), tmp_path)
    assert code != 0
    assert "R10" in capsys.readouterr().err
    text = out.read_text(encoding="utf-8")
    assert "| R10 |" in text and "❌ 無測試" in text and "規則覆蓋：15／16" in text


def test_沒有任何標記_全部規則缺_結束碼非0(isolated, tmp_path, capsys):
    code, _ = _run(isolated, _tree(tmp_path, "def test_a():\n    pass\n"), tmp_path)
    assert code != 0
    assert "R1" in capsys.readouterr().err


@pytest.mark.parametrize("mark", ['rule("R17")', 'rule("R0")', 'rule("r1")', "rule()", "rule(5)", 'rule("R1", "R2")', 'rule(id="R1")'])
def test_標記寫錯_不計入覆蓋且指令失敗(isolated, tmp_path, capsys, mark):
    body = _all_rules_body(skip="R1") + f"\n@pytest.mark.{mark}\ndef test_bad():\n    pass\n"
    code, out = _run(isolated, _tree(tmp_path, body), tmp_path)
    assert code != 0
    assert "rule 標記必須是" in capsys.readouterr().err
    assert "規則覆蓋：15／16" in out.read_text(encoding="utf-8")  # 寫錯的不算 R1


def test_模組層級_類別層級_函式層級_疊多個都計入(isolated, tmp_path):
    body = (
        'pytestmark = [pytest.mark.integration, pytest.mark.rule("R1"), pytest.mark.rule("R2")]\n'
        '@pytest.mark.rule("R3")\n@pytest.mark.rule("R4")\ndef test_a():\n    pass\n'
        '@pytest.mark.rule("R5")\nclass TestX:\n    @pytest.mark.rule("R6")\n    def test_m(self):\n        pass\n'
    )
    tests = _tree(tmp_path, body)
    found, problems = isolated.scan(tests)
    by = {t["name"]: t["rules"] for t in found}
    assert problems == []
    assert by["test_a"] == ["R1", "R2", "R3", "R4"]
    assert by["test_m"] == ["R1", "R2", "R5", "R6"]
    assert {t["layer"] for t in found} == {"integration"}


def test_單一pytestmark也能解析(isolated, tmp_path):
    tests = _tree(tmp_path, 'pytestmark = pytest.mark.rule("R8")\ndef test_a():\n    pass\n')
    (found,), problems = isolated.scan(tests)
    assert problems == [] and found["rules"] == ["R8"]


def test_list輸出節點id(isolated, tmp_path, capsys):
    tests = _tree(tmp_path, '@pytest.mark.rule("R8")\ndef test_a():\n    pass\n\ndef test_b():\n    pass\n')
    code, _ = _run(isolated, tests, tmp_path, "--list", "R8")
    assert code == 0
    assert capsys.readouterr().out.split() == ["tests/test_sample.py::test_a"]
    assert _run(isolated, tests, tmp_path, "--list", "R99")[0] == 2


def test_邊界案例引用不存在的測試_失敗_空清單列為缺口但不失敗(mod, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(mod, "NFR", [])
    tests = _tree(tmp_path, _all_rules_body())
    monkeypatch.setattr(mod, "BOUNDARIES", {"R1": [("案例甲", ["test_r1"]), ("案例乙", [])]})
    code, out = _run(mod, tests, tmp_path)
    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "**缺口**" in text and "- R1：案例乙（邊界案例缺測試）" in text and "`test_sample.py::test_r1`" in text

    monkeypatch.setattr(mod, "BOUNDARIES", {"R1": [("案例甲", ["test_r2"])]})  # test_r2 沒標 R1
    code, _ = _run(mod, tests, tmp_path)
    assert code != 0
    assert "test_r2" in capsys.readouterr().err

    monkeypatch.setattr(mod, "BOUNDARIES", {"R1": [("案例甲", ["test_不存在"])]})
    assert _run(mod, tests, tmp_path)[0] != 0


def test_NFR引用的測試檔不存在_失敗_手動項目不要求檔案(mod, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(mod, "BOUNDARIES", {})
    tests = _tree(tmp_path, _all_rules_body())
    monkeypatch.setattr(mod, "NFR", [("NFR-4", "相容性", [], "手動驗收")])
    code, out = _run(mod, tests, tmp_path)
    assert code == 0 and "手動／非 pytest" in out.read_text(encoding="utf-8")

    monkeypatch.setattr(mod, "NFR", [("NFR-5", "權限", ["tests/test_missing.py"], False)])
    code, _ = _run(mod, tests, tmp_path)
    assert code != 0 and "test_missing.py" in capsys.readouterr().err


def test_真實專案_R1到R16都有測試_邊界案例與NFR對應都有效(mod, tmp_path):
    code, out = _run(mod, Path(__file__).resolve().parents[1], tmp_path)
    assert code == 0, out.read_text(encoding="utf-8")[-2000:]
    text = out.read_text(encoding="utf-8")
    assert "規則覆蓋：16／16" in text
    for nfr in ("NFR-1", "NFR-3", "NFR-5", "NFR-7", "NFR-8", "NFR-9", "NFR-10"):
        assert f"| {nfr} |" in text
    assert "| NFR-4 |" in text and "手動" in text
