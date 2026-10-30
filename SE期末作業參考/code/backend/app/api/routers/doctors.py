# backend/app/api/routers/doctors.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid

from app.db.session import get_db
from app.models.admin import Admin
from app.models.doctor import Doctor
from app.schemas.doctor import DoctorCreate, DoctorUpdate, DoctorPublic
from app.crud import crud_doctor, crud_user
from app.api.dependencies import get_current_active_admin

router = APIRouter()

# Helper function specific to doctor access
def _get_and_verify_doctor_access(db: Session, doctor_id: uuid.UUID, current_admin: Admin) -> Doctor:
    """Fetches a doctor and verifies that the current admin has access."""
    doctor = crud_doctor.get_doctor(db=db, doctor_id=doctor_id)
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    
    if not current_admin.is_system_admin and doctor.specialty != current_admin.department:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="權限不足：您只能存取您所在科別的醫生帳號"
        )
    return doctor

@router.post("/", response_model=DoctorPublic, status_code=status.HTTP_201_CREATED)
def create_doctor_endpoint(
    doctor_in: DoctorCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    if not current_admin.is_system_admin and doctor_in.specialty != current_admin.department:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"權限不足：您只能為您所在的科別 ({current_admin.department}) 建立醫生帳號"
        )
    
    # Check for duplicates before creation
    if crud_user.get_user_by_email(db, email=doctor_in.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    existing_doctor = db.query(Doctor).filter(Doctor.doctor_login_id == doctor_in.doctor_login_id).first()
    if existing_doctor:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Doctor login ID already exists")

    db_doctor = crud_doctor.create_doctor(db=db, doctor_in=doctor_in)
    return db_doctor

@router.get("/", response_model=List[DoctorPublic])
def list_doctors_endpoint(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    department = None
    if not current_admin.is_system_admin:
        department = current_admin.department
    
    doctors = crud_doctor.list_doctors(db=db, specialty=department, skip=skip, limit=limit)
    return doctors

@router.get("/{doctor_id}", response_model=DoctorPublic)
def get_doctor_endpoint(
    doctor_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    doctor = _get_and_verify_doctor_access(db, doctor_id, current_admin)
    return doctor

@router.put("/{doctor_id}", response_model=DoctorPublic)
def update_doctor_endpoint(
    doctor_id: uuid.UUID,
    doctor_in: DoctorUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    _get_and_verify_doctor_access(db, doctor_id, current_admin)
    
    if not current_admin.is_system_admin and doctor_in.specialty and doctor_in.specialty != current_admin.department:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"權限不足：您不能將醫生移轉至其他科別"
        )

    updated_doctor = crud_doctor.update_doctor(db=db, doctor_id=doctor_id, doctor_in=doctor_in)
    if not updated_doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    return updated_doctor

@router.delete("/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_doctor_endpoint(
    doctor_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    _get_and_verify_doctor_access(db, doctor_id, current_admin)
    doctor = crud_doctor.delete_doctor(db=db, doctor_id=doctor_id)
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    return
