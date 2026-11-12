"""identity 的資料存取。不開交易、不 commit（交易由入口 Service 的 uow 負責）。"""
from sqlalchemy import text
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
