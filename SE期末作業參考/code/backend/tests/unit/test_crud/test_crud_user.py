import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta

from app.crud import crud_user, crud_admin, crud_doctor
from app.schemas.patient import PatientCreate, PatientUpdate
from app.schemas.admin import AdminCreate
from app.schemas.doctor import DoctorCreate
from app.models import Admin, Doctor, Patient
from app.core import security
from fastapi import HTTPException, status

# --- Test Data Generation Helpers ---
def create_test_admin(db: Session, username_suffix: str = "", email_suffix: str = "") -> Admin:
    admin_in = AdminCreate(
        name="Test Admin",
        email=f"admin_{uuid.uuid4().hex[:8]}{email_suffix}@example.com",
        account_username=f"admin_user_{uuid.uuid4().hex[:8]}{username_suffix}",
        password="testpassword",
        department="General"
    )
    return crud_admin.create_admin(db, admin_in=admin_in)

def create_test_doctor(db: Session, username_suffix: str = "", email_suffix: str = "") -> Doctor:
    doctor_in = DoctorCreate(
        name="Test Doctor",
        email=f"doctor_{uuid.uuid4().hex[:8]}{email_suffix}@example.com",
        specialty="General",
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}{username_suffix}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

def create_test_patient(db: Session, email_suffix: str = "", card_number_suffix: str = "") -> Patient:
    email = f"patient.{uuid.uuid4().hex[:8]}{email_suffix}"
    if not email.endswith("@example.com"):
        email += "@example.com"
    patient_in = PatientCreate(
        name="Test Patient",
        password="testpassword",
        dob=date(1990, 1, 1),
        phone="0912345678",
        email=email,
        card_number=f"CARD{uuid.uuid4().hex[:8]}{card_number_suffix}"
    )
    return crud_user.create_patient(db, patient_in=patient_in)

# --- Tests for crud_user (which contains patient CRUD and auth) ---

def test_authenticate_user_admin_success(db_session: Session):
    admin_username = f"admin_user_{uuid.uuid4().hex[:8]}"
    admin = create_test_admin(db_session, username_suffix=admin_username)
    
    result = crud_user.authenticate_user(db_session, admin.account_username, "testpassword")
    assert result is not None
    authenticated_user, role = result
    assert authenticated_user is not None
    assert role == "admin"
    assert authenticated_user.admin_id == admin.admin_id

def test_authenticate_user_doctor_success(db_session: Session):
    doctor_username = f"doc_user_{uuid.uuid4().hex[:8]}"
    doctor = create_test_doctor(db_session, username_suffix=doctor_username)
    
    result = crud_user.authenticate_user(db_session, doctor.doctor_login_id, "testpassword")
    assert result is not None
    authenticated_user, role = result
    assert authenticated_user is not None
    assert role == "doctor"
    assert authenticated_user.doctor_id == doctor.doctor_id

def test_authenticate_user_patient_success(db_session: Session):
    patient_email = f"patient_{uuid.uuid4().hex[:8]}@example.com"
    patient = create_test_patient(db_session, email_suffix=patient_email)
    
    result = crud_user.authenticate_user(db_session, patient.email, "testpassword")
    assert result is not None
    authenticated_user, role = result
    assert authenticated_user is not None
    assert role == "patient"
    assert authenticated_user.patient_id == patient.patient_id

def test_authenticate_user_invalid_password(db_session: Session):
    admin_username = f"admin_user_{uuid.uuid4().hex[:8]}"
    create_test_admin(db_session, username_suffix=admin_username)
    
    result = crud_user.authenticate_user(db_session, admin_username, "wrongpassword")
    assert result is None

def test_authenticate_user_not_found(db_session: Session):
    result = crud_user.authenticate_user(db_session, "nonexistent", "testpassword")
    assert result is None

def test_create_patient(db_session: Session):
    patient_in = PatientCreate(
        name="New Patient",
        password="newpassword",
        dob=date(1995, 1, 1),
        phone="0911111111",
        email=f"new_patient_{uuid.uuid4().hex[:8]}@example.com",
        card_number=f"NEWCARD{uuid.uuid4().hex[:8]}"
    )
    patient = crud_user.create_patient(db_session, patient_in=patient_in)

    assert patient.patient_id is not None
    assert patient.name == patient_in.name
    assert security.verify_password(patient_in.password, patient.password_hash)
    assert patient.is_verified is False

