from sqlalchemy.orm import Session
from typing import Optional, List
import uuid

from ..models.patient import Patient
from ..schemas.patient import PatientCreate, PatientUpdate
from ..core import security # Import security for password hashing


def create_patient(db: Session, patient_in: PatientCreate) -> Patient:
    hashed_password = security.get_password_hash(patient_in.password)
    db_patient = Patient(
        patient_id=uuid.uuid4(),
        card_number=patient_in.card_number,
        name=patient_in.name,
        password_hash=hashed_password,
        dob=patient_in.dob,
        phone=patient_in.phone,
        email=patient_in.email,
        is_verified=False, # Default to False
    )
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    return db_patient

def get_patient(db: Session, patient_id: uuid.UUID) -> Optional[Patient]:
    return db.query(Patient).filter(Patient.patient_id == patient_id).first()

def get_patient_by_email(db: Session, email: str) -> Optional[Patient]:
    return db.query(Patient).filter(Patient.email == email).first()

def get_patient_by_card_number(db: Session, card_number: str) -> Optional[Patient]:
    return db.query(Patient).filter(Patient.card_number == card_number).first()

def get_patient_by_name_and_email(db: Session, patient_name: str, patient_email: Optional[str] = None) -> List[Patient]:
    query = db.query(Patient).filter(Patient.name == patient_name)
    if patient_email:
        query = query.filter(Patient.email == patient_email)
    return query.all()

def list_patients(db: Session, skip: int = 0, limit: int = 100) -> List[Patient]:
    return db.query(Patient).offset(skip).limit(limit).all()

def update_patient(db: Session, patient_id: uuid.UUID, patient_in: PatientUpdate) -> Optional[Patient]:
    db_patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not db_patient:
        return None

    update_data = patient_in.dict(exclude_unset=True)

    if "password" in update_data and update_data["password"]:
        db_patient.password_hash = security.get_password_hash(update_data["password"])
        del update_data["password"]
    
    # Handle dob separately as it's a Date object
    if "dob" in update_data:
        db_patient.dob = update_data["dob"]
        del update_data["dob"]

    for field, value in update_data.items():
        setattr(db_patient, field, value)

    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    return db_patient

def delete_patient(db: Session, patient_id: uuid.UUID) -> Optional[Patient]:
    db_patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not db_patient:
        return None
    db.delete(db_patient)
    db.commit()
    return db_patient