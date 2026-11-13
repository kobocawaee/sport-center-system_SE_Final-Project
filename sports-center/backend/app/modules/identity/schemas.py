"""identity 的請求／回應型別。

密碼刻意不在此限制長度：長度與強度由 `validate_password` 統一判斷，
違規回 422 `WEAK_PASSWORD`（而非 400 `VALIDATION_ERROR`）。
"""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.platform.errors import DomainError
from app.platform.schemas import TaipeiDatetime


def _normalize_email(value: object) -> object:
    """去除前後空白並轉小寫，避免 `A@x.com` 與 `a@x.com` 並存。"""
    return value.strip().lower() if isinstance(value, str) else value


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


Email = Annotated[
    str,
    BeforeValidator(_normalize_email),
    Field(max_length=254, pattern=r"^[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+$"),
]
Name = Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=50, pattern=r"^[^\x00]+$")]
Phone = Annotated[str, BeforeValidator(_strip), Field(min_length=8, max_length=20, pattern=r"^[0-9+\-]+$")]


class MemberRegister(BaseModel):
    name: Name
    birth_date: date
    phone: Phone
    email: Email
    password: str | None = None  # 訪客自註冊必填；工作人員代註冊不可帶（由 Service 檢查）


class MemberOut(BaseModel):
    id: int
    member_no: str
    name: str
    birth_date: date
    phone: str
    email: str
    category: str


class ChangePassword(BaseModel):
    """新密碼長度由 `validate_password` 判斷（422 WEAK_PASSWORD）；舊密碼與登入端點同上限。"""

    old_password: str = Field(max_length=128)
    new_password: str


NOT_EDITABLE_FIELDS = frozenset({"name", "birth_date", "birthday"})


class MemberUpdate(BaseModel):
    """會員自行修改：只有電話與 Email。`name`／`birth_date`／`birthday` 由下方 before 驗證器以 422 `FIELD_NOT_EDITABLE` 擋下，
    其他未知欄位忽略（pydantic 預設）。"""

    phone: Phone | None = None
    email: Email | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_not_editable(cls, data: object) -> object:
        """先於欄位格式驗證：含不可改欄位一律 422，不因其他欄位格式錯而變成 400。"""
        if isinstance(data, dict) and NOT_EDITABLE_FIELDS & set(data):
            raise DomainError("FIELD_NOT_EDITABLE")
        return data


class MemberProvisioned(MemberOut):
    """代註冊的回應：多一個只出現這一次的初始密碼。"""

    initial_password: str


class InitialPassword(BaseModel):
    """重設會員密碼的回應：新初始密碼只出現這一次。"""

    initial_password: str


class MemberStaffUpdate(BaseModel):
    """工作人員修改會員：只收姓名、生日、電話；Email、密碼、身分別等一律 400。"""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    birth_date: date | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("須提供至少一個欄位")
        if any(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("欄位不可為 null")
        return self


class CategoryApplicationOut(BaseModel):
    """身分別申請（不含證明文件路徑）。`reject_reason` 由 Story 2.7 的審核寫入，之前一律為 null。"""

    id: int
    category: str
    status: str
    reject_reason: str | None
    created_at: TaipeiDatetime


class NotificationOut(BaseModel):
    """站內通知：事件類型與事件當下保存的內文（無已讀欄位）。"""

    id: int
    event_type: str
    content: str
    created_at: TaipeiDatetime


class MemberMeOut(MemberOut):
    """會員自己的資料：多帶最近一筆身分別申請（沒申請過為 null）。"""

    latest_application: CategoryApplicationOut | None = None


class PendingApplicationOut(BaseModel):
    """待審清單的一列：會員編號、姓名、目前身分別、申請的身分別、申請時間。"""

    id: int
    member_no: str
    member_name: str
    member_category: str
    document_type: Literal["pdf", "image"]
    category: str
    created_at: TaipeiDatetime


class ApplicationReview(BaseModel):
    """審核決定。駁回須有 `reason`（去頭尾空白後不可為空，由 Service 回 422 REASON_REQUIRED）；核准時忽略。"""

    decision: Literal["approve", "reject"]
    reason: Annotated[str | None, BeforeValidator(_strip), Field(max_length=500, pattern=r"^[^\x00]*$")] = None
