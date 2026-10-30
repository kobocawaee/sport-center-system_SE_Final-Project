# backend/app/api/routers/patients.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid

from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.patient import PatientCreate, PatientUpdate, PatientPublic
from app.crud import crud_user
from app.api.dependencies import get_current_active_admin

router = APIRouter()

@router.post("/", response_model=PatientPublic, status_code=status.HTTP_201_CREATED)
def create_patient_endpoint(
    patient_in: PatientCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    # Check for duplicates before creation
    if crud_user.get_user_by_email(db, email=patient_in.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    
    # Also check for card number, though this might be better in the CRUD layer
    # For now, let's add it for consistency in error codes
    existing_patient_card = db.query(crud_user.Patient).filter(crud_user.Patient.card_number == patient_in.card_number).first()
    if existing_patient_card:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Card number already registered")

    db_patient = crud_user.create_patient(db=db, patient_in=patient_in)
    return db_patient


@router.get("/", response_model=List[PatientPublic])
def list_patients_endpoint(
    skip: int = 0,
    limit: int = 100,
    name: Optional[str] = Query(None),
    email: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    patients = crud_user.list_patients(db=db, skip=skip, limit=limit, name=name, email=email)
    return patients

@router.get("/{patient_id}", response_model=PatientPublic)
def get_patient_endpoint(
    patient_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    patient = crud_user.get_patient(db=db, patient_id=patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return patient



@router.put("/{patient_id}", response_model=PatientPublic)
def update_patient_endpoint(
    patient_id: uuid.UUID,
    patient_in: PatientUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    patient = crud_user.update_patient(db=db, patient_id=patient_id, patient_in=patient_in)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return patient

@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient_endpoint(
    patient_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    patient = crud_user.delete_patient(db=db, patient_id=patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return
