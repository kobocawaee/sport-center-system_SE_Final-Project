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
from app.models.checkin import Checkin
from app.models.infraction import Infraction
from app.core.security import get_password_hash

# --- Fixtures ---

@pytest.fixture
def doctor_and_token(client: TestClient, db_session: Session):
    """Fixture for creating a doctor and getting an auth token."""
    login_id = f"queue_doc_{uuid.uuid4().hex[:6]}"
    password = "doc_password"
    doctor = Doctor(
        doctor_login_id=login_id,
        password_hash=get_password_hash(password),
        name="Dr. Queue",
        specialty="Triage",
        email=f"{login_id}@example.com"
    )
    db_session.add(doctor)
    db_session.commit()
    
    response = client.post("/api/v1/auth/token", data={"username": login_id, "password": password})
    assert response.status_code == status.HTTP_200_OK
    token = response.json()['access_token']
    
    return {"doctor": doctor, "token": token, "headers": {"Authorization": f"Bearer {token}"}}

@pytest.fixture
def opened_clinic_with_checked_in_patients(db_session: Session, doctor_and_token, client: TestClient):
    """
    Sets up a complete scenario for queue management testing:
    - Creates a schedule for today.
    - Creates and checks in two patients (A and B).
    - Opens the clinic for the doctor.
    """
    doctor = doctor_and_token["doctor"]
    doctor_headers = doctor_and_token["headers"]

    # 1. Create Schedule
    schedule = Schedule(
        doctor_id=doctor.doctor_id,
        date=date.today(),
        time_period="afternoon",
        max_patients=10,
        status="available"
    )
    db_session.add(schedule)
    db_session.commit()

    # 2. Create Patients
    patient_a = Patient(name="Patient A", email="patient.a@example.com", card_number="PATA01", password_hash=get_password_hash("a"), dob=date(1990,1,1), phone="111")
    patient_b = Patient(name="Patient B", email="patient.b@example.com", card_number="PATB01", password_hash=get_password_hash("b"), dob=date(1991,1,1), phone="222")
    db_session.add_all([patient_a, patient_b])
    db_session.commit()
    
    # 3. Create Appointments
    appt_a = Appointment(patient_id=patient_a.patient_id, doctor_id=doctor.doctor_id, schedule_id=schedule.schedule_id, date=schedule.date, time_period=schedule.time_period, status="scheduled")
    appt_b = Appointment(patient_id=patient_b.patient_id, doctor_id=doctor.doctor_id, schedule_id=schedule.schedule_id, date=schedule.date, time_period=schedule.time_period, status="scheduled")
    db_session.add_all([appt_a, appt_b])
    db_session.commit()

    # 4. Open the Clinic (creates the RoomDay record)
    open_clinic_response = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/open-clinic", headers=doctor_headers)
    assert open_clinic_response.status_code == status.HTTP_200_OK

    # 5. Manually create Checkin records to simulate they are in the queue
    checkin_a = Checkin(appointment_id=appt_a.appointment_id, patient_id=patient_a.patient_id, ticket_sequence=1, ticket_number="A001", status="checked_in")
    checkin_b = Checkin(appointment_id=appt_b.appointment_id, patient_id=patient_b.patient_id, ticket_sequence=2, ticket_number="A002", status="checked_in")
    db_session.add_all([checkin_a, checkin_b])
    appt_a.status = "checked_in"
    appt_b.status = "checked_in"
    db_session.add_all([appt_a, appt_b])
    db_session.commit()
    
    yield {
        "doctor": doctor,
        "schedule": schedule,
        "patient_a": patient_a,
        "patient_b": patient_b,
        "appt_a": appt_a,
        "appt_b": appt_b,
        "checkin_a": checkin_a,
        "checkin_b": checkin_b
    }

    # Teardown
    db_session.query(Infraction).filter(Infraction.patient_id.in_([patient_a.patient_id, patient_b.patient_id])).delete()
    db_session.delete(checkin_a)
    db_session.delete(checkin_b)
    db_session.delete(appt_a)
    db_session.delete(appt_b)
    db_session.delete(schedule)
    db_session.delete(doctor)
    db_session.delete(patient_a)
    db_session.delete(patient_b)
    db_session.commit()


# --- Test Scenario ---

def test_call_next_and_mark_no_show_workflow(
    client: TestClient,
    db_session: Session,
    doctor_and_token,
    opened_clinic_with_checked_in_patients
):
    doctor_headers = doctor_and_token["headers"]
    data = opened_clinic_with_checked_in_patients
    schedule_id = data["schedule"].schedule_id
    checkin_a_id = data["checkin_a"].checkin_id
    checkin_b_id = data["checkin_b"].checkin_id
    patient_b_id = data["patient_b"].patient_id
    
    # --- 1. Doctor Calls Next Patient (Patient A) ---
    call_next_response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/call-next-patient", headers=doctor_headers)
    
    assert call_next_response.status_code == status.HTTP_200_OK
    assert call_next_response.json()["message"] == "已叫號至 A001。"

    # Verify DB state after calling Patient A
    db_session.refresh(data["checkin_a"])
    db_session.refresh(data["appt_a"])
    assert data["checkin_a"].status == "seen"
    assert data["appt_a"].status == "seen"
    
    # --- 2. Doctor Marks Next Patient (Patient B) as No-Show ---
    # In this flow, we imagine the doctor calls Patient A, finishes, and is about to call Patient B
    # but decides to mark them as no-show instead of calling them.
    mark_no_show_response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_b_id}/mark-no-show", headers=doctor_headers)

    assert mark_no_show_response.status_code == status.HTTP_200_OK
    assert mark_no_show_response.json()["message"] == "病患已標記為未到。"
    
    # Verify DB state after marking Patient B as no-show
    db_session.refresh(data["checkin_b"])
    db_session.refresh(data["appt_b"])
    assert data["checkin_b"].status == "no_show"
    assert data["appt_b"].status == "no_show"

    # Crucially, verify an infraction was created
    infraction = db_session.query(Infraction).filter(
        Infraction.patient_id == patient_b_id,
        Infraction.infraction_type == "no_show"
    ).one_or_none()
    
    assert infraction is not None
    assert str(infraction.appointment_id) == str(data["appt_b"].appointment_id)
