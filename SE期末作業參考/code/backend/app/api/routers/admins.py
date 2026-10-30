# backend/app/api/routers/admins.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid

from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.admin import AdminCreate, AdminUpdate, AdminPublic
from app.crud import crud_admin, crud_user
from app.api.dependencies import get_current_active_admin

router = APIRouter()

# Helper function specific to admin access
def _get_and_verify_admin_access(db: Session, target_admin_id: uuid.UUID, current_admin: Admin) -> Admin:
    """Fetches a target admin and verifies that the current admin has access."""
    target_admin = crud_admin.get_admin_by_id(db=db, admin_id=target_admin_id)
    if not target_admin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin not found")
    
    if target_admin.is_system_admin and not current_admin.is_system_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="權限不足：一般管理員不能存取系統管理員帳號")
        
    if not current_admin.is_system_admin and target_admin.department != current_admin.department:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="權限不足：您只能存取您所在科別的管理員帳號")

    return target_admin

@router.post("/", response_model=AdminPublic, status_code=status.HTTP_201_CREATED)
def create_admin_endpoint(
    admin_in: AdminCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    if not current_admin.is_system_admin:
        if admin_in.is_system_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="權限不足：您不能建立系統管理員帳號")
        if admin_in.department != current_admin.department:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"權限不足：您只能建立您所在科別 ({current_admin.department}) 的管理員帳號")

    # Check for duplicates before creation
    if crud_user.get_user_by_email(db, email=admin_in.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    existing_admin = crud_admin.get_admin_by_username(db, username=admin_in.account_username)
    if existing_admin:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Account username already exists")

    db_admin = crud_admin.create_admin(db=db, admin_in=admin_in)
    return db_admin

@router.get("/", response_model=List[AdminPublic])
def list_admins_endpoint(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    if current_admin.is_system_admin:
        admins = crud_admin.list_admins(db=db, skip=skip, limit=limit)
    else:
        admins = crud_admin.list_admins(
            db=db, 
            department=current_admin.department, 
            is_system_admin=False, 
            skip=skip, 
            limit=limit
        )
    return admins

@router.get("/{admin_id}", response_model=AdminPublic)
def get_admin_endpoint(
    admin_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    target_admin = _get_and_verify_admin_access(db, admin_id, current_admin)
    return target_admin

@router.put("/{admin_id}", response_model=AdminPublic)
def update_admin_endpoint(
    admin_id: uuid.UUID,
    admin_in: AdminUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    target_admin = _get_and_verify_admin_access(db, admin_id, current_admin)
    if not current_admin.is_system_admin and admin_in.is_system_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="權限不足：您不能將其他使用者設為系統管理員")

    admin = crud_admin.update_admin(db=db, admin_id=admin_id, admin_in=admin_in)
    if not admin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin not found")
    return admin

@router.delete("/{admin_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_endpoint(
    admin_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    admin_to_delete = _get_and_verify_admin_access(db, admin_id, current_admin)
    if str(current_admin.admin_id) == str(admin_to_delete.admin_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您不能刪除自己的帳號")
    crud_admin.delete_admin(db=db, admin_id=admin_id)
    return
