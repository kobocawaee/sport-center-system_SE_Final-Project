"""identity 的入口 Service。"""
from sqlalchemy import Engine

from app.modules.identity import repository
from app.modules.identity.schemas import MemberRegister, MemberUpdate
from app.platform.auth import Principal, hash_password, verify_password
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


def change_password(engine: Engine, clock: Clock, principal: Principal, old: str, new: str):
    """會員或員工改自己的密碼。先驗舊密碼，再驗新密碼規則、雜湊；回傳變更時間（供換發 token）。

    任何失敗都回滾，密碼不變。
    """
    with open_uow(engine, clock) as uow:
        current = repository.get_password_hash(uow.session, principal.kind, principal.id)
        if current is None:
            raise DomainError("UNAUTHENTICATED")
        if not verify_password(old, current):
            raise DomainError("WRONG_OLD_PASSWORD")
        try:
            validate_password(new)
        except ValueError:
            raise DomainError("WEAK_PASSWORD") from None
        repository.set_password(uow.session, principal.kind, principal.id, hash_password(new), uow.now)
        return uow.now


def get_me(engine: Engine, clock: Clock, principal: Principal) -> dict:
    """會員讀取自己的資料（以登入身分取得，不接受他人 id）。"""
    with open_uow(engine, clock) as uow:
        member = repository.get_member(uow.session, principal.id)
        if member is None:
            raise DomainError("UNAUTHENTICATED")
        return member


def update_me(engine: Engine, clock: Clock, principal: Principal, data: MemberUpdate) -> dict:
    """會員修改自己的電話與 Email。不可改欄位的 422 由 `MemberUpdate` 的 before 驗證器負責；Email 與他人重複回滾並拋 EMAIL_TAKEN。"""
    if data.phone is None and data.email is None:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "phone", "reason": "須提供電話或 Email"}]})
    with open_uow(engine, clock) as uow:
        member = repository.update_member_contact(uow.session, principal.id, phone=data.phone, email=data.email)
        if member is None:
            raise DomainError("EMAIL_TAKEN")
        return member
