"""規則參數維護的入口 Service（Story 9.2）。寫入與 log 同一交易。"""
from decimal import Decimal

from sqlalchemy import Engine

from app.modules.rules import repository as repo
from app.modules.rules.ranges import RANGES, normalize
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.uow import open_uow


def _out(row: dict) -> dict:
    r = RANGES[row["param_key"]]
    return {
        "key": row["param_key"],
        "value": float(Decimal(row["param_value"])),
        "value_type": row["value_type"],
        "description": row["description"],
        "min": float(r.min),
        "max": float(r.max),
        "integer": r.integer,
        "effect": r.effect,
        "updated_at": row["updated_at"],
    }


def list_parameters(engine: Engine, clock: Clock) -> list[dict]:
    with open_uow(engine, clock) as uow:
        # 只列可調參數（資料庫裡不在範圍表的 key 不開放編輯）
        return [_out(r) for r in repo.list_all(uow.session) if r["param_key"] in RANGES]


def update_parameter(engine: Engine, clock: Clock, key: str, raw: float | int, staff_id: int) -> dict:
    if key not in RANGES:
        raise DomainError("NOT_FOUND")
    # 以 repr 轉 Decimal，0.15 不會變成 0.1499999…
    value = Decimal(raw) if isinstance(raw, int) else Decimal(repr(raw))
    normalized = normalize(key, value)
    if normalized is None:
        raise DomainError("RULE_PARAMETER_OUT_OF_RANGE", {"key": key})
    with open_uow(engine, clock) as uow:
        row = repo.lock_one(uow.session, key)
        if row is None:
            raise DomainError("NOT_FOUND")
        old = row["param_value"]
        if Decimal(old) == Decimal(normalized):
            return _out(row)  # 值相同：不更新、不寫 log
        repo.update_value(uow.session, key, normalized, uow.now)
        repo.insert_log(uow.session, key, old, normalized, staff_id, uow.now)
        row = repo.lock_one(uow.session, key)
        return _out(row)
