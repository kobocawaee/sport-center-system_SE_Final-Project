"""identity 的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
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
