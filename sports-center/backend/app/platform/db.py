"""資料庫連線工廠。本 Story 只提供 engine 與連線檢查，不建立任何資料表。"""
from sqlalchemy import Engine, create_engine, text


# 連線池（Story 10.4）：FastAPI 同步端點的執行緒池上限 40，每個請求同時最多佔 1 條連線（不得再用 yield 依賴佔到回應結束），
# 加上排程 job 的餘量，總上限 50；資料庫 max_connections=300，遠低於上限。不得只靠調大連線池當作修正。
POOL_SIZE = 20  # 常駐連線
MAX_OVERFLOW = 30  # 尖峰額外連線


def make_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True, pool_size=POOL_SIZE, max_overflow=MAX_OVERFLOW)


def check_connection(engine: Engine) -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
