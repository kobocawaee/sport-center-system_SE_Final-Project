"""CLI 入口：各子命令各自 open_uow。退出碼：成功 0；規則錯誤 1（訊息印到 stderr）。"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime

from app.cli.admin import DEFAULT_PHONE, create_admin
from app.cli.errors import CliError
from app.cli.flow_c import seed_flow_c
from app.cli.gym import seed_full_gym
from app.cli.seed import run_seeds
from app.platform.clock import Clock, FixedClock, SystemClock
from app.platform.db import make_engine
from app.platform.settings import Settings
from app.platform.uow import open_uow


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("create-admin", help="建立 sys_admin 員工")
    a.add_argument("--username", required=True)
    a.add_argument("--name", required=True)
    a.add_argument("--password", required=True)
    a.add_argument("--phone", default=DEFAULT_PHONE)
    sub.add_parser("seed-demo", help="植入示範資料（冪等；production 拒絕）")
    g = sub.add_parser(
        "seed-full-gym", help="依目前 dev 時鐘把健身房在場人數補到 59 人（展示專用；冪等；production 拒絕）"
    )
    g.add_argument("--api-url", default=DEFAULT_API_URL, help="讀取 dev 時鐘的 api 位址")
    f = sub.add_parser(
        "seed-flow-c", help="依目前 dev 時鐘建立流程 C 的展示資料（須在 2026-11-05；展示專用；冪等；production 拒絕）"
    )
    f.add_argument("--api-url", default=DEFAULT_API_URL, help="讀取 dev 時鐘的 api 位址")
    return p


DEFAULT_API_URL = "http://localhost:8000"


def _api_clock(api_url: str) -> Clock:
    """讀 api 目前的 dev 時鐘（它存在 api 行程的記憶體，CLI 只能經 HTTP 取得）。

    api 回 404（dev 工具未啟用）時，應用程式用的就是真實時間，退回系統時間；連不上則報錯，不默默改用系統時間。
    """
    try:
        with urllib.request.urlopen(f"{api_url.rstrip('/')}/api/dev/clock", timeout=5) as res:
            return FixedClock(datetime.fromisoformat(json.load(res)["now"]))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return SystemClock()
        raise CliError(f"讀取 api 時鐘失敗（HTTP {e.code}）") from e
    except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
        raise CliError(f"連不上 api（{api_url}），無法取得 dev 時鐘；請先啟動 api 容器，或以 --api-url 指定位址") from e


def main(argv: list[str] | None = None, settings: Settings | None = None, clock: Clock | None = None) -> int:
    """`clock` 僅供測試注入（seed-full-gym、seed-flow-c 的時間來源）；省略則讀 api 的 dev 時鐘。"""
    args = _parser().parse_args(argv)
    settings = settings or Settings()
    try:
        if args.command in ("seed-demo", "seed-full-gym", "seed-flow-c") and settings.app_env == "production":
            raise CliError(f"production 環境拒絕執行 {args.command}；請改用 dev／demo 環境")
        use_clock: Clock = SystemClock()
        if args.command in ("seed-full-gym", "seed-flow-c"):
            use_clock = clock or _api_clock(args.api_url)
        engine = make_engine(settings.database_url)
        try:
            message = ""
            with open_uow(engine, use_clock) as uow:
                if args.command == "create-admin":
                    create_admin(uow, args.username, args.name, args.password, args.phone)
                    message = f"已建立管理員：{args.username}"
                elif args.command == "seed-full-gym":
                    message = seed_full_gym(uow)
                elif args.command == "seed-flow-c":
                    message = seed_flow_c(uow)
                else:
                    run_seeds(uow)
                    message = "示範資料已就緒"
            # 離開 with（commit 成功）後才回報
            print(message)
        finally:
            engine.dispose()
    except CliError as e:
        print(f"錯誤：{e}", file=sys.stderr)
        return 1
    return 0
