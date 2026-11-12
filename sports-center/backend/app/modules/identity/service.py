"""identity 的入口 Service。"""
from sqlalchemy import Engine

from app.modules.identity import repository
from app.modules.identity.schemas import MemberRegister
from app.platform.auth import hash_password
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.password_policy import validate_password
from app.platform.uow import open_uow


def register_member(engine: Engine, clock: Clock, data: MemberRegister) -> dict:
    """訪客自行註冊。先驗密碼再雜湊（超長密碼不進 argon2）；Email 重複回滾並拋 EMAIL_TAKEN。"""
    try:
        validate_password(data.password)
    except ValueError:
        raise DomainError("WEAK_PASSWORD") from None
    with open_uow(engine, clock) as uow:
        member = repository.insert_member(
            uow.session,
            name=data.name,
            birth_date=data.birth_date,
            phone=data.phone,
            email=data.email,
            password_hash=hash_password(data.password),
        )
        if member is None:
            raise DomainError("EMAIL_TAKEN")
        return member
