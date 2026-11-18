"""員工帳號管理的請求／回應型別（Story 2.4）。

密碼長度與強度由 `validate_password` 判斷（422 WEAK_PASSWORD）；PATCH 一律不接受密碼。
"""
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, model_validator

from app.modules.identity.schemas import Name, Phone
from app.platform.schemas import TaipeiDatetime
from app.platform.username_policy import normalize_username

Role = Literal["front_desk", "coach", "ops_manager", "sys_admin"]
Status = Literal["active", "disabled"]


def _username(value: object) -> object:
    return normalize_username(value) if isinstance(value, str) else value


Username = Annotated[str, BeforeValidator(_username)]


class StaffCreate(BaseModel):
    name: Name
    role: Role
    phone: Phone
    username: Username
    password: str


class StaffUpdate(BaseModel):
    """只收姓名、電話、角色、狀態；含 `password` 或其他欄位、或全空 → 400。"""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    phone: Phone | None = None
    role: Role | None = None
    status: Status | None = None

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("須提供至少一個欄位")
        if any(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("欄位不可為 null")
        return self


class StaffOut(BaseModel):
    id: int
    name: str
    role: Role
    phone: str
    username: str
    status: Status
    created_at: TaipeiDatetime


class CoachOut(BaseModel):
    """課程維護的教練下拉（Story 8.1）：只回 id 與姓名，不含其他員工個資。"""

    id: int
    name: str
