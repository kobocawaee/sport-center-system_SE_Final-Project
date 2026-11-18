"""員工帳號的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_COLUMNS = "id, name, role, phone, username, status, created_at"


def list_staff(session: Session) -> list[dict]:
    rows = session.execute(text(f"SELECT {_COLUMNS} FROM staff ORDER BY id")).mappings().all()
    return [dict(r) for r in rows]


def username_exists(session: Session, username: str) -> bool:
    return session.execute(text("SELECT 1 FROM staff WHERE username = :u"), {"u": username}).first() is not None


def insert_staff(
    session: Session, *, name: str, role: str, phone: str, username: str, password_hash: str
) -> dict | None:
    """新增員工。帳號重複時回 None（`uq_staff_username` 兜底並行重複）。"""
    try:
        with session.begin_nested():  # savepoint：衝突時外層交易仍可用
            row = session.execute(
                text(
                    "INSERT INTO staff (name, role, phone, username, password_hash, status) "
                    "VALUES (:name, :role, :phone, :u, :h, 'active') "
                    f"RETURNING {_COLUMNS}"
                ),
                {"name": name, "role": role, "phone": phone, "u": username, "h": password_hash},
            ).mappings().one()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "uq_staff_username":
            return None
        raise
    return dict(row)


def get_staff(session: Session, staff_id: int, *, for_update: bool = False) -> dict | None:
    lock = " FOR UPDATE" if for_update else ""
    row = session.execute(
        text(f"SELECT {_COLUMNS} FROM staff WHERE id = :id{lock}"), {"id": staff_id}
    ).mappings().first()
    return dict(row) if row else None


def lock_active_admins(session: Session) -> list[int]:
    """依 id 順序鎖定全部啟用中的 sys_admin 列（統一順序避免互鎖），回傳其 id。

    READ COMMITTED 下，後到的交易等鎖，放行時會重驗條件，已被前者改掉的列不再出現。
    """
    rows = session.execute(
        text("SELECT id FROM staff WHERE role = 'sys_admin' AND status = 'active' ORDER BY id FOR UPDATE")
    ).scalars().all()
    return list(rows)


def update_staff(session: Session, staff_id: int, changes: dict, revoke_at: datetime | None = None) -> dict | None:
    """更新姓名、電話、角色、狀態（只接受白名單欄位）。

    `revoke_at` 不為 None 時一併寫入 `password_changed_at`（不動 password_hash）：沿用既有的 token 撤銷機制，
    使該時間以前簽發的 token 失效，避免停用後重新啟用時舊 cookie 復活。
    """
    allowed = {k: v for k, v in changes.items() if k in {"name", "phone", "role", "status"}}
    set_parts = [f"{k} = :{k}" for k in allowed]
    params = {**allowed, "id": staff_id}
    if revoke_at is not None:
        set_parts.append("password_changed_at = :revoke_at")
        params["revoke_at"] = revoke_at
    if not set_parts:
        raise ValueError("沒有可更新的欄位")
    sets = ", ".join(set_parts)
    row = session.execute(
        text(f"UPDATE staff SET {sets} WHERE id = :id RETURNING {_COLUMNS}"), params
    ).mappings().first()
    return dict(row) if row else None


def list_active_coaches(session: Session) -> list[dict]:
    """啟用中的教練（id、name），依 id 排序；供課程維護的教練下拉（Story 8.1）。"""
    rows = session.execute(
        text("SELECT id, name FROM staff WHERE role = 'coach' AND status = 'active' ORDER BY id")
    ).mappings().all()
    return [dict(r) for r in rows]
