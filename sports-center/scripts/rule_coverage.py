"""轉呼叫 backend/tools/rule_coverage.py（實作放在 backend/ 底下，容器內的單元測試才讀得到）。

用法同原腳本，在 sports-center/ 執行：python scripts/rule_coverage.py [--list Rn | --run Rn]
"""
import runpy
import sys
from pathlib import Path

target = Path(__file__).resolve().parent.parent / "backend" / "tools" / "rule_coverage.py"
sys.argv[0] = str(target)
runpy.run_path(str(target), run_name="__main__")
