import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date, datetime

from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.medical_record import MedicalRecord
from app.models.schedule import Schedule
from app.models.admin import Admin
from app.core.security import get_password_hash

# --- Fixtures ---

@pytest.fixture
def doctor_and_token(client: TestClient, db_session: Session):
    """Fixture for creating a doctor and getting an auth token."""
    login_id = f"ehr_doc_{uuid.uuid4().hex[:6]}"
    password = "doc_password"
    doctor = Doctor(doctor_login_id=login_id, password_hash=get_password_hash(password), name="Dr. EHR", specialty="Cardiology", email=f"{login_id}@example.com")
    db_session.add(doctor)
    db_session.commit()
    response = client.post("/api/v1/auth/token", data={"username": login_id, "password": password})
    token = response.json()['access_token']
    return {"doctor": doctor, "headers": {"Authorization": f"Bearer {token}"}}

@pytest.fixture
def patient_and_token(client: TestClient, db_session: Session):
    """Fixture for creating a patient and getting an auth token."""
    email = f"ehr_patient_{uuid.uuid4().hex[:6]}@example.com"
    password = "password"
    patient = Patient(
        patient_id=str(uuid.uuid4()),
        card_number=f"EHR{uuid.uuid4().hex[:6].upper()}",
        name="EHR Patient",
        password_hash=get_password_hash(password),
        dob=date(1985, 5, 5),
        phone="9998887777",
        email=email,
        is_verified=True,
    )
    db_session.add(patient)
    db_session.commit()
    response = client.post("/api/v1/auth/token", data={"username": email, "password": password})
    token = response.json()['access_token']
    return {"patient": patient, "headers": {"Authorization": f"Bearer {token}"}}

# --- Test Scenario ---

def test_medical_record_crud_workflow(
    client: TestClient,
    db_session: Session,
    doctor_and_token,
    patient_and_token
):
    """
    Tests the medical record CRUD workflow based on implemented features:
    1. Doctor creates a medical record (JSON only).
    2. Doctor updates the record.
    3. Patient reads their records.
    4. Doctor deletes the record (hard delete).
    """
    doctor_headers = doctor_and_token["headers"]
    patient_headers = patient_and_token["headers"]
    doctor_id = doctor_and_token["doctor"].doctor_id
    patient_id = patient_and_token["patient"].patient_id

    # --- 1. Doctor Creates Medical Record (Create) ---
    # NOTE: File upload is not tested as the endpoint does not support multipart/form-data.
    create_payload = {
        "patient_id": str(patient_id),
        "summary": "Patient reports mild chest pain.",
        "prescription": "Aspirin 81mg daily",
    }
    
    response = client.post("/api/v1/medical-records/", headers=doctor_headers, json=create_payload)
    
    assert response.status_code == status.HTTP_201_CREATED
    record_data = response.json()
    record_id = record_data["record_id"]
    
    # Verify DB state after creation
    db_record = db_session.query(MedicalRecord).filter(MedicalRecord.record_id == record_id).one_or_none()
    assert db_record is not None
    assert str(db_record.doctor_id) == str(doctor_id)
    assert db_record.summary == "Patient reports mild chest pain."

    # --- 2. Doctor Updates Medical Record (Update) ---
    update_payload = {"summary": "Patient reports mild chest pain after exertion."}
    
    update_response = client.put(f"/api/v1/medical-records/{record_id}", headers=doctor_headers, json=update_payload)
    assert update_response.status_code == status.HTTP_200_OK
    
    # Verify update in DB
    db_session.refresh(db_record)
    assert db_record.summary == "Patient reports mild chest pain after exertion."

    # --- 3. Patient Reads Medical Record (Read) ---
    read_response = client.get("/api/v1/medical-records/patient/me", headers=patient_headers)
    assert read_response.status_code == status.HTTP_200_OK
    
    patient_records = read_response.json()
    assert len(patient_records) == 1
    assert patient_records[0]["record_id"] == record_id
    assert patient_records[0]["summary"] == "Patient reports mild chest pain after exertion."
    # NOTE: Attachment link is not tested as it's not an implemented feature.

    # --- 4. Doctor Deletes Medical Record (Delete) ---
    delete_response = client.delete(f"/api/v1/medical-records/{record_id}", headers=doctor_headers)
    assert delete_response.status_code == status.HTTP_204_NO_CONTENT
    
    # Verify hard delete in DB
    deleted_record = db_session.query(MedicalRecord).filter(MedicalRecord.record_id == record_id).one_or_none()
    assert deleted_record is None
