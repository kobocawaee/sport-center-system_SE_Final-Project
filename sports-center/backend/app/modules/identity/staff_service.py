"""員工帳號管理的入口 Service（Story 2.4）。"""
from sqlalchemy import Engine

from app.modules.identity import staff_repository as repo
from app.modules.identity.staff_schemas import StaffCreate, StaffUpdate
from app.platform.auth import hash_password
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.password_policy import validate_password
from app.platform.uow import open_uow


def list_staff(engine: Engine, clock: Clock) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repo.list_staff(uow.session)


def create_staff(engine: Engine, clock: Clock, data: StaffCreate) -> dict:
    """規則同 CLI create-admin：先驗密碼（不合規不進 argon2）、先查帳號是否存在，再以唯一約束兜底。

    argon2 雜湊很慢，不在持有連線的交易內進行：先以短交易查帳號，雜湊完再開交易新增。
    """
    try:
        validate_password(data.password)
    except ValueError:
        raise DomainError("WEAK_PASSWORD") from None
    with open_uow(engine, clock) as uow:
        if repo.username_exists(uow.session, data.username):
            raise DomainError("USERNAME_TAKEN")
    password_hash = hash_password(data.password)
    with open_uow(engine, clock) as uow:
        staff = repo.insert_staff(
            uow.session, name=data.name, role=data.role, phone=data.phone,
            username=data.username, password_hash=password_hash,
        )
        if staff is None:
            raise DomainError("USERNAME_TAKEN")
        return staff


def _is_active_admin(row: dict) -> bool:
    return row["role"] == "sys_admin" and row["status"] == "active"


def update_staff(engine: Engine, clock: Clock, staff_id: int, data: StaffUpdate) -> dict:
    """修改姓名、電話、角色、狀態。

    只要動到角色或狀態，一律先依 id 順序鎖定全部啟用中 sys_admin、再鎖目標（所有請求同一順序，不會互鎖）。
    不能只在「目標目前是 sys_admin」時才鎖：等鎖期間目標可能被他人升為 sys_admin，那時若沒鎖就改，
    會與另一個停用請求一起把啟用中 sys_admin 減到 0。
    """
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    touches_admin_set = "role" in changes or "status" in changes
    with open_uow(engine, clock) as uow:
        s = uow.session
        if repo.get_staff(s, staff_id) is None:
            raise DomainError("NOT_FOUND")
        admins = repo.lock_active_admins(s) if touches_admin_set else []
        target = repo.get_staff(s, staff_id, for_update=True)  # 鎖定後重讀：等鎖期間狀態可能已被他人改掉
        if target is None:
            raise DomainError("NOT_FOUND")
        after = {**target, **changes}
        if _is_active_admin(target) and not _is_active_admin(after):
            # admins 是鎖定當下的快照，可能不含「剛被升格」的目標，所以以「除了目標以外是否還有人」判斷
            if not any(i != target["id"] for i in admins):
                raise DomainError("LAST_ADMIN")
        # 由啟用變停用時撤銷既有 token，之後即使重新啟用，停用前簽發的舊 cookie 也不會復活
        revoke_at = uow.now if changes.get("status") == "disabled" and target["status"] == "active" else None
        return repo.update_staff(s, staff_id, changes, revoke_at)


def list_active_coaches(engine: Engine, clock: Clock) -> list[dict]:
    """啟用中的教練（Story 8.1）。"""
    with open_uow(engine, clock) as uow:
        return repo.list_active_coaches(uow.session)
