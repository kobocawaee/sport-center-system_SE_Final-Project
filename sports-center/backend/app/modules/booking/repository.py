"""價格規則的資料存取。不開交易、不 commit。"""
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_COLUMNS = "id, venue_id, time_type, price, effective_date, created_at"


def list_price_rules(session: Session, venue_id: int | None, time_type: str | None = None) -> list[dict]:
    where, params = [], {}
    if venue_id is not None:
        where.append("venue_id = :v")
        params["v"] = venue_id
    if time_type is not None:
        where.append("time_type = :t")
        params["t"] = time_type
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    rows = session.execute(
        text(f"SELECT {_COLUMNS} FROM price_rule{clause} ORDER BY venue_id, time_type, effective_date DESC"), params
    ).mappings().all()
    return [dict(r) for r in rows]


def insert_price_rule(session: Session, data: dict, created_at: datetime) -> dict | None:
    """新增；同 (場地, 時段類型, 生效日) 已存在（含並行）回 None。"""
    try:
        with session.begin_nested():  # savepoint：衝突時外層交易仍可用
            row = session.execute(
                text(
                    "INSERT INTO price_rule (venue_id, time_type, price, effective_date, created_at) "
                    f"VALUES (:venue_id, :time_type, :price, :effective_date, :created_at) RETURNING {_COLUMNS}"
                ),
                {**data, "created_at": created_at},
            ).mappings().one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_price_rule_venue_type_date":
            return None
        raise
    return dict(row)
