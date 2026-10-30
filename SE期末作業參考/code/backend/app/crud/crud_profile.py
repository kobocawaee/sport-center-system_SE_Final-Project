from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from typing import Optional, Union, Type
import uuid

from app.core.security import get_password_hash
from app.models.admin import Admin
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.schemas.profile import AdminProfileUpdate, DoctorProfileUpdate, PatientProfileUpdate # Import ProfileUpdate schemas

# A type alias for the user models
UserModel = Union[Admin, Doctor, Patient]

def is_email_taken(db: Session, email: str, user_model: Type[UserModel], user_id_to_exclude: Optional[uuid.UUID] = None) -> bool:
    """
    Check if an email is already taken by a specific user model, excluding a user ID.
    """
    query = db.query(user_model).filter(user_model.email == email)
    if user_id_to_exclude:
        pk_name = f"{user_model.__name__.lower()}_id"
        query = query.filter(getattr(user_model, pk_name) != str(user_id_to_exclude))
    return db.query(query.exists()).scalar()

def _update_user_profile(
    db: Session,
    user_obj: Optional[UserModel],
    update_data: Union[AdminProfileUpdate, DoctorProfileUpdate, PatientProfileUpdate],
    user_model: Type[UserModel]
) -> Optional[UserModel]:
    """
    Generic function to update a user's profile.
    """
    if not user_obj:
        return None

    update_dict = update_data.model_dump(exclude_unset=True)
    
    user_id = getattr(user_obj, f"{user_model.__name__.lower()}_id")
    
    # Check for email conflict
    if "email" in update_dict and update_dict["email"] != user_obj.email:
        # Check against all user types for the same email
        if (is_email_taken(db, update_dict["email"], Admin, user_id if isinstance(user_obj, Admin) else None) or
            is_email_taken(db, update_dict["email"], Doctor, user_id if isinstance(user_obj, Doctor) else None) or
            is_email_taken(db, update_dict["email"], Patient, user_id if isinstance(user_obj, Patient) else None)):
            
            model_name = user_model.__name__.lower()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email already registered by another {model_name}."
            )

    # Handle password update
    if "password" in update_dict and update_dict["password"]:
        update_dict["password_hash"] = get_password_hash(update_dict["password"])
        del update_dict["password"]

    # Apply updates
    for field, value in update_dict.items():
        setattr(user_obj, field, value)

    db.add(user_obj)
    db.commit()
    db.refresh(user_obj)
    return user_obj

def update_admin_profile(db: Session, admin_id: uuid.UUID, admin_in: AdminProfileUpdate) -> Optional[Admin]:
    admin = db.query(Admin).filter(Admin.admin_id == str(admin_id)).first()
    if not admin:
        return None
    return _update_user_profile(db, admin, admin_in, Admin)

def update_doctor_profile(db: Session, doctor_id: uuid.UUID, doctor_in: DoctorProfileUpdate) -> Optional[Doctor]:
    doctor = db.query(Doctor).filter(Doctor.doctor_id == str(doctor_id)).first()
    if not doctor:
        return None
    return _update_user_profile(db, doctor, doctor_in, Doctor)

def update_patient_profile(db: Session, patient_id: uuid.UUID, patient_in: PatientProfileUpdate) -> Optional[Patient]:
    patient = db.query(Patient).filter(Patient.patient_id == str(patient_id)).first()
    if not patient:
        return None
    return _update_user_profile(db, patient, patient_in, Patient)

def get_user_profile_by_id_and_role(db: Session, user_id: uuid.UUID, role: str) -> Optional[UserModel]:
    model_map: dict[str, Type[UserModel]] = {
        "admin": Admin,
        "doctor": Doctor,
        "patient": Patient,
    }
    model = model_map.get(role)
    if not model:
        return None
    
    pk_name = f"{role}_id"
    return db.query(model).filter(getattr(model, pk_name) == str(user_id)).first()