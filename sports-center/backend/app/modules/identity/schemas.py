"""identity 的請求／回應型別。

密碼刻意不在此限制長度：長度與強度由 `validate_password` 統一判斷，
違規回 422 `WEAK_PASSWORD`（而非 400 `VALIDATION_ERROR`）。
"""
from datetime import date
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from app.platform.errors import DomainError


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
    password: str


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