def test_create_patient_duplicate_email(db_session: Session):
    # Create first patient with a specific email
    first_patient = create_test_patient(db_session)
    
    # Try to create second patient with the same email
    patient_in = PatientCreate(
        name="Another Patient",
        password="password",
        dob=date(1990, 1, 1),
        phone="0922222222",
        email=first_patient.email,  # Reuse the same email
        card_number=f"CARD{uuid.uuid4().hex[:8]}"
    )
    with pytest.raises(HTTPException) as excinfo:
        crud_user.create_patient(db_session, patient_in=patient_in)
    assert excinfo.value.status_code == 400
    assert "Email already registered" in excinfo.value.detail

def test_create_patient_duplicate_card_number(db_session: Session):
    # Create first patient with a specific card number
    first_patient = create_test_patient(db_session)
    
    # Try to create second patient with the same card number
    patient_in = PatientCreate(
        name="Another Patient",
        password="password",
        dob=date(1990, 1, 1),
        phone="0922222222",
        email=f"another_{uuid.uuid4().hex[:8]}@example.com",
        card_number=first_patient.card_number  # Reuse the same card number
    )
    with pytest.raises(HTTPException) as excinfo:
        crud_user.create_patient(db_session, patient_in=patient_in)
    assert excinfo.value.status_code == 400
    assert "Card number already registered" in excinfo.value.detail

def test_get_patient(db_session: Session):
    patient = create_test_patient(db_session)
    fetched_patient = crud_user.get_patient(db_session, patient_id=patient.patient_id)
    assert fetched_patient is not None
    assert fetched_patient.patient_id == patient.patient_id

def test_get_patient_by_email(db_session: Session):
    patient = create_test_patient(db_session)
    fetched_patient = crud_user.get_patient_by_email_specific(db_session, email=patient.email)
    assert fetched_patient is not None
    assert fetched_patient.email == patient.email

def test_get_patient_by_reset_token(db_session: Session):
    patient = create_test_patient(db_session)
    reset_token = "some_reset_token"
    patient.reset_password_token = reset_token
    patient.reset_token_expires_at = datetime.now() + timedelta(hours=1)
    db_session.add(patient)
    db_session.commit()
    db_session.refresh(patient)

    fetched_patient = crud_user.get_patient_by_reset_token(db_session, token=reset_token)
    assert fetched_patient is not None
    assert fetched_patient.patient_id == patient.patient_id

    non_existent_patient = crud_user.get_patient_by_reset_token(db_session, token="wrong_token")
    assert non_existent_patient is None

def test_list_patients(db_session: Session):
    create_test_patient(db_session)
    create_test_patient(db_session)
    patients = crud_user.list_patients(db_session)
    assert len(patients) == 2

def test_update_patient(db_session: Session):
    patient = create_test_patient(db_session)
    update_in = PatientUpdate(name="Updated Name", phone="0933333333", password="new_password")
    updated_patient = crud_user.update_patient(db_session, patient_id=patient.patient_id, patient_in=update_in)

    assert updated_patient.name == "Updated Name"
    assert updated_patient.phone == "0933333333"
    assert security.verify_password("new_password", updated_patient.password_hash)

def test_update_patient_duplicate_email(db_session: Session):
    patient1 = create_test_patient(db_session, email_suffix="1")
    patient2 = create_test_patient(db_session, email_suffix="2")
    
    update_in = PatientUpdate(email=patient1.email)
    with pytest.raises(HTTPException) as excinfo:
        crud_user.update_patient(db_session, patient_id=patient2.patient_id, patient_in=update_in)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "Email already registered by another patient." in excinfo.value.detail

def test_update_patient_duplicate_card_number(db_session: Session):
    patient1 = create_test_patient(db_session, card_number_suffix="1")
    patient2 = create_test_patient(db_session, card_number_suffix="2")
    
    update_in = PatientUpdate(card_number=patient1.card_number)
    with pytest.raises(HTTPException) as excinfo:
        crud_user.update_patient(db_session, patient_id=patient2.patient_id, patient_in=update_in)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "Card number already registered by another patient." in excinfo.value.detail

def test_delete_patient(db_session: Session):
    patient = create_test_patient(db_session)
    deleted_patient = crud_user.delete_patient(db_session, patient_id=patient.patient_id)
    assert deleted_patient is not None
    assert crud_user.get_patient(db_session, patient_id=patient.patient_id) is None

def test_update_patient_suspended_until(db_session: Session):
    patient = create_test_patient(db_session)
    suspended_date = date.today() + timedelta(days=30)
    updated_patient = crud_user.update_patient_suspended_until(db_session, patient_id=patient.patient_id, suspended_until=suspended_date)
    assert updated_patient.suspended_until == suspended_date

    updated_patient_clear = crud_user.update_patient_suspended_until(db_session, patient_id=patient.patient_id, suspended_until=None)
    assert updated_patient_clear.suspended_until is None
