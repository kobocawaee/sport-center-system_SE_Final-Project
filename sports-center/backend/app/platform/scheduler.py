"""排程 tick 骨架（AD-5）：單一入口 run_due_jobs(now)，job 依資料狀態與 now 判斷到期，冪等。

- 每個待處理項目各開一個交易：單項例外只回滾該項，tick 繼續。
- 同時只有一個實例執行 tick：以 PostgreSQL advisory lock 保證，取不到鎖就整個略過。
- APScheduler 只負責每 30 秒呼叫一次；測試直接呼叫 run_due_jobs，不需 APScheduler。
"""
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import Engine, Select, text
from sqlalchemy.orm import Session

from app.platform.logging import clock_var

logger = logging.getLogger("app.scheduler")

TICK_INTERVAL_SECONDS = 30
TICK_JOB_ID = "run_due_jobs"
# 任意固定的 64 位元整數，作為 tick 的 advisory lock 鍵
ADVISORY_LOCK_KEY = 0x53504F5254534348  # "SPORTSCH"


@dataclass(frozen=True)
class Job:
    """find_due 只取待處理項目的識別（不持鎖）；handle 在各自的交易內處理單一項目。

    【實作規範（必須遵守）】引擎本身不保證冪等，冪等與並發安全完全落在 handle：
    1. handle 必須用 lock_due_rows 重新鎖定該項目，並在鎖內重新檢查「仍符合到期條件」的資料狀態；
       查不到（已被別人處理或被鎖住）就直接返回，不得依賴 find_due 當時的判斷結果。
    2. 每個填入實作的 job（如 expire_pending_reservations、complete_finished_reservations、
       auto_exit_at_closing）所屬的 Story 必須同時包含：
       - 「鎖內重查」的實作；
       - 對應的並發測試（兩條連線同時處理同一到期項目，每項只被處理一次）與冪等測試
         （連跑兩次，第二次 processed=0 且無副作用）。
       缺少上述任一項，該 Story 不算完成。"""

    name: str
    find_due: Callable[[Session, datetime], list[Any]]
    handle: Callable[[Session, Any, datetime], None]


class JobRegistry:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    def register(self, job: Job) -> None:
        if job.name in self._jobs:
            raise ValueError(f"job 名稱重複：{job.name}")
        self._jobs[job.name] = job

    def replace(self, job: Job) -> None:
        """以同名實作取代既有 job（例如把空殼換成真實 job）；保留原順序，名稱不存在則拋錯。"""
        if job.name not in self._jobs:
            raise ValueError(f"job 不存在：{job.name}")
        self._jobs[job.name] = job

    def jobs(self) -> list[Job]:
        return list(self._jobs.values())


@dataclass
class JobResult:
    name: str
    processed: int = 0
    failed: int = 0


@dataclass
class TickResult:
    now: datetime
    skipped: bool = False
    jobs: list[JobResult] = field(default_factory=list)


def lock_due_rows(stmt: Select) -> Select:
    """為查詢加上 FOR UPDATE SKIP LOCKED：已被別的交易鎖住的列直接略過。"""
    return stmt.with_for_update(skip_locked=True)


def _noop_find_due(session: Session, now: datetime) -> list[Any]:
    return []


def _noop_handle(session: Session, item: Any, now: datetime) -> None:
    return None


# 空殼：之後由 Story 2.x／3.x 以同名 job 填入實作
PLACEHOLDER_JOB_NAMES = (
    "expire_pending_reservations",
    "complete_finished_reservations",
    "auto_exit_at_closing",
)

registry = JobRegistry()
for _name in PLACEHOLDER_JOB_NAMES:
    registry.register(Job(_name, _noop_find_due, _noop_handle))


def run_due_jobs(now: datetime, engine: Engine, job_registry: JobRegistry | None = None) -> TickResult:
    job_registry = job_registry or registry
    result = TickResult(now=now)
    # 專用連線（AUTOCOMMIT）持有 session 層級 advisory lock；連線中斷時 PostgreSQL 會自動釋放
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as lock_conn:
        got = lock_conn.execute(
            text("SELECT pg_try_advisory_lock(:k)"), {"k": ADVISORY_LOCK_KEY}
        ).scalar()
        if not got:
            logger.info("tick 略過：已有其他實例執行中")
            result.skipped = True
            return result
        try:
            for job in job_registry.jobs():
                result.jobs.append(_run_job(job, now, engine))
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": ADVISORY_LOCK_KEY})
    return result


def _run_job(job: Job, now: datetime, engine: Engine) -> JobResult:
    out = JobResult(job.name)
    try:
        with Session(engine) as session:
            items = job.find_due(session, now)
    except Exception:
        logger.exception("job 查詢到期項目失敗", extra={"job": job.name})
        out.failed += 1
        return out
    for item in items:
        try:
            # 離開 begin() 區塊遇例外會回滾；正常離開則提交
            with Session(engine) as session, session.begin():
                job.handle(session, item, now)
            out.processed += 1
        except Exception:
            logger.exception("job 處理單一項目失敗，已回滾", extra={"job": job.name})
            out.failed += 1
    return out


def build_scheduler(app) -> BackgroundScheduler:
    """建立（尚未啟動）排程器並註冊每 30 秒的 tick；是否啟動由 lifespan 決定。"""
    scheduler = BackgroundScheduler(timezone="Asia/Taipei")

    def tick() -> None:
        token = clock_var.set(app.state.clock)
        try:
            result = run_due_jobs(app.state.clock.now(), app.state.engine)
            logger.info("tick 完成", extra={"skipped": result.skipped})
        except Exception:
            logger.exception("tick 執行失敗")
        finally:
            clock_var.reset(token)

    scheduler.add_job(
        tick,
        "interval",
        seconds=TICK_INTERVAL_SECONDS,
        id=TICK_JOB_ID,
        max_instances=1,
        coalesce=True,
    )
    return scheduler
