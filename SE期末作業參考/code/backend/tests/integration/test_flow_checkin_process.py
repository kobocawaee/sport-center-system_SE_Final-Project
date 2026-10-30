import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date, timedelta, datetime, timezone

from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.checkin import Checkin
from app.core.security import get_password_hash

# --- Fixtures ---

@pytest.fixture
def authenticated_patient_checkin(client: TestClient, db_session: Session):
    """Creates and logs in a patient for check-in tests."""
    email = f"checkin_patient_{uuid.uuid4().hex[:6]}@example.com"
    password = "password"
    
    patient = Patient(
        patient_id=str(uuid.uuid4()),
        card_number=f"CHECKIN{uuid.uuid4().hex[:6].upper()}",
        name="Checkin Tester",
        password_hash=get_password_hash(password),
        dob=date(1993, 3, 3),
        phone="5556667777",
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
def todays_appointment(db_session: Session, authenticated_patient_checkin):
    """Creates a doctor, a schedule for today, and an appointment for the patient."""
    patient = authenticated_patient_checkin["patient"]
    
    doctor = Doctor(
        doctor_id=str(uuid.uuid4()),
        doctor_login_id=f"doc_checkin_test_{uuid.uuid4().hex[:6]}",
        password_hash=get_password_hash("password"),
        name="Dr. Today",
        specialty="Emergency",
        email=f"doc.today_{uuid.uuid4().hex[:6]}@example.com"
    )
    db_session.add(doctor)
    
    schedule = Schedule(
        doctor_id=doctor.doctor_id,
        date=date.today(),
        time_period="morning",
        max_patients=10,
        status="available"
    )
    db_session.add(schedule)
    db_session.flush() # Flush to get the schedule_id before creating the appointment

    appointment = Appointment(
        appointment_id=str(uuid.uuid4()),
        patient_id=patient.patient_id,
        doctor_id=doctor.doctor_id,
        schedule_id=schedule.schedule_id,
        date=schedule.date,
        time_period=schedule.time_period,
        status="scheduled"
    )
    db_session.add(appointment)
    db_session.commit()
    
    yield appointment

    # Teardown
    db_session.query(Checkin).filter(Checkin.appointment_id == appointment.appointment_id).delete()
    db_session.delete(appointment)
    db_session.delete(schedule)
    db_session.delete(doctor)
    db_session.commit()

# --- Test Scenario ---

def test_checkin_process_and_duplicate_rejection(
    authenticated_patient_checkin, 
    todays_appointment: Appointment,
    db_session: Session
):
    """
    Tests the check-in process:
    1. A patient successfully checks in online.
    2. The database state is verified (Appointment status, Checkin record).
    3. An attempt to check in again is rejected with a 400 error.
    """
    client = authenticated_patient_checkin["client"]
    headers = authenticated_patient_checkin["headers"]
    appointment_id = todays_appointment.appointment_id

    # --- 1. Online Check-in ---
    checkin_payload = {"checkin_method": "online"}
    
    response = client.post(f"/api/v1/patient/appointments/{appointment_id}/check-in", headers=headers, json=checkin_payload)
    
    # Assert successful check-in
    assert response.status_code == status.HTTP_200_OK
    response_data = response.json()
    assert response_data["message"] == "報到成功"
    assert "ticket_number" in response_data
    
    # --- 2. Verify Database State ---
    db_session.refresh(todays_appointment)
    assert todays_appointment.status == "checked_in"

    checkin_record = db_session.query(Checkin).filter(Checkin.appointment_id == str(appointment_id)).one_or_none()
    assert checkin_record is not None
    assert checkin_record.checkin_method == "online"
    # Verify the check-in time is recent (within the last minute)
    assert (datetime.now(timezone.utc) - checkin_record.checkin_time.replace(tzinfo=timezone.utc)) < timedelta(minutes=1)

    # --- 3. Duplicate Check-in Attempt ---
    duplicate_response = client.post(f"/api/v1/patient/appointments/{appointment_id}/check-in", headers=headers, json=checkin_payload)
    
    # Assert rejection with a 400 Bad Request
    assert duplicate_response.status_code == status.HTTP_400_BAD_REQUEST
    assert "預約狀態為 'checked_in'，無法報到。" in duplicate_response.json()["detail"]
