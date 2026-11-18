"""identity 的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def insert_member(
    session: Session, *, name: str, birth_date, phone: str, email: str, password_hash: str
) -> dict | None:
    """新增一般會員。Email 已存在時回 None（由資料庫唯一約束 `uq_member_email` 判定，並行安全）。

    `member_no` 與 `category` 由資料庫預設值產生（sequence、`general`）。
    """
    row = session.execute(
        text(
            "INSERT INTO member (name, birth_date, phone, email, password_hash) "
            "VALUES (:name, :birth_date, :phone, :email, :password_hash) "
            "ON CONFLICT ON CONSTRAINT uq_member_email DO NOTHING "
            "RETURNING id, member_no, name, birth_date, phone, email, category"
        ),
        {"name": name, "birth_date": birth_date, "phone": phone, "email": email, "password_hash": password_hash},
    ).mappings().first()
    return dict(row) if row else None


_PASSWORD_TABLES = {"member": "member", "staff": "staff"}  # 固定白名單，避免把輸入拼進 SQL


def get_password_hash(session: Session, kind: str, ident: int) -> str | None:
    table = _PASSWORD_TABLES[kind]
    return session.execute(
        text(f"SELECT password_hash FROM {table} WHERE id = :id"), {"id": ident}
    ).scalar()


def set_password(session: Session, kind: str, ident: int, password_hash: str, changed_at) -> None:
    """更新密碼並記錄變更時間；早於 `changed_at` 簽發的 token 之後都會失效。"""
    table = _PASSWORD_TABLES[kind]
    session.execute(
        text(f"UPDATE {table} SET password_hash = :h, password_changed_at = :t WHERE id = :id"),
        {"h": password_hash, "t": changed_at, "id": ident},
    )


_MEMBER_COLUMNS = "id, member_no, name, birth_date, phone, email, category"


def get_member(session: Session, member_id: int) -> dict | None:
    row = session.execute(
        text(f"SELECT {_MEMBER_COLUMNS} FROM member WHERE id = :id"), {"id": member_id}
    ).mappings().first()
    return dict(row) if row else None


def lock_member(session: Session, member_id: int) -> bool:
    """鎖定會員列（FOR UPDATE，直到交易結束）；查無回 False。供 R10 每日上限統計前序列化同會員的建立。"""
    return session.execute(
        text("SELECT 1 FROM member WHERE id = :id FOR UPDATE"), {"id": member_id}
    ).first() is not None


def update_member_contact(
    session: Session, member_id: int, *, phone: str | None, email: str | None
) -> dict | None:
    """更新電話與 Email（None 表示不改）。Email 與他人重複時回 None（由 `uq_member_email` 判定，並行安全）。"""
    try:
        with session.begin_nested():  # savepoint：衝突時外層交易仍可用
            row = session.execute(
                text(
                    "UPDATE member SET phone = COALESCE(:phone, phone), email = COALESCE(:email, email) "
                    f"WHERE id = :id RETURNING {_MEMBER_COLUMNS}"
                ),
                {"phone": phone, "email": email, "id": member_id},
            ).mappings().first()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_member_email":
            return None
        raise
    return dict(row) if row else None


def get_member_by_no(session: Session, member_no: str) -> dict | None:
    row = session.execute(
        text(f"SELECT {_MEMBER_COLUMNS} FROM member WHERE member_no = :no"), {"no": member_no}
    ).mappings().first()
    return dict(row) if row else None


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


SEARCH_LIMIT = 20


def search_members(session: Session, q: str) -> list[dict]:
    """會員編號完全比對（不分大小寫）、姓名部分比對（不分大小寫）、電話部分比對（去除 `-` 後；僅當 q 只含數字、`+`、`-`）。

    依 id 排序，最多 `SEARCH_LIMIT` 筆。`q` 已由呼叫端去頭尾空白。
    """
    conditions = ["member_no = upper(:q)", r"name ILIKE :name ESCAPE '\'"]
    params: dict = {"q": q, "name": f"%{_escape_like(q)}%", "limit": SEARCH_LIMIT}
    if all(c in "0123456789+-" for c in q):
        digits = q.replace("-", "")
        if digits:
            conditions.append(r"replace(phone, '-', '') LIKE :phone ESCAPE '\'")
            params["phone"] = f"%{_escape_like(digits)}%"
    rows = session.execute(
        text(f"SELECT {_MEMBER_COLUMNS} FROM member WHERE {' OR '.join(conditions)} ORDER BY id LIMIT :limit"),
        params,
    ).mappings().all()
    return [dict(r) for r in rows]


def update_member_profile(session: Session, member_id: int, changes: dict) -> dict | None:
    """工作人員修改姓名、生日、電話（只接受白名單欄位）。不碰 Email 與密碼。"""
    allowed = {k: v for k, v in changes.items() if k in {"name", "birth_date", "phone"}}
    if not allowed:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    row = session.execute(
        text(f"UPDATE member SET {sets} WHERE id = :id RETURNING {_MEMBER_COLUMNS}"), {**allowed, "id": member_id}
    ).mappings().first()
    return dict(row) if row else None


_APPLICATION_COLUMNS = "id, member_id, category, document_path, status, reject_reason, created_at"


def get_latest_application(session: Session, member_id: int) -> dict | None:
    """會員最近一筆身分別申請（依建立時間，同時間以 id 判定）。"""
    row = session.execute(
        text(
            f"SELECT {_APPLICATION_COLUMNS} FROM category_application "
            "WHERE member_id = :m ORDER BY created_at DESC, id DESC LIMIT 1"
        ),
        {"m": member_id},
    ).mappings().first()
    return dict(row) if row else None


def get_application(session: Session, application_id: int) -> dict | None:
    row = session.execute(
        text(f"SELECT {_APPLICATION_COLUMNS} FROM category_application WHERE id = :id"), {"id": application_id}
    ).mappings().first()
    return dict(row) if row else None


def insert_application(session: Session, *, member_id: int, category: str, document_path: str) -> dict | None:
    """新增 pending 申請。該會員已有 pending 時回 None（由 partial unique `uq_category_application_pending` 判定，並行安全）。"""
    try:
        with session.begin_nested():
            row = session.execute(
                text(
                    "INSERT INTO category_application (member_id, category, document_path) "
                    f"VALUES (:m, :c, :p) RETURNING {_APPLICATION_COLUMNS}"
                ),
                {"m": member_id, "c": category, "p": document_path},
            ).mappings().first()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_category_application_pending":
            return None
        raise
    return dict(row)


def list_pending_applications(session: Session) -> list[dict]:
    """待審申請（含會員編號、姓名、目前身分別），依申請時間由舊到新；同時間以 id 判定。"""
    rows = session.execute(
        text(
            "SELECT a.id, m.member_no, m.name AS member_name, m.category AS member_category, "
            "CASE WHEN lower(a.document_path) LIKE '%.pdf' THEN 'pdf' ELSE 'image' END AS document_type, "
            "a.category, a.created_at "
            "FROM category_application a JOIN member m ON m.id = a.member_id "
            "WHERE a.status = 'pending' ORDER BY a.created_at ASC, a.id ASC"
        )
    ).mappings().all()
    return [dict(r) for r in rows]


def review_application(
    session: Session, application_id: int, *, status: str, reviewer_id: int, reviewed_at, reject_reason: str | None
) -> dict | None:
    """審核一筆 pending 申請。只更新 `status='pending'` 的列：已審核過（或並行時輸給對手）回 None。

    並行安全：兩個交易同時更新同一列時，後者等前者 commit 後重新判斷條件，已非 pending 即影響 0 筆。
    """
    row = session.execute(
        text(
            "UPDATE category_application SET status = :s, reviewer_id = :r, reviewed_at = :t, reject_reason = :why "
            "WHERE id = :id AND status = 'pending' "
            "RETURNING id, member_id, category, status, reject_reason, created_at"
        ),
        {"s": status, "r": reviewer_id, "t": reviewed_at, "why": reject_reason, "id": application_id},
    ).mappings().first()
    return dict(row) if row else None


def application_exists(session: Session, application_id: int) -> bool:
    return session.execute(
        text("SELECT 1 FROM category_application WHERE id = :id"), {"id": application_id}
    ).first() is not None


def set_member_category(session: Session, member_id: int, category: str) -> None:
    session.execute(text("UPDATE member SET category = :c WHERE id = :id"), {"c": category, "id": member_id})


def get_discount_rate(session: Session, category: str, on_date) -> Decimal | None:
    """`on_date` 已生效且生效日最晚的一筆折扣；查無回 None。"""
    return session.execute(
        text(
            "SELECT rate FROM category_discount WHERE category = :c AND effective_date <= :d "
            "ORDER BY effective_date DESC LIMIT 1"
        ),
        {"c": category, "d": on_date},
    ).scalar()


def list_category_discounts(session: Session) -> list[dict]:
    rows = session.execute(
        text("SELECT id, category, rate, effective_date FROM category_discount ORDER BY category, effective_date DESC")
    ).mappings().all()
    return [dict(r) for r in rows]


def upsert_category_discount(session: Session, category: str, rate: Decimal, effective_date) -> dict:
    """同 (category, effective_date) 已有紀錄時覆寫 rate，否則新增；回傳該筆。"""
    row = session.execute(
        text(
            "INSERT INTO category_discount (category, rate, effective_date) VALUES (:c, :r, :d) "
            "ON CONFLICT ON CONSTRAINT uq_category_discount_category_date DO UPDATE SET rate = EXCLUDED.rate "
            "RETURNING id, category, rate, effective_date"
        ),
        {"c": category, "r": rate, "d": effective_date},
    ).mappings().one()
    return dict(row)
