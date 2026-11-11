"""交易骨架（AD-2）。commit／rollback 只允許出現在本檔。

直接被 Router 或排程呼叫的入口 Service 以 `open_uow` 開交易；
被跨模組呼叫的函式第一參數收 `uow`，不得自行開交易。
"""
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.platform.clock import Clock
from app.platform.notify import Notifier, get_notifier
from app.platform.rule_params import RuleParams


class UnitOfWork:
    def __init__(self, session: Session, now: datetime):
        self.session = session
        self.now = now
        self.rules = RuleParams(session)

    @property
    def notifier(self) -> Notifier:
        # 存取時才讀註冊點，啟動後註冊的實作立即生效
        return get_notifier()


@contextmanager
def open_uow(engine: Engine, clock: Clock) -> Iterator[UnitOfWork]:
    """正常離開 commit；任何例外 rollback 並原樣重拋。`now` 開啟時取一次。"""
    session = Session(engine)
    try:
        yield UnitOfWork(session, clock.now())
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
