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
def authenticated_patient_for_waitlist(client: TestClient, db_session: Session):
    """Creates and logs in a patient for this specific test module."""
    email = f"waitlist_patient_{uuid.uuid4().hex[:6]}@example.com"
    password = "password"
    
    patient = Patient(
        patient_id=str(uuid.uuid4()),
        card_number=f"WAIT{uuid.uuid4().hex[:6].upper()}",
        name="Waitlist Tester",
        password_hash=get_password_hash(password),
        dob=date(1992, 2, 2),
        phone="4445556666",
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
def full_schedule(db_session: Session):
    """Creates a doctor and a schedule that is already full."""
    doctor = Doctor(
        doctor_id=str(uuid.uuid4()),
        doctor_login_id=f"doc_full_sched_{uuid.uuid4().hex[:6]}",
        password_hash=get_password_hash("password"),
        name="Dr. Full",
        specialty="General",
        email=f"doc.full_{uuid.uuid4().hex[:6]}@example.com"
    )
    db_session.add(doctor)
    
    schedule = Schedule(
        doctor_id=doctor.doctor_id,
        date=date.today() + timedelta(days=25),
        time_period="morning",
        max_patients=2,
        booked_patients=2,  # Schedule is full
        status="available"
    )
    db_session.add(schedule)
    db_session.commit()
    
    yield schedule

    # Teardown
    db_session.delete(schedule)
    db_session.delete(doctor)
    db_session.commit()

# --- Test Scenario ---

def test_booking_full_schedule_fails_with_conflict(
    authenticated_patient_for_waitlist, 
    full_schedule: Schedule,
    db_session: Session
):
    """
    Tests that attempting to book an appointment for a full schedule fails
    with a 409 Conflict error, as the waiting list feature is not implemented.
    """
    client = authenticated_patient_for_waitlist["client"]
    headers = authenticated_patient_for_waitlist["headers"]
    patient = authenticated_patient_for_waitlist["patient"]

    initial_booked_count = full_schedule.booked_patients
    assert initial_booked_count == full_schedule.max_patients # Verify schedule is indeed full

    # --- ACT: Attempt to create an appointment for the full schedule ---
    create_payload = {
        "doctor_id": str(full_schedule.doctor_id),
        "date": str(full_schedule.date),
        "time_period": full_schedule.time_period
    }
    
    response = client.post("/api/v1/patient/appointments", headers=headers, json=create_payload)
    
    # --- ASSERT ---
    # 1. Verify API returns 409 Conflict
    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json()["detail"] == "該時段已滿"

    # 2. Verify no new appointment was created in the DB
    db_appointment = db_session.query(Appointment).filter(
        Appointment.patient_id == patient.patient_id,
        Appointment.schedule_id == full_schedule.schedule_id
    ).one_or_none()
    assert db_appointment is None

    # 3. Verify the schedule's booked count has not changed
    db_session.refresh(full_schedule)
    assert full_schedule.booked_patients == initial_booked_count

