"""create-admin：建立 sys_admin 員工。只收 uow，不自行 commit。"""
from sqlalchemy import text

from app.cli.errors import CliError
from app.platform.auth import hash_password
from app.platform.password_policy import validate_password
from app.platform.uow import UnitOfWork
from app.platform.username_policy import normalize_username

DEFAULT_PHONE = "0000000000"


def create_admin(uow: UnitOfWork, username: str, name: str, password: str, phone: str = DEFAULT_PHONE) -> int:
    try:
        username = normalize_username(username)  # 與 POST /staff 共用的帳號格式
        validate_password(password)
    except ValueError as e:
        raise CliError(str(e)) from None
    exists = uow.session.execute(
        text("SELECT 1 FROM staff WHERE username = :u"), {"u": username}
    ).first()
    if exists:
        raise CliError(f"帳號已存在：{username}")
    return uow.session.execute(
        text(
            "INSERT INTO staff (name, role, phone, username, password_hash, status) "
            "VALUES (:name, 'sys_admin', :phone, :u, :h, 'active') RETURNING id"
        ),
        {"name": name, "phone": phone, "u": username, "h": hash_password(password)},
    ).scalar_one()
