"""資料庫連線工廠。本 Story 只提供 engine 與連線檢查，不建立任何資料表。"""
from sqlalchemy import Engine, create_engine, text


def make_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True)


def check_connection(engine: Engine) -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
