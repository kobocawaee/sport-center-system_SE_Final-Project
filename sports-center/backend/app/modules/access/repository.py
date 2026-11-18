"""票種的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

_SELECT = (
    "SELECT t.id, t.name, t.venue_id, v.name AS venue_name, t.kind, t.uses, t.valid_days, t.price, t.status, t.created_at "
    "FROM ticket_type t JOIN venue v ON v.id = t.venue_id"
)
_UPDATABLE = {"name", "venue_id", "kind", "uses", "valid_days", "price", "status"}


def list_ticket_types(session: Session, *, status: str | None) -> list[dict]:
    clause, params = "", {}
    if status is not None:
        clause, params = " WHERE t.status = :status", {"status": status}
    rows = session.execute(text(f"{_SELECT}{clause} ORDER BY t.id"), params).mappings().all()
    return [dict(r) for r in rows]


def get_ticket_type(session: Session, ticket_type_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE OF t" if for_update else ""
    row = session.execute(text(f"{_SELECT} WHERE t.id = :id{lock}"), {"id": ticket_type_id}).mappings().first()
    return dict(row) if row else None


def insert_ticket_type(session: Session, data: dict, created_at: datetime) -> int:
    return session.execute(
        text(
            "INSERT INTO ticket_type (name, venue_id, kind, uses, valid_days, price, status, created_at) "
            "VALUES (:name, :venue_id, :kind, :uses, :valid_days, :price, 'active', :created_at) RETURNING id"
        ),
        {**data, "created_at": created_at},
    ).scalar_one()


def update_ticket_type(session: Session, ticket_type_id: int, changes: dict) -> None:
    allowed = {k: v for k, v in changes.items() if k in _UPDATABLE}
    if not allowed:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    session.execute(text(f"UPDATE ticket_type SET {sets} WHERE id = :id"), {**allowed, "id": ticket_type_id})


def insert_member_ticket(
    session: Session,
    *,
    member_id: int,
    ticket_type_id: int,
    venue_id: int,
    kind: str,
    total_uses: int | None,
    remaining_uses: int | None,
    start_date: date,
    end_date: date,
    amount_payable: int,
    created_at: datetime,
) -> int:
    """建立會員票券（status=active）。欄位由呼叫端從鎖住的票種列複製，資料庫 CHECK 為最後防線。"""
    return session.execute(
        text(
            "INSERT INTO member_ticket (member_id, ticket_type_id, venue_id, kind, total_uses, remaining_uses, "
            "start_date, end_date, status, amount_payable, created_at) "
            "VALUES (:member_id, :ticket_type_id, :venue_id, :kind, :total_uses, :remaining_uses, "
            ":start_date, :end_date, 'active', :amount_payable, :created_at) RETURNING id"
        ),
        {
            "member_id": member_id, "ticket_type_id": ticket_type_id, "venue_id": venue_id, "kind": kind,
            "total_uses": total_uses, "remaining_uses": remaining_uses, "start_date": start_date,
            "end_date": end_date, "amount_payable": amount_payable, "created_at": created_at,
        },
    ).scalar_one()


# ---- 查詢會員票券與入場紀錄（Story 5.10） ----

# 退費判斷用的兩個旗標（Story 6.3）：在場中＝有該票未離場的入場紀錄；曾入場＝有任一該票的入場紀錄（含在場中）
_ENTRY_FLAGS = (
    "EXISTS (SELECT 1 FROM entry n WHERE n.member_ticket_id = e.id AND n.exit_at IS NULL) AS in_field, "
    "EXISTS (SELECT 1 FROM entry n WHERE n.member_ticket_id = e.id) AS ever_entered"
)


def get_ticket_refund_state(session: Session, ticket_id: int, today: date) -> dict | None:
    """單張票券的退費判斷資料：有效狀態沿用 `member_ticket_effective(today)`（不另寫條件）＋在場中／曾入場旗標。
    要得到不被並行改變的值，呼叫端須先鎖 member 與該票（鎖完另開一個 statement 才讀，READ COMMITTED 才看得到鎖之後的值）。"""
    row = session.execute(
        text(
            "SELECT e.id, e.member_id, e.kind, e.total_uses, e.remaining_uses, e.end_date, e.amount_payable, "
            f"e.effective_status, t.name AS ticket_name, v.name AS venue_name, {_ENTRY_FLAGS} "
            "FROM member_ticket_effective(:today) e "
            "JOIN ticket_type t ON t.id = e.ticket_type_id JOIN venue v ON v.id = e.venue_id WHERE e.id = :id"
        ),
        {"today": today, "id": ticket_id},
    ).mappings().first()
    return dict(row) if row else None


def list_member_tickets(session: Session, member_id: int, today: date, *, only_active: bool) -> list[dict]:
    """會員票券，狀態沿用 `member_ticket_effective(today)`（不另寫條件）。票種名稱只供顯示，不參與選票。
    排序：有效者在前，依到期日由近到遠、同日 id 遞減；其餘（已過期、次數用完、已退費）在後，依到期日遞減、id 遞減。"""
    where = " AND e.effective_status = 'active'" if only_active else ""
    rows = session.execute(
        text(
            "SELECT e.id, t.name AS ticket_name, e.kind, e.venue_id, v.name AS venue_name, e.total_uses, e.remaining_uses, "
            "e.start_date, e.end_date, e.effective_status, "
            f"{_ENTRY_FLAGS} "
            "FROM member_ticket_effective(:today) e "
            "JOIN ticket_type t ON t.id = e.ticket_type_id JOIN venue v ON v.id = e.venue_id "
            f"WHERE e.member_id = :m{where} "
            "ORDER BY (e.effective_status <> 'active'), "
            "CASE WHEN e.effective_status = 'active' THEN e.end_date END ASC, e.end_date DESC, e.id DESC"
        ),
        {"today": today, "m": member_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def list_member_entries(session: Session, member_id: int, limit: int) -> list[dict]:
    """會員最近的入場紀錄（入場時間遞減，同時間 id 遞減）。"""
    rows = session.execute(
        text(
            "SELECT n.id, n.venue_id, v.name AS venue_name, n.entry_at, n.exit_at FROM entry n JOIN venue v ON v.id = n.venue_id "
            "WHERE n.member_id = :m ORDER BY n.entry_at DESC, n.id DESC LIMIT :limit"
        ),
        {"m": member_id, "limit": limit},
    ).mappings().all()
    return [dict(r) for r in rows]


# ---- 刷卡入場（Story 5.5） ----


def has_open_entry(session: Session, member_id: int, venue_id: int) -> bool:
    return session.execute(
        text("SELECT 1 FROM entry WHERE member_id = :m AND venue_id = :v AND exit_at IS NULL"),
        {"m": member_id, "v": venue_id},
    ).first() is not None


def count_open_entries(session: Session, venue_id: int) -> int:
    """場地目前在場人數＝未離場的 entry 筆數（AD-8：只由此計算，不存欄位、不快取）。"""
    return session.execute(
        text("SELECT COUNT(*) FROM entry WHERE venue_id = :v AND exit_at IS NULL"), {"v": venue_id}
    ).scalar_one()


def lock_member_tickets(session: Session, member_id: int, venue_id: int) -> None:
    """鎖該會員在該場地的非退費票（id 升冪，固定順序避免死結）。鎖完要另開一個 statement 才讀有效狀態，
    讓 READ COMMITTED 下讀到的是鎖之後的值。"""
    session.execute(
        text("SELECT id FROM member_ticket WHERE member_id = :m AND venue_id = :v AND status <> 'refunded' ORDER BY id FOR UPDATE"),
        {"m": member_id, "v": venue_id},
    ).all()


def list_effective_tickets(session: Session, member_id: int, venue_id: int, today: date) -> list[dict]:
    """沿用 `member_ticket_effective(today)`（Story 5.2），不另寫過期／用完條件；不 JOIN ticket_type。
    `last_entry_at` 供「最近失效」判斷。已退費的票不列（視同不存在）。"""
    rows = session.execute(
        text(
            "SELECT e.id, e.kind, e.remaining_uses, e.end_date, e.created_at, e.effective_status, "
            "(SELECT MAX(n.entry_at) FROM entry n WHERE n.member_ticket_id = e.id) AS last_entry_at "
            "FROM member_ticket_effective(:today) e "
            "WHERE e.member_id = :m AND e.venue_id = :v AND e.effective_status <> 'refunded' ORDER BY e.id"
        ),
        {"today": today, "m": member_id, "v": venue_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def deduct_use(session: Session, ticket_id: int) -> int:
    """扣 1 次並回傳剩餘次數（CHECK ≥ 0 為最後防線；呼叫端已鎖列並確認為有效票）。"""
    return session.execute(
        text("UPDATE member_ticket SET remaining_uses = remaining_uses - 1 WHERE id = :id AND remaining_uses > 0 RETURNING remaining_uses"),
        {"id": ticket_id},
    ).scalar_one()


def insert_entry(session: Session, *, member_id: int, member_ticket_id: int, venue_id: int, entry_at: datetime) -> int | None:
    """建立入場紀錄；同會員同場地已有未離場紀錄（partial unique）則回 None。"""
    return session.execute(
        text(
            "INSERT INTO entry (member_id, member_ticket_id, venue_id, entry_at) "
            "VALUES (:m, :t, :v, :at) ON CONFLICT (member_id, venue_id) WHERE exit_at IS NULL DO NOTHING RETURNING id"
        ),
        {"m": member_id, "t": member_ticket_id, "v": venue_id, "at": entry_at},
    ).scalar_one_or_none()


# ---- 刷卡離場（Story 5.7） ----


def lock_open_entry(session: Session, member_id: int, venue_id: int) -> dict | None:
    """鎖該會員在該場地未離場的入場紀錄（partial unique 保證至多一筆）；無則回 None。"""
    row = session.execute(
        text(
            "SELECT id, member_ticket_id, entry_at FROM entry "
            "WHERE member_id = :m AND venue_id = :v AND exit_at IS NULL FOR UPDATE"
        ),
        {"m": member_id, "v": venue_id},
    ).mappings().first()
    return dict(row) if row else None


def lock_ticket(session: Session, ticket_id: int) -> dict:
    """鎖入場時使用的那張票（離場加扣只動這張，不重選票）。"""
    return dict(
        session.execute(
            text("SELECT id, kind, remaining_uses, end_date FROM member_ticket WHERE id = :id FOR UPDATE"),
            {"id": ticket_id},
        ).mappings().one()
    )


def get_member_ticket_owner(session: Session, ticket_id: int) -> int | None:
    """票券的 member_id（不鎖）；查無回 None。"""
    return session.execute(text("SELECT member_id FROM member_ticket WHERE id = :id"), {"id": ticket_id}).scalar()


def lock_member_ticket(session: Session, ticket_id: int) -> int | None:
    """鎖單張票券（FOR UPDATE）；查無回 None。"""
    return session.execute(text("SELECT id FROM member_ticket WHERE id = :id FOR UPDATE"), {"id": ticket_id}).scalar()


def mark_refunded(session: Session, ticket_id: int) -> bool:
    """票券改為 refunded（已是 refunded 也算成功）；查無該票回 False。"""
    return session.execute(text("UPDATE member_ticket SET status = 'refunded' WHERE id = :id"), {"id": ticket_id}).rowcount == 1


def deduct_uses(session: Session, ticket_id: int, n: int) -> int:
    """扣 n 次並回傳剩餘次數（呼叫端已鎖列並保證 0 ≤ n ≤ 剩餘；CHECK ≥ 0 為最後防線）。"""
    return session.execute(
        text("UPDATE member_ticket SET remaining_uses = remaining_uses - :n WHERE id = :id RETURNING remaining_uses"),
        {"n": n, "id": ticket_id},
    ).scalar_one()


def close_entry(session: Session, entry_id: int, exit_at: datetime) -> None:
    session.execute(text("UPDATE entry SET exit_at = :at WHERE id = :id"), {"at": exit_at, "id": entry_id})


# ---- 閉館自動離場（Story 5.8） ----


def list_due_open_entry_ids(session: Session, now: datetime) -> list[int]:
    """未離場且「入場日（台北）的閉館時間 ≤ now」的 entry id（不鎖，只是預篩；真正判斷在 job 的 handle 鎖內重算）。"""
    rows = session.execute(
        text(
            "SELECT e.id FROM entry e JOIN venue v ON v.id = e.venue_id "
            "WHERE e.exit_at IS NULL "
            "AND ((e.entry_at AT TIME ZONE 'Asia/Taipei')::date + v.close_time) AT TIME ZONE 'Asia/Taipei' <= :now "
            "ORDER BY e.id"
        ),
        {"now": now},
    ).all()
    return [r[0] for r in rows]


def peek_entry(session: Session, entry_id: int) -> dict | None:
    """不加鎖讀 entry，只為取得 member_id／venue_id 以便依固定順序上鎖。"""
    row = session.execute(
        text("SELECT id, member_id, venue_id, member_ticket_id, entry_at, exit_at FROM entry WHERE id = :id"),
        {"id": entry_id},
    ).mappings().first()
    return dict(row) if row else None


def lock_open_entry_by_id(session: Session, entry_id: int) -> dict | None:
    """鎖該筆未離場的 entry（SKIP LOCKED：被別人鎖住就略過）；已離場或被鎖回 None（鎖內重查 exit_at IS NULL）。"""
    row = session.execute(
        text(
            "SELECT id, member_ticket_id, entry_at FROM entry "
            "WHERE id = :id AND exit_at IS NULL FOR UPDATE SKIP LOCKED"
        ),
        {"id": entry_id},
    ).mappings().first()
    return dict(row) if row else None
