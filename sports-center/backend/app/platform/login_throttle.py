"""登入限速：以 (kind, 正規化帳號) 計連續失敗，達門檻後鎖定一段時間（Story 2.2）。

- 狀態存在 `login_throttle` 表（多 worker 一致、重啟不歸零），時間只經 Clock。
- 先預占計數再驗密碼（原子、並行安全）；鎖定中直接拒絕、不驗密碼、不累計；成功登入清除該列；
  帳號不存在也計，避免洩漏帳號是否存在。
- 預占用獨立短交易寫入，確保登入回 401 時紀錄仍 commit。
- 已知限制：他人可故意輸錯而鎖住別人的帳號；不以 IP 計數（反向代理後無可靠來源 IP）。
"""
import math
from datetime import timedelta

from sqlalchemy import Engine, text

from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.uow import open_uow

MAX_FAILURES = 5
LOCK_MINUTES = 15
_WINDOW = timedelta(minutes=LOCK_MINUTES)


def begin_attempt(engine: Engine, clock: Clock, kind: str, account: str) -> None:
    """驗密碼「之前」先原子地預占一次嘗試。

    鎖定中拋 429 `TOO_MANY_ATTEMPTS`（details 帶剩餘分鐘，無條件進位，並附 Retry-After 秒），不累計、不驗密碼；
    否則失敗計數 +1（距上次失敗逾視窗則重新從 1 開始），達門檻時當場設定 locked_until。

    以 `SELECT … FOR UPDATE` 序列化同一帳號的並行請求：同時湧入的 N 個請求，只有前 MAX_FAILURES 個
    拿得到「可驗密碼」的名額，其餘直接 429。預占的計數在登入成功（`clear`）時刪除，
    所以第 MAX_FAILURES 次驗證失敗仍回 401，之後才回 429。交易在驗密碼前就已 commit，不會拖住 argon2。
    """
    locked_until = None
    with open_uow(engine, clock) as uow:
        now = uow.now
        params = {"k": kind, "a": account}
        uow.session.execute(
            text(
                "INSERT INTO login_throttle (kind, account, failures, last_failure_at, locked_until) "
                "VALUES (:k, :a, 0, :now, NULL) ON CONFLICT ON CONSTRAINT pk_login_throttle DO NOTHING"
            ),
            {**params, "now": now},
        )
        row = uow.session.execute(
            text(
                "SELECT failures, last_failure_at, locked_until FROM login_throttle "
                "WHERE kind = :k AND account = :a FOR UPDATE"
            ),
            params,
        ).one()
        if row.locked_until is not None and row.locked_until > now:
            locked_until = row.locked_until
        else:
            failures = 1 if row.last_failure_at <= now - _WINDOW else row.failures + 1
            uow.session.execute(
                text(
                    "UPDATE login_throttle SET failures = :f, last_failure_at = :now, locked_until = :lock "
                    "WHERE kind = :k AND account = :a"
                ),
                {**params, "f": failures, "now": now, "lock": now + _WINDOW if failures >= MAX_FAILURES else None},
            )
    if locked_until is not None:
        seconds = max(1, math.ceil((locked_until - now).total_seconds()))
        raise DomainError(
            "TOO_MANY_ATTEMPTS",
            {"retry_after_minutes": math.ceil(seconds / 60)},
            headers={"Retry-After": str(seconds)},
        )


def clear(engine: Engine, clock: Clock, kind: str, account: str) -> None:
    """登入成功（或停用員工以正確密碼登入，不算失敗）：清除該帳號預占的計數。"""
    with open_uow(engine, clock) as uow:
        uow.session.execute(
            text("DELETE FROM login_throttle WHERE kind = :k AND account = :a"), {"k": kind, "a": account}
        )
