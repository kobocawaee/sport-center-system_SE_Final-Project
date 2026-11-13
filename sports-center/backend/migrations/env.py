"""Alembic 環境。連線字串優先取 config.attributes["url"]（測試注入），否則取 Settings。"""
from alembic import context
from sqlalchemy import create_engine, pool

from app.platform.settings import get_settings

config = context.config

# 本專案不使用 autogenerate，約束與 trigger 皆手寫在 migration 中
target_metadata = None


def _url() -> str:
    return config.attributes.get("url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
