"""identity 的入口 Service。"""
from pathlib import Path

from sqlalchemy import Engine

from app.modules.identity import repository
from app.modules.identity.initial_password import generate_initial_password
from app.modules.identity.schemas import ApplicationReview, MemberRegister, MemberStaffUpdate, MemberUpdate
from app.platform.auth import Principal, hash_password, verify_password
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.password_policy import validate_password
from app.platform.permissions import allows
from app.platform.ownership import ensure_self
from app.platform.storage import MEDIA_TYPES, delete_file, resolve_path, save_certificate
from app.platform.uow import open_uow


def register_member(engine: Engine, clock: Clock, principal: Principal | None, data: MemberRegister) -> dict:
    """POST /members 依呼叫者分流。

    - 訪客（principal 為 None）：自行註冊，密碼必填（Story 2.1）。沒送密碼只可能是登入已過期的工作人員
      （註冊頁一定會送密碼），回 UNAUTHENTICATED 讓前端登出並導回登入頁。
    - 具 `register_member` 的工作人員：代註冊，不收密碼，產生隨機初始密碼，回傳時附 `initial_password`（僅此一次）。
    - 已登入的會員、或無 `register_member` 的員工：403。
    Email 重複回滾並拋 EMAIL_TAKEN（資料庫唯一約束，並行安全）。
    """
    if principal is None:
        if data.password is None:
            raise DomainError("UNAUTHENTICATED")
        password, by_staff = data.password, False
        try:
            validate_password(password)
        except ValueError:
            raise DomainError("WEAK_PASSWORD") from None
    elif principal.kind == "staff" and allows(principal, "register_member"):
        if data.password is not None:
            raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "password", "reason": "代註冊不可指定密碼"}]})
        password, by_staff = generate_initial_password(), True
    else:
        raise DomainError("FORBIDDEN")
    password_hash = hash_password(password)  # argon2 很慢，不佔著交易連線
    with open_uow(engine, clock) as uow:
        member = repository.insert_member(
            uow.session,
            name=data.name,
            birth_date=data.birth_date,
            phone=data.phone,
            email=data.email,
            password_hash=password_hash,
        )
        if member is None:
            raise DomainError("EMAIL_TAKEN")
        return {**member, "initial_password": password} if by_staff else member


def search_members(engine: Engine, clock: Clock, q: str) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repository.search_members(uow.session, q)


def update_member(engine: Engine, clock: Clock, member_id: int, data: MemberStaffUpdate) -> dict:
    """工作人員修改姓名、生日、電話。"""
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    with open_uow(engine, clock) as uow:
        member = repository.update_member_profile(uow.session, member_id, changes)
        if member is None:
            raise DomainError("NOT_FOUND")
        return member


def reset_member_password(engine: Engine, clock: Clock, member_id: int) -> str:
    """重設會員密碼：產生新初始密碼；經 `set_password` 同時寫 password_hash 與 password_changed_at，舊登入立即失效。"""
    password = generate_initial_password()
    password_hash = hash_password(password)
    with open_uow(engine, clock) as uow:
        if repository.get_member(uow.session, member_id) is None:
            raise DomainError("NOT_FOUND")
        repository.set_password(uow.session, "member", member_id, password_hash, uow.now)
    return password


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
        return {**member, "latest_application": repository.get_latest_application(uow.session, principal.id)}


def update_me(engine: Engine, clock: Clock, principal: Principal, data: MemberUpdate) -> dict:
    """會員修改自己的電話與 Email。不可改欄位的 422 由 `MemberUpdate` 的 before 驗證器負責；Email 與他人重複回滾並拋 EMAIL_TAKEN。"""
    if data.phone is None and data.email is None:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "phone", "reason": "須提供電話或 Email"}]})
    with open_uow(engine, clock) as uow:
        member = repository.update_member_contact(uow.session, principal.id, phone=data.phone, email=data.email)
        if member is None:
            raise DomainError("EMAIL_TAKEN")
        return {**member, "latest_application": repository.get_latest_application(uow.session, principal.id)}


APPLICABLE_CATEGORIES = frozenset({"senior", "disabled", "local_resident"})
KNOWN_CATEGORIES = APPLICABLE_CATEGORIES | {"general"}


def create_application(
    engine: Engine, clock: Clock, principal: Principal, storage_root: Path, category: str, ext: str, data: bytes
) -> dict:
    """會員申請身分別。呼叫前檔案大小與格式已驗證（見 router）。

    流程：檢查目標身分別 → 寫檔 → 寫資料庫。資料庫寫入失敗（已有 pending、並行衝突、其他例外）一律刪掉剛寫的檔案，不留孤兒檔。
    審核前會員的 `category` 不變。
    """
    if category not in KNOWN_CATEGORIES:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "category", "reason": "身分別不正確"}]})
    saved: str | None = None
    try:
        with open_uow(engine, clock) as uow:
            member = repository.get_member(uow.session, principal.id)
            if member is None:
                raise DomainError("UNAUTHENTICATED")
            if category not in APPLICABLE_CATEGORIES or category == member["category"]:
                raise DomainError("INVALID_TARGET_CATEGORY")
            saved = save_certificate(storage_root, ext, data)
            row = repository.insert_application(uow.session, member_id=principal.id, category=category, document_path=saved)
            if row is None:
                raise DomainError("APPLICATION_PENDING")
            return row
    except BaseException:
        if saved is not None:
            delete_file(storage_root, saved)
        raise


def get_certificate(
    engine: Engine, clock: Clock, principal: Principal, storage_root: Path, application_id: int
) -> tuple[Path, str]:
    """取得證明文件的檔案路徑與 Content-Type。

    權限由 router 的 `review_category` 判斷（員工）；會員只能取自己的，他人的與不存在一律 404。
    """
    with open_uow(engine, clock) as uow:
        app = repository.get_application(uow.session, application_id)
    if app is None:
        raise DomainError("NOT_FOUND")
    if principal.kind == "member":
        ensure_self(principal, app["member_id"])
    path = resolve_path(storage_root, app["document_path"])
    if not path.is_file():
        raise DomainError("NOT_FOUND")
    return path, MEDIA_TYPES.get(path.suffix.lstrip("."), "application/octet-stream")


def list_pending_applications(engine: Engine, clock: Clock) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repository.list_pending_applications(uow.session)


def review_application(
    engine: Engine, clock: Clock, principal: Principal, application_id: int, data: ApplicationReview
) -> dict:
    """工作人員核准或駁回一筆 pending 申請（權限由 router 的 `review_category` 把關）。

    只更新 `status='pending'` 的列：不存在回 NOT_FOUND，已審核（含並行輸家）回 ALREADY_REVIEWED。
    核准時會員 `category` 與申請在同一交易更新；寫入 `reviewer_id`、`reviewed_at`（NFR-8）。
    """
    reason = data.reason
    if data.decision == "reject" and not reason:
        raise DomainError("REASON_REQUIRED")
    status = "approved" if data.decision == "approve" else "rejected"
    with open_uow(engine, clock) as uow:
        row = repository.review_application(
            uow.session,
            application_id,
            status=status,
            reviewer_id=principal.id,
            reviewed_at=uow.now,
            reject_reason=reason if status == "rejected" else None,
        )
        if row is None:
            raise DomainError("ALREADY_REVIEWED" if repository.application_exists(uow.session, application_id) else "NOT_FOUND")
        if status == "approved":
            repository.set_member_category(uow.session, row.pop("member_id"), row["category"])
        else:
            row.pop("member_id")
        return row
