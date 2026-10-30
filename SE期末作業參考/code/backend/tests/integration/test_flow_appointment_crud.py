import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date, timedelta

from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.core.security import get_password_hash

# --- Fixtures ---

@pytest.fixture
def authenticated_patient(db_session: Session, client: TestClient):
    """Creates and logs in a patient, returns a dict with the client, patient object, and headers."""
    email = f"appt_patient_{uuid.uuid4().hex[:6]}@example.com"
    password = "patient_password"
    
    patient = Patient(
        patient_id=str(uuid.uuid4()),
        card_number=f"APPTEST{uuid.uuid4().hex[:6].upper()}",
        name="Appointment Tester",
        password_hash=get_password_hash(password),
        dob=date(1990, 1, 1),
        phone="1234567890",
        email=email,
        is_verified=True,
    )
    db_session.add(patient)
    db_session.commit()
    
    response = client.post("/api/v1/auth/token", data={"username": email, "password": password})
    assert response.status_code == status.HTTP_200_OK, "Failed to log in as patient"
    token = response.json()["access_token"]
    
    headers = {"Authorization": f"Bearer {token}"}
    return {"client": client, "patient": patient, "headers": headers}

@pytest.fixture
def seeded_schedule(db_session: Session):
    """Creates a doctor and an available schedule."""
    doctor = Doctor(
        doctor_id=str(uuid.uuid4()),
        doctor_login_id=f"doc_appt_test_{uuid.uuid4().hex[:6]}",
        password_hash=get_password_hash("password"),
        name="Dr. Appt",
        specialty="Internal Medicine",
        email=f"doc.appt_{uuid.uuid4().hex[:6]}@example.com"
    )
    db_session.add(doctor)
    
    schedule = Schedule(
        doctor_id=doctor.doctor_id,
        date=date.today() + timedelta(days=20),
        time_period="afternoon",
        max_patients=5,
        booked_patients=1,  # Start with 1 patient already booked
        status="available"
    )
    db_session.add(schedule)
    db_session.commit()
    db_session.refresh(doctor)
    db_session.refresh(schedule)
    
    yield schedule

    # Teardown
    db_session.query(Appointment).filter(Appointment.schedule_id == schedule.schedule_id).delete()
    db_session.delete(schedule)
    db_session.delete(doctor)
    db_session.commit()

# --- Test Scenario ---

def test_appointment_crud_lifecycle(
    authenticated_patient, 
    seeded_schedule: Schedule,
    db_session: Session
):
    """
    Tests the full lifecycle of a patient appointment:
    1. Create an appointment.
    2. Verify the schedule's booked count increases.
    3. Read the appointment.
    4. Cancel the appointment.
    5. Verify the schedule's booked count decreases.
    """
    client = authenticated_patient["client"]
    headers = authenticated_patient["headers"]
    patient = authenticated_patient["patient"]

    initial_booked_count = seeded_schedule.booked_patients

    # --- 1. Create Appointment ---
    create_payload = {
        "doctor_id": str(seeded_schedule.doctor_id),
        "date": str(seeded_schedule.date),
        "time_period": seeded_schedule.time_period
    }
    
    response = client.post("/api/v1/patient/appointments", headers=headers, json=create_payload)
    
    assert response.status_code == status.HTTP_201_CREATED
    appointment_data = response.json()
    appointment_id = appointment_data["appointment_id"]
    
    # --- 2. Verify DB state after creation ---
    db_session.refresh(seeded_schedule)
    assert seeded_schedule.booked_patients == initial_booked_count + 1
    
    db_appointment = db_session.query(Appointment).filter(Appointment.appointment_id == appointment_id).one_or_none()
    assert db_appointment is not None
    assert str(db_appointment.patient_id) == str(patient.patient_id)
    assert db_appointment.status == "scheduled"

    # --- 3. Read Appointment ---
    get_response = client.get("/api/v1/patient/appointments", headers=headers)
    assert get_response.status_code == status.HTTP_200_OK
    
    appointments_list = get_response.json()
    assert any(appt['appointment_id'] == appointment_id for appt in appointments_list)

    # --- 4. Cancel Appointment ---
    cancel_response = client.delete(f"/api/v1/patient/appointments/{appointment_id}", headers=headers)
    assert cancel_response.status_code == status.HTTP_200_OK
    assert cancel_response.json() == {"message": "預約已成功取消。"}

    # --- 5. Verify DB state after cancellation ---
    db_session.refresh(seeded_schedule)
    db_session.refresh(db_appointment)
    assert db_appointment.status == "cancelled"
    assert seeded_schedule.booked_patients == initial_booked_count

