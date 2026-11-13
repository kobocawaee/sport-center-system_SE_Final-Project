"""CLI 入口：各子命令各自 open_uow。退出碼：成功 0；規則錯誤 1（訊息印到 stderr）。"""
import argparse
import sys

from app.cli.admin import DEFAULT_PHONE, create_admin
from app.cli.errors import CliError
from app.cli.seed import run_seeds
from app.platform.clock import SystemClock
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
    return p


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = settings or Settings()
    try:
        if args.command == "seed-demo" and settings.app_env == "production":
            raise CliError("production 環境拒絕執行 seed-demo；請改用 dev／demo 環境")
        engine = make_engine(settings.database_url)
        try:
            with open_uow(engine, SystemClock()) as uow:
                if args.command == "create-admin":
                    create_admin(uow, args.username, args.name, args.password, args.phone)
                else:
                    run_seeds(uow)
            # 離開 with（commit 成功）後才回報
            print(f"已建立管理員：{args.username}" if args.command == "create-admin" else "示範資料已就緒")
        finally:
            engine.dispose()
    except CliError as e:
        print(f"錯誤：{e}", file=sys.stderr)
        return 1
    return 0
