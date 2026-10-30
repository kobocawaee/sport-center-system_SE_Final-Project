from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional
from datetime import datetime
import uuid

# Define AdminBase first
class AdminBase(BaseModel):
    account_username: str
    name: str
    email: EmailStr
    department: str
    is_system_admin: Optional[bool] = False # Default to False, can be set to True for System Admins


class AdminCreate(AdminBase): # Now inherits correctly
    password: str = Field(..., min_length=6)
    # is_system_admin is inherited from AdminBase, no need to redefine unless changing default or adding validation


class AdminUpdate(BaseModel): # AdminUpdate usually has all fields as Optional, so direct inheritance from AdminBase might not be ideal
    model_config = ConfigDict(extra="forbid")
    password: Optional[str] = Field(None, min_length=6)
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    department: Optional[str] = None
    is_system_admin: Optional[bool] = None # This is the field we expect to update

# AdminPublic needs admin_id, created_at, etc. which are not in AdminBase
class AdminPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    admin_id: uuid.UUID
    account_username: str
    name: str
    email: EmailStr
    is_system_admin: bool
    department: Optional[str] = None
    created_at: datetime
    role: str = "admin"