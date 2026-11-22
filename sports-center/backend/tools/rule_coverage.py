"""R1～R16 規則覆蓋對照表（Story 10.4）。

掃描 backend/tests/ 下 @pytest.mark.rule("Rn") 標記（只用標準庫的 ast，不 import 測試、不連資料庫），
輸出 docs/test/rule-coverage.md；R1～R16 任一條沒有測試、標記寫錯、或邊界案例引用了不存在／沒標記的測試，
指令以非 0 結束碼失敗（檔案仍會寫出，方便看缺哪裡）。

用法（在 sports-center/ 資料夾）：
    python scripts/rule_coverage.py                 # （scripts/ 只是轉呼叫 backend/tools/rule_coverage.py）產生 docs/test/rule-coverage.md
    python scripts/rule_coverage.py --list R8       # 印出 R8 的測試節點 id（相對於 backend/）
    python scripts/rule_coverage.py --run R8        # 在 api 容器內只跑 R8 的測試（pytest 的 -m 無法依 rule("R8") 的參數篩選）
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rule_boundaries import BOUNDARIES, NFR, RULES  # noqa: E402

REPO = Path(__file__).resolve().parents[2]  # backend/tools/ → 專案根（容器內為 /srv，沒有 docs/）
RULE_ID = re.compile(r"^R(?:[1-9]|1[0-6])$")
LAYERS = ("unit", "integration", "concurrency", "e2e")


def _mark_name(node: ast.AST) -> str | None:
    """pytest.mark.<name> 或 pytest.mark.<name>(...) → <name>"""
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute):
        inner = node.value
        if inner.attr == "mark" and isinstance(inner.value, ast.Name) and inner.value.id == "pytest":
            return node.attr
    return None


def _collect(exprs: list[ast.AST], rules: list[str], layers: list[str], problems: list[str], where: str) -> None:
    for e in exprs:
        if isinstance(e, (ast.List, ast.Tuple)):
            _collect(list(e.elts), rules, layers, problems, where)
            continue
        name = _mark_name(e)
        if name in LAYERS:
            layers.append(name)
        elif name == "rule":
            args = e.args if isinstance(e, ast.Call) else []
            if len(args) == 1 and not e.keywords and isinstance(args[0], ast.Constant) and isinstance(args[0].value, str) \
                    and RULE_ID.match(args[0].value):
                rules.append(args[0].value)
            else:
                problems.append(f"{where}：rule 標記必須是 rule(\"R1\"～\"R16\") 單一字串")


def scan(tests_dir: Path) -> tuple[list[dict], list[str]]:
    """回傳 (測試清單, 標記錯誤)。每筆：{file, name, layer, rules}"""
    tests: list[dict] = []
    problems: list[str] = []
    for path in sorted(tests_dir.rglob("test_*.py")):
        rel = path.relative_to(tests_dir.parent).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        mod_rules: list[str] = []
        mod_layers: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
                _collect([node.value], mod_rules, mod_layers, problems, rel)

        def visit(funcs: list[ast.AST], inherited_rules: list[str], inherited_layers: list[str]) -> None:
            for fn in funcs:
                if isinstance(fn, ast.ClassDef) and fn.name.startswith("Test"):
                    c_rules, c_layers = list(inherited_rules), list(inherited_layers)
                    _collect(list(fn.decorator_list), c_rules, c_layers, problems, f"{rel}::{fn.name}")
                    visit(list(fn.body), c_rules, c_layers)
                elif isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test"):
                    rules, layers = list(inherited_rules), list(inherited_layers)
                    _collect(list(fn.decorator_list), rules, layers, problems, f"{rel}::{fn.name}")
                    tests.append({"file": rel, "name": fn.name, "layer": (layers or ["?"])[0], "rules": sorted(set(rules))})

        visit(list(tree.body), mod_rules, mod_layers)
    return tests, problems


def build(tests: list[dict], backend_dir: Path) -> dict:
    by_rule: dict[str, list[dict]] = defaultdict(list)
    for t in tests:
        for r in t["rules"]:
            by_rule[r].append(t)
    empty = [r for r in RULES if not by_rule.get(r)]
    stale: list[str] = []
    gaps: list[tuple[str, str]] = []
    resolved: dict[str, list[tuple[str, list[dict]]]] = {}
    for rule, items in BOUNDARIES.items():
        resolved[rule] = []
        for case, names in items:
            found: list[dict] = []
            for n in names:
                hits = [t for t in by_rule.get(rule, []) if t["name"] == n]
                if not hits:
                    stale.append(f"{rule}「{case}」引用的測試 {n} 不存在，或沒有標 rule(\"{rule}\")")
                found.extend(hits)
            if not names:
                gaps.append((rule, case))
            resolved[rule].append((case, found))
    missing_nfr = [f"{nid} 引用的測試檔 {f} 不存在" for nid, _, files, _ in NFR for f in files if not (backend_dir / f).exists()]
    return {"by_rule": by_rule, "empty": empty, "stale": stale, "gaps": gaps, "resolved": resolved, "missing_nfr": missing_nfr}


def _short(t: dict) -> str:
    return f"`{Path(t['file']).name}::{t['name']}`"


def render(tests: list[dict], info: dict) -> str:
    by_rule = info["by_rule"]
    out = [
        "# R1～R16 規則覆蓋對照表",
        "",
        "> 本檔由 `python scripts/rule_coverage.py` 產生，請勿手改；要調整請改測試的 `@pytest.mark.rule(\"Rn\")` 標記，"
        "或 `backend/tools/rule_boundaries.py` 的邊界案例／NFR 對應，再重新執行。",
        "> 規則編號與內容以 epics.md／(b) 商業規則表為準；一個測試可標多條規則；「測試數」以測試函式計，參數化測試只算 1 個。",
        "",
        "## 1. 摘要",
        "",
        "| 規則 | 名稱 | (b)「測試方式」 | 測試數 | 單元 | 整合 | 並行 | 狀態 |",
        "|---|---|---|---:|---:|---:|---:|---|",
    ]
    for r, (name, how) in RULES.items():
        ts = by_rule.get(r, [])
        n = lambda layer: sum(1 for t in ts if t["layer"] == layer)  # noqa: E731
        out.append(f"| {r} | {name} | {how} | {len(ts)} | {n('unit')} | {n('integration')} | {n('concurrency')} | {'✅' if ts else '❌ 無測試'} |")
    covered = sum(1 for r in RULES if by_rule.get(r))
    out += ["", f"規則覆蓋：{covered}／{len(RULES)}；標記過的測試共 {sum(1 for t in tests if t['rules'])} 個（全部測試 {len(tests)} 個，其餘為非規則測試）。", ""]

    out += ["## 2. 邊界案例核對（(b)「測試方式」欄）", "",
            "| 規則 | 邊界案例 | 對應測試 |", "|---|---|---|"]
    for rule, cases in info["resolved"].items():
        for case, found in cases:
            cell = "、".join(_short(t) for t in found) if found else "**缺口**"
            out.append(f"| {rule} | {case} | {cell} |")
    out.append("")

    out += ["## 3. 各規則測試清單", ""]
    for r, (name, _) in RULES.items():
        ts = by_rule.get(r, [])
        out.append(f"### {r} {name}（{len(ts)}）")
        out.append("")
        if not ts:
            out += ["**沒有測試。**", ""]
            continue
        for t in sorted(ts, key=lambda x: (x["file"], x["name"])):
            others = [x for x in t["rules"] if x != r]
            tag = f"（另標 {'、'.join(others)}）" if others else ""
            out.append(f"- [{t['layer']}] `{t['file']}::{t['name']}`{tag}")
        out.append("")

    out += ["## 4. NFR 對應", "", "| NFR | 內容 | 對應測試檔 |", "|---|---|---|"]
    for nid, desc, files, manual in NFR:
        cell = "、".join(f"`{f}`" for f in files) if files else ""
        if manual:
            cell = (cell + "；" if cell else "") + f"**手動／非 pytest**：{manual}"
        out.append(f"| {nid} | {desc} | {cell} |")
    out.append("")

    out += ["## 5. 缺口", ""]
    problems = info["gaps"] or info["empty"] or info["stale"] or info["missing_nfr"]
    if info["empty"]:
        out += [f"- 沒有任何測試的規則：{'、'.join(info['empty'])}"]
    out += [f"- {r}：{c}（邊界案例缺測試）" for r, c in info["gaps"]]
    out += [f"- {s}" for s in info["stale"] + info["missing_nfr"]]
    if not problems:
        out.append("目前沒有缺口：R1～R16 皆有測試，(b) 列出的邊界案例皆有對應測試。")
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tests-dir", type=Path, default=REPO / "backend" / "tests")
    ap.add_argument("--output", type=Path, default=REPO / "docs" / "test" / "rule-coverage.md")
    ap.add_argument("--list", metavar="Rn", help="只印出某規則的測試節點 id（相對於 backend/）")
    ap.add_argument("--run", metavar="Rn", help="在 api 容器內只跑某規則的測試（docker compose exec api pytest -q <節點 id>）")
    for stream in (sys.stdout, sys.stderr):  # Windows 主控台預設不是 UTF-8，測試名稱含中文
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = ap.parse_args(argv)

    tests, problems = scan(args.tests_dir)
    chosen = args.list or args.run
    if chosen:
        if not RULE_ID.match(chosen):
            print(f"不認得的規則編號：{chosen}", file=sys.stderr)
            return 2
        ids = [f"{t['file']}::{t['name']}" for t in tests if chosen in t["rules"]]
        if args.list:
            print(chr(10).join(ids))
            return 0
        if not ids:
            print(f"{chosen} 沒有測試", file=sys.stderr)
            return 1
        # 以參數清單呼叫，不經 shell，中文測試名稱不會被主控台編碼弄壞
        return subprocess.call(["docker", "compose", "exec", "-T", "api", "pytest", "-q", *ids], cwd=REPO)

    info = build(tests, args.tests_dir.parent)
    text = render(tests, info)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)

    errors = list(problems)
    if info["empty"]:
        errors.append(f"以下規則沒有任何測試：{'、'.join(info['empty'])}")
    errors += info["stale"] + info["missing_nfr"]
    if errors:
        print("規則覆蓋檢查失敗：", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    gaps = info["gaps"]
    print(f"R1～R16 皆有測試（{sum(1 for t in tests if t['rules'])} 個標記測試）；邊界案例缺口 {len(gaps)} 項；已輸出 {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
