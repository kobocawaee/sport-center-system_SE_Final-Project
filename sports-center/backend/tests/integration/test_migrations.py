import pytest
from alembic import command
from sqlalchemy import inspect, text

from tests.conftest import alembic_config

pytestmark = pytest.mark.integration


def _has_btree_gist(engine) -> bool:
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1 FROM pg_extension WHERE extname='btree_gist'")).first() is not None


def test_upgrade_downgrade_upgrade_roundtrip(migrated_engine, test_database_url):
    cfg = alembic_config(test_database_url)
    try:
        command.downgrade(cfg, "base")
        # downgrade 後無殘留物件
        assert set(inspect(migrated_engine).get_table_names()) <= {"alembic_version"}
        assert not _has_btree_gist(migrated_engine)
        command.upgrade(cfg, "head")
        assert _has_btree_gist(migrated_engine)
    finally:
        command.upgrade(cfg, "head")  # 無論成敗都回到 head，避免影響其他測試


def test_btree_gist_installed(migrated_engine):
    assert _has_btree_gist(migrated_engine)
