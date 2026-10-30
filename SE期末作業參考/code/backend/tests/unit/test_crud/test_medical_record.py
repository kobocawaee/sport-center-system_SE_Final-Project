import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.crud import medical_record as crud_medical_record, crud_patient, crud_doctor
from app.schemas.medical_record import MedicalRecordCreate, MedicalRecordUpdate
from app.schemas.patient import PatientCreate
from app.schemas.doctor import DoctorCreate
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.doctor import Doctor

# --- Test Data Generation Helpers ---
def create_test_patient(db: Session) -> Patient:
    patient_in = PatientCreate(
        name="Test Patient",
        phone="0912345678",
        email=f"patient_{uuid.uuid4().hex[:8]}@example.com",
        dob="1990-01-01",
        password="testpassword",
        card_number=f"CARD{uuid.uuid4().hex[:8]}"
    )
    return crud_patient.create_patient(db, patient_in=patient_in)

def create_test_doctor(db: Session, specialty: str = "General") -> Doctor:
    doctor_in = DoctorCreate(
        name="Test Doctor",
        email=f"doctor_{uuid.uuid4().hex[:8]}@example.com",
        specialty=specialty,
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

# This helper is no longer needed as we will call the new function signature directly
# def generate_medical_record_create_data(...)

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_medical_record_prerequisites(db_session: Session):
    patient = create_test_patient(db_session)
    doctor = create_test_doctor(db_session)
    return patient, doctor

# --- Tests for crud_medical_record ---

def test_create_medical_record(db_session: Session, setup_medical_record_prerequisites):
    patient, doctor = setup_medical_record_prerequisites
    
    medical_record_in_schema = MedicalRecordCreate(
        patient_id=patient.patient_id,
        summary="Patient had a fever.",
        prescription="Take medicine."
    )
    
    medical_record = crud_medical_record.create_medical_record(
        db_session, 
        medical_record_in=medical_record_in_schema,
        doctor_id=doctor.doctor_id,
        department=doctor.specialty
    )

    assert medical_record.record_id is not None
    assert str(medical_record.patient_id) == str(patient.patient_id)
    assert str(medical_record.doctor_id) == str(doctor.doctor_id)
    assert medical_record.summary == medical_record_in_schema.summary
    assert medical_record.prescription == medical_record_in_schema.prescription
    assert medical_record.department == doctor.specialty
    assert isinstance(medical_record.created_at, datetime)

    retrieved_medical_record = db_session.query(MedicalRecord).filter(MedicalRecord.record_id == str(medical_record.record_id)).first()
    assert retrieved_medical_record is not None
    assert str(retrieved_medical_record.patient_id) == str(patient.patient_id)

def test_get_medical_record(db_session: Session, setup_medical_record_prerequisites):
    patient, doctor = setup_medical_record_prerequisites
    medical_record_in_schema = MedicalRecordCreate(patient_id=patient.patient_id)
    created_medical_record = crud_medical_record.create_medical_record(
        db_session, medical_record_in=medical_record_in_schema, doctor_id=doctor.doctor_id, department=doctor.specialty
    )

    fetched_medical_record = crud_medical_record.get_medical_record(db_session, record_id=created_medical_record.record_id)
    assert fetched_medical_record is not None
    assert str(fetched_medical_record.record_id) == str(created_medical_record.record_id)

    non_existent_medical_record = crud_medical_record.get_medical_record(db_session, record_id=uuid.uuid4())
    assert non_existent_medical_record is None

def test_get_medical_records_by_doctor(db_session: Session, setup_medical_record_prerequisites):
    patient, doctor = setup_medical_record_prerequisites
    patient2 = create_test_patient(db_session)
    doctor2 = create_test_doctor(db_session)

    # Create records
    crud_medical_record.create_medical_record(db_session, medical_record_in=MedicalRecordCreate(patient_id=patient.patient_id), doctor_id=doctor.doctor_id, department=doctor.specialty)
    crud_medical_record.create_medical_record(db_session, medical_record_in=MedicalRecordCreate(patient_id=patient2.patient_id), doctor_id=doctor.doctor_id, department=doctor.specialty)
    crud_medical_record.create_medical_record(db_session, medical_record_in=MedicalRecordCreate(patient_id=patient.patient_id), doctor_id=doctor2.doctor_id, department=doctor2.specialty)

    records = crud_medical_record.get_medical_records_by_doctor(db_session, doctor_id=doctor.doctor_id)
    assert len(records) == 2
    assert all(str(rec.doctor_id) == str(doctor.doctor_id) for rec, _, _ in records)

    records_filtered = crud_medical_record.get_medical_records_by_doctor(db_session, doctor_id=doctor.doctor_id, patient_id=patient.patient_id)
    assert len(records_filtered) == 1
    assert str(records_filtered[0][0].patient_id) == str(patient.patient_id)

    records_non_existent = crud_medical_record.get_medical_records_by_doctor(db_session, doctor_id=uuid.uuid4())
    assert len(records_non_existent) == 0

def test_get_medical_records_by_patient(db_session: Session, setup_medical_record_prerequisites):
    patient, doctor = setup_medical_record_prerequisites
    doctor2 = create_test_doctor(db_session, specialty="Pediatrics")
    patient2 = create_test_patient(db_session)

    # Create records
    crud_medical_record.create_medical_record(db_session, medical_record_in=MedicalRecordCreate(patient_id=patient.patient_id), doctor_id=doctor.doctor_id, department="General")
    crud_medical_record.create_medical_record(db_session, medical_record_in=MedicalRecordCreate(patient_id=patient.patient_id), doctor_id=doctor2.doctor_id, department="Pediatrics")
    crud_medical_record.create_medical_record(db_session, medical_record_in=MedicalRecordCreate(patient_id=patient2.patient_id), doctor_id=doctor.doctor_id, department="General")

    records = crud_medical_record.get_medical_records_by_patient(db_session, patient_id=patient.patient_id)
    assert len(records) == 2
    assert all(str(rec.patient_id) == str(patient.patient_id) for rec, _, _ in records)

    records_filtered = crud_medical_record.get_medical_records_by_patient(db_session, patient_id=patient.patient_id, department="Pediatrics")
    assert len(records_filtered) == 1
    assert records_filtered[0][0].department == "Pediatrics"

    records_non_existent = crud_medical_record.get_medical_records_by_patient(db_session, patient_id=uuid.uuid4())
    assert len(records_non_existent) == 0

def test_update_medical_record(db_session: Session, setup_medical_record_prerequisites):
    patient, doctor = setup_medical_record_prerequisites
    medical_record_in_schema = MedicalRecordCreate(patient_id=patient.patient_id)
    created_medical_record = crud_medical_record.create_medical_record(
        db_session, medical_record_in=medical_record_in_schema, doctor_id=doctor.doctor_id, department=doctor.specialty
    )

    update_data = MedicalRecordUpdate(summary="Updated summary.", prescription="New prescription.")
    updated_medical_record = crud_medical_record.update_medical_record(
        db_session, db_medical_record=created_medical_record, medical_record=update_data
    )

    assert updated_medical_record is not None
    assert str(updated_medical_record.record_id) == str(created_medical_record.record_id)
    assert updated_medical_record.summary == update_data.summary
    assert updated_medical_record.prescription == update_data.prescription

    retrieved_medical_record = crud_medical_record.get_medical_record(db_session, record_id=created_medical_record.record_id)
    assert retrieved_medical_record.summary == update_data.summary
    assert retrieved_medical_record.prescription == update_data.prescription

    non_existent_update = crud_medical_record.update_medical_record(db_session, db_medical_record=None, medical_record=update_data)
    assert non_existent_update is None

def test_delete_medical_record(db_session: Session, setup_medical_record_prerequisites):
    patient, doctor = setup_medical_record_prerequisites
    medical_record_in_schema = MedicalRecordCreate(patient_id=patient.patient_id)
    created_medical_record = crud_medical_record.create_medical_record(
        db_session, medical_record_in=medical_record_in_schema, doctor_id=doctor.doctor_id, department=doctor.specialty
    )

    deleted_medical_record = crud_medical_record.delete_medical_record(db_session, record_id=created_medical_record.record_id)
    assert deleted_medical_record is not None
    assert str(deleted_medical_record.record_id) == str(created_medical_record.record_id)

    retrieved_medical_record = crud_medical_record.get_medical_record(db_session, record_id=created_medical_record.record_id)
    assert retrieved_medical_record is None

    non_existent_delete = crud_medical_record.delete_medical_record(db_session, record_id=uuid.uuid4())
    assert non_existent_delete is None