import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.crud import crud_profile, crud_admin, crud_doctor, crud_patient
from app.schemas.profile import (
    AdminProfileUpdate,
    DoctorProfileUpdate,
    PatientProfileUpdate,
)
from app.schemas.admin import AdminCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.patient import PatientCreate
from app.models import Admin, Doctor, Patient
from app.core import security
from fastapi import HTTPException, status

# --- Test Data Generation Helpers ---
def create_test_admin(db: Session, email_suffix: str = "") -> Admin:
    admin_in = AdminCreate(
        name="Test Admin",
        email=f"admin_{uuid.uuid4().hex[:8]}{email_suffix}@example.com",
        account_username=f"admin_user_{uuid.uuid4().hex[:8]}",
        password="testpassword",
        department="General"
    )
    return crud_admin.create_admin(db, admin_in=admin_in)

def create_test_doctor(db: Session, email_suffix: str = "") -> Doctor:
    doctor_in = DoctorCreate(
        name="Test Doctor",
        email=f"doctor_{uuid.uuid4().hex[:8]}{email_suffix}@example.com",
        specialty="General",
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

def create_test_patient(db: Session, email_suffix: str = "") -> Patient:
    patient_in = PatientCreate(
        name="Test Patient",
        password="testpassword",
        dob=date(1990, 1, 1),
        phone="0912345678",
        email=f"patient_{uuid.uuid4().hex[:8]}{email_suffix}@example.com",
        card_number=f"CARD{uuid.uuid4().hex[:8]}"
    )
    return crud_patient.create_patient(db, patient_in=patient_in)

# --- Tests for crud_profile ---

def test_get_user_profile_by_id_and_role_admin(db_session: Session):
    admin = create_test_admin(db_session)
    fetched_user = crud_profile.get_user_profile_by_id_and_role(db_session, admin.admin_id, "admin")
    assert fetched_user is not None
    assert str(fetched_user.admin_id) == str(admin.admin_id)
    assert isinstance(fetched_user, Admin)

def test_get_user_profile_by_id_and_role_doctor(db_session: Session):
    doctor = create_test_doctor(db_session)
    fetched_user = crud_profile.get_user_profile_by_id_and_role(db_session, doctor.doctor_id, "doctor")
    assert fetched_user is not None
    assert str(fetched_user.doctor_id) == str(doctor.doctor_id)
    assert isinstance(fetched_user, Doctor)

def test_get_user_profile_by_id_and_role_patient(db_session: Session):
    patient = create_test_patient(db_session)
    fetched_user = crud_profile.get_user_profile_by_id_and_role(db_session, patient.patient_id, "patient")
    assert fetched_user is not None
    assert str(fetched_user.patient_id) == str(patient.patient_id)
    assert isinstance(fetched_user, Patient)

def test_get_user_profile_by_id_and_role_not_found(db_session: Session):
    fetched_user = crud_profile.get_user_profile_by_id_and_role(db_session, str(uuid.uuid4()), "admin")
    assert fetched_user is None

def test_get_user_profile_by_id_and_role_unknown_role(db_session: Session):
    fetched_user = crud_profile.get_user_profile_by_id_and_role(db_session, str(uuid.uuid4()), "unknown")
    assert fetched_user is None

def test_update_admin_profile_success(db_session: Session):
    admin = create_test_admin(db_session)
    update_data = AdminProfileUpdate(name="Updated Admin", email="updated.admin@example.com", password="new_password")
    
    updated_admin = crud_profile.update_admin_profile(db_session, admin.admin_id, update_data)
    assert updated_admin is not None
    assert updated_admin.name == update_data.name
    assert updated_admin.email == update_data.email
    assert security.verify_password(update_data.password, updated_admin.password_hash)

    retrieved_admin = db_session.query(Admin).filter(Admin.admin_id == str(admin.admin_id)).first()
    assert retrieved_admin.name == update_data.name
    assert retrieved_admin.email == update_data.email

def test_update_admin_profile_not_found(db_session: Session):
    update_data = AdminProfileUpdate(name="Non Existent")
    updated_admin = crud_profile.update_admin_profile(db_session, str(uuid.uuid4()), update_data)
    assert updated_admin is None

def test_update_admin_profile_duplicate_email(db_session: Session):
    admin1 = create_test_admin(db_session, email_suffix="1")
    admin2 = create_test_admin(db_session, email_suffix="2")
    
    update_data = AdminProfileUpdate(email=admin1.email)
    with pytest.raises(HTTPException) as excinfo:
        crud_profile.update_admin_profile(db_session, admin2.admin_id, update_data)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "Email already registered by another admin." in excinfo.value.detail

def test_update_doctor_profile_success(db_session: Session):
    doctor = create_test_doctor(db_session)
    update_data = DoctorProfileUpdate(name="Updated Doctor", password="new_password")
    
    updated_doctor = crud_profile.update_doctor_profile(db_session, doctor.doctor_id, update_data)
    assert updated_doctor is not None
    assert updated_doctor.name == update_data.name
    assert security.verify_password(update_data.password, updated_doctor.password_hash)

    retrieved_doctor = db_session.query(Doctor).filter(Doctor.doctor_id == str(doctor.doctor_id)).first()
    assert retrieved_doctor.name == update_data.name
    assert retrieved_doctor.specialty == doctor.specialty

def test_update_doctor_profile_not_found(db_session: Session):
    update_data = DoctorProfileUpdate(name="Non Existent")
    updated_doctor = crud_profile.update_doctor_profile(db_session, str(uuid.uuid4()), update_data)
    assert updated_doctor is None

def test_update_doctor_profile_duplicate_email(db_session: Session):
    doctor1 = create_test_doctor(db_session, email_suffix="1")
    doctor2 = create_test_doctor(db_session, email_suffix="2")
    
    update_data = DoctorProfileUpdate(email=doctor1.email)
    with pytest.raises(HTTPException) as excinfo:
        crud_profile.update_doctor_profile(db_session, doctor2.doctor_id, update_data)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "Email already registered by another doctor." in excinfo.value.detail

def test_update_patient_profile_success(db_session: Session):
    patient = create_test_patient(db_session)
    update_data = PatientProfileUpdate(name="Updated Patient", phone="0911223344", password="new_password")
    
    updated_patient = crud_profile.update_patient_profile(db_session, patient.patient_id, update_data)
    assert updated_patient is not None
    assert updated_patient.name == update_data.name
    assert updated_patient.phone == update_data.phone
    assert security.verify_password(update_data.password, updated_patient.password_hash)

    retrieved_patient = db_session.query(Patient).filter(Patient.patient_id == str(patient.patient_id)).first()
    assert retrieved_patient.name == update_data.name
    assert retrieved_patient.phone == update_data.phone

def test_update_patient_profile_not_found(db_session: Session):
    update_data = PatientProfileUpdate(name="Non Existent")
    updated_patient = crud_profile.update_patient_profile(db_session, str(uuid.uuid4()), update_data)
    assert updated_patient is None

def test_update_patient_profile_duplicate_email(db_session: Session):
    patient1 = create_test_patient(db_session, email_suffix="1")
    patient2 = create_test_patient(db_session, email_suffix="2")
    
    update_data = PatientProfileUpdate(email=patient1.email)
    with pytest.raises(HTTPException) as excinfo:
        crud_profile.update_patient_profile(db_session, patient2.patient_id, update_data)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "Email already registered by another patient." in excinfo.value.detail
