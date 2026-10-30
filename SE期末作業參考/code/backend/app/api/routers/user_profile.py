from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Union, Optional
from pydantic import ValidationError # Import ValidationError
import logging

from app.db.session import get_db
from app.api.dependencies import get_current_user
from app.schemas.patient import PatientPublic, PatientUpdate
from app.schemas.doctor import DoctorPublic, DoctorUpdate
from app.schemas.admin import AdminPublic, AdminUpdate
from app.schemas.profile import AdminProfileUpdate, DoctorProfileUpdate, PatientProfileUpdate # Import ProfileUpdate schemas
from app.crud import crud_profile # Import the new crud_profile module

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/me", response_model=Union[PatientPublic, DoctorPublic, AdminPublic])
async def read_users_me(
    current_user: dict = Depends(get_current_user),
):
    """
    獲取當前登錄用戶的個人資料。
    """
    user_obj = current_user["user_obj"]
    user_role = current_user["role"]

    # The schemas now have a 'role' field, so we can validate and return directly.
    if user_role == "patient":
        return PatientPublic.model_validate(user_obj)
    elif user_role == "doctor":
        return DoctorPublic.model_validate(user_obj)
    elif user_role == "admin":
        return AdminPublic.model_validate(user_obj)
    else:
        # This case should not be reached if get_current_user is working correctly
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown user role.")

@router.put("/me", response_model=Union[PatientPublic, DoctorPublic, AdminPublic])
async def update_users_me(
    payload: dict, # We still receive a dict to dynamically validate it
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新當前登錄用戶的個人資料。
    """
    logger.debug(f"Received payload: {payload}")
    user_obj = current_user["user_obj"]
    user_role = current_user["role"]

    try:
        if user_role == "patient":
            update_data = PatientProfileUpdate.model_validate(payload)
            updated_user = crud_profile.update_patient_profile(db, patient_id=user_obj.patient_id, patient_in=update_data)
            if not updated_user:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
            return PatientPublic.model_validate(updated_user)
        
        elif user_role == "doctor":
            update_data = DoctorProfileUpdate.model_validate(payload)
            updated_user = crud_profile.update_doctor_profile(db, doctor_id=user_obj.doctor_id, doctor_in=update_data)
            if not updated_user:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")
            return DoctorPublic.model_validate(updated_user)

        elif user_role == "admin":
            update_data = AdminProfileUpdate.model_validate(payload)
            updated_user = crud_profile.update_admin_profile(db, admin_id=user_obj.admin_id, admin_in=update_data)
            if not updated_user:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin not found.")
            return AdminPublic.model_validate(updated_user)
            
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown user role.")

    except ValidationError as e:
        logger.error(f"Payload validation error for {user_role}: {e.errors()}")
        # Convert non-serializable Pydantic errors to a serializable format
        serializable_errors = [
            {"loc": err["loc"], "msg": err["msg"], "type": err["type"]} for err in e.errors()
        ]
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=serializable_errors)
    except HTTPException:
        # Re-raise exceptions from the CRUD layer (like 409 Conflict)
        raise
    except Exception as e:
        logger.error(f"An unexpected error occurred while updating profile: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An internal error occurred.")