import logging
from sqlalchemy.orm import Session, joinedload
from typing import Dict, Any, Optional
import uuid

from ..models.medical_record import MedicalRecord
from ..schemas.medical_record import MedicalRecordCreate, MedicalRecordUpdate

logger = logging.getLogger(__name__)

def get_medical_record(db: Session, record_id: uuid.UUID):
    return db.query(MedicalRecord).filter(MedicalRecord.record_id == str(record_id)).first()

from ..models.doctor import Doctor
from ..models.patient import Patient

# ... (other imports)

def get_medical_records_by_doctor(db: Session, doctor_id: uuid.UUID, patient_id: Optional[uuid.UUID] = None, skip: int = 0, limit: int = 100):
    query = db.query(
        MedicalRecord, 
        Doctor.name.label("doctor_name"), 
        Patient.name.label("patient_name")
    ).join(Doctor, MedicalRecord.doctor_id == Doctor.doctor_id)\
     .join(Patient, MedicalRecord.patient_id == Patient.patient_id)\
     .filter(MedicalRecord.doctor_id == str(doctor_id))
    
    if patient_id:
        query = query.filter(MedicalRecord.patient_id == str(patient_id))
    
    return query.order_by(MedicalRecord.created_at.desc()).offset(skip).limit(limit).all()

def get_medical_records_by_patient(db: Session, patient_id: uuid.UUID, department: Optional[str] = None, skip: int = 0, limit: int = 100):
    query = db.query(
        MedicalRecord,
        Doctor.name.label("doctor_name"),
        Patient.name.label("patient_name")
    ).join(Doctor, MedicalRecord.doctor_id == Doctor.doctor_id)\
     .join(Patient, MedicalRecord.patient_id == Patient.patient_id)\
     .filter(MedicalRecord.patient_id == str(patient_id))
    
    if department:
        query = query.filter(MedicalRecord.department == department)
        
    return query.order_by(MedicalRecord.created_at.desc()).offset(skip).limit(limit).all()

def create_medical_record(db: Session, medical_record_in: MedicalRecordCreate, doctor_id: uuid.UUID, department: str) -> MedicalRecord:
    """
    Creates a new medical record in the database.
    """
    logger.info(f"CRUD: Creating medical record for patient {medical_record_in.patient_id}")
    
    # Create a dictionary from the Pydantic model
    record_data = medical_record_in.model_dump()
    
    # Add doctor_id and department, ensuring UUIDs are strings for the model
    record_data['patient_id'] = str(record_data['patient_id'])
    record_data['doctor_id'] = str(doctor_id)
    record_data['department'] = department

    db_medical_record = MedicalRecord(**record_data)
    db.add(db_medical_record)
    db.commit()
    db.refresh(db_medical_record)
    logger.info(f"CRUD: Successfully created medical record with ID: {db_medical_record.record_id}")
    return db_medical_record

def update_medical_record(db: Session, db_medical_record: MedicalRecord, medical_record: MedicalRecordUpdate):
    if db_medical_record is None:
        return None
    
    update_data = medical_record.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_medical_record, key, value)
    db.add(db_medical_record)
    db.commit()
    db.refresh(db_medical_record)
    return db_medical_record

def delete_medical_record(db: Session, record_id: uuid.UUID):
    db_medical_record = db.query(MedicalRecord).filter(MedicalRecord.record_id == str(record_id)).first()
    if db_medical_record:
        db.delete(db_medical_record)
        db.commit()
    return db_medical_record
