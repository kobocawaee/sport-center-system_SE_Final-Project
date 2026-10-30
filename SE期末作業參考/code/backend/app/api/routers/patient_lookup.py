from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
import uuid
from datetime import date, datetime # Import datetime

from ...db.session import get_db
from ...crud import crud_patient
from ...schemas.patient import PatientPublic
from ...models.doctor import Doctor
from ..dependencies import get_current_doctor_or_admin


router = APIRouter()

@router.get("/search", response_model=dict) # Keep as dict
async def lookup_patient(
    patient_name: Optional[str] = None,
    patient_email: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_doctor_or_admin)
):
    """
    Looks up a patient by name and optional email.
    Only accessible by doctors.
    """
    if patient_name is None and patient_email is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one of patient_name or patient_email must be provided."
        )
    patients = crud_patient.get_patient_by_name_and_email(db, patient_name, patient_email)

    if not patients:
        return {"status": "no_match"}
    elif len(patients) == 1:
        # FastAPI will try to serialize patients[0] (a Patient model object) to JSON
        # If response_model=dict, it might just dump its attributes as a dict
        return {"status": "unique_match", "patient_id": str(patients[0].patient_id)} # Ensure patient_id is string
    else:
        return {"status": "multiple_matches"}