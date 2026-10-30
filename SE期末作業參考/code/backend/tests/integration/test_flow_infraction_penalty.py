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
from app.models.admin import Admin
from app.core.security import get_password_hash

# --- Fixtures ---

@pytest.fixture
def admin_auth_header(client: TestClient, db_session: Session):
    username = f"infraction_admin_{uuid.uuid4().hex[:4]}"
    password = "admin_password"
    admin = Admin(account_username=username, password_hash=get_password_hash(password), name="Infraction Admin", email=f"{username}@example.com", is_system_admin=True)
    db_session.add(admin)
    db_session.commit()
    response = client.post("/api/v1/auth/token", data={"username": username, "password": password})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

@pytest.fixture
def doctor_and_token(client: TestClient, db_session: Session):
    login_id = f"infraction_doc_{uuid.uuid4().hex[:6]}"
    password = "doc_password"
    doctor = Doctor(doctor_login_id=login_id, password_hash=get_password_hash(password), name="Dr. Penalty", specialty="General", email=f"{login_id}@example.com")
    db_session.add(doctor)
    db_session.commit()
    response = client.post("/api/v1/auth/token", data={"username": login_id, "password": password})
    token = response.json()['access_token']
    return {"doctor": doctor, "token": token, "headers": {"Authorization": f"Bearer {token}"}}

@pytest.fixture
def patient_for_penalty_test(db_session: Session, client: TestClient):
    email = f"penalty_patient_{uuid.uuid4().hex[:6]}@example.com"
    password = "password"
    patient = Patient(
        patient_id=str(uuid.uuid4()),
        card_number=f"PENALTY{uuid.uuid4().hex[:6].upper()}",
        name="Penalty Patient",
        password_hash=get_password_hash(password),
        dob=date(1994, 4, 4),
        phone="8889990000",
        email=email,
        is_verified=True,
    )
    db_session.add(patient)
    db_session.commit()
    
    response = client.post("/api/v1/auth/token", data={"username": email, "password": password})
    token = response.json()['access_token']
    
    return {"patient": patient, "headers": {"Authorization": f"Bearer {token}"}}

# --- Test Scenario ---

def test_infraction_and_penalty_lifecycle(
    client: TestClient,
    db_session: Session,
    admin_auth_header: dict,
    doctor_and_token,
    patient_for_penalty_test
):
    """
    Tests the full infraction penalty lifecycle:
    1. Manually create 2 past infractions.
    2. Trigger a 3rd infraction via the no-show workflow.
    3. Verify the patient is suspended.
    4. Verify online check-in is blocked.
    5. Verify onsite (kiosk) check-in is allowed.
    6. Verify an admin can lift the suspension.
    """
    patient = patient_for_penalty_test["patient"]
    patient_headers = patient_for_penalty_test["headers"]
    doctor = doctor_and_token["doctor"]
    doctor_headers = doctor_and_token["headers"]

    # --- 1. Arrange: Manually create 2 past infractions ---
    infraction1 = Infraction(patient_id=patient.patient_id, infraction_type="no_show", occurred_at=date.today() - timedelta(days=10))
    infraction2 = Infraction(patient_id=patient.patient_id, infraction_type="no_show", occurred_at=date.today() - timedelta(days=20))
    db_session.add_all([infraction1, infraction2])
    db_session.commit()
    assert db_session.query(Infraction).filter(Infraction.patient_id == patient.patient_id).count() == 2

    # --- 2. Act: Trigger the 3rd infraction ---
    # Setup for the 3rd infraction
    schedule = Schedule(doctor_id=doctor.doctor_id, date=date.today(), time_period="morning", max_patients=5, status="available")
    db_session.add(schedule)
    db_session.flush() # Ensure schedule_id is populated
    appt = Appointment(patient_id=patient.patient_id, doctor_id=doctor.doctor_id, schedule_id=schedule.schedule_id, date=schedule.date, time_period=schedule.time_period, status="scheduled")
    db_session.add(appt)
    # The open-clinic call needs a flushed schedule_id
    open_clinic_response = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/open-clinic", headers=doctor_headers)
    assert open_clinic_response.status_code == status.HTTP_200_OK
    checkin = Checkin(appointment_id=appt.appointment_id, patient_id=patient.patient_id, ticket_sequence=1, ticket_number="A001", status="checked_in")
    db_session.add(checkin)
    db_session.commit()
    
    # The action that triggers the infraction
    mark_no_show_response = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/checkins/{checkin.checkin_id}/mark-no-show", headers=doctor_headers)
    assert mark_no_show_response.status_code == status.HTTP_200_OK

    # --- 3. Assert: Verify patient is suspended ---
    db_session.refresh(patient)
    assert db_session.query(Infraction).filter(Infraction.patient_id == patient.patient_id).count() == 3
    assert patient.suspended_until == date.today() + timedelta(days=90)

    # --- 4. Arrange & Act: Online check-in is blocked ---
    # Create a new appointment for the suspended patient
    schedule2 = Schedule(doctor_id=doctor.doctor_id, date=date.today(), time_period="afternoon", max_patients=5, status="available")
    db_session.add(schedule2)
    db_session.flush() # Ensure schedule_id is populated
    appt2 = Appointment(patient_id=patient.patient_id, doctor_id=doctor.doctor_id, schedule_id=schedule2.schedule_id, date=schedule2.date, time_period=schedule2.time_period, status="scheduled")
    db_session.add(appt2)
    db_session.commit()
    
    online_checkin_payload = {"checkin_method": "online"}
    online_response = client.post(f"/api/v1/patient/appointments/{appt2.appointment_id}/check-in", headers=patient_headers, json=online_checkin_payload)
    
    assert online_response.status_code == status.HTTP_403_FORBIDDEN
    assert "您已被限制線上報到" in online_response.json()["detail"]

    # --- 5. Act: Onsite (Kiosk) check-in is allowed ---
    # The check-in service logic for 'onsite' does not have the suspension check
    # We will call the same endpoint with a different payload
    kiosk_checkin_payload = {"checkin_method": "onsite"}
    kiosk_response = client.post(f"/api/v1/patient/appointments/{appt2.appointment_id}/check-in", headers=patient_headers, json=kiosk_checkin_payload)

    # In a real scenario, this would pass. The service logic has the bypass.
    assert kiosk_response.status_code == status.HTTP_200_OK
    assert kiosk_response.json()["message"] == "報到成功"

    # --- 6. Act & Assert: Admin lifts the suspension ---
    unsuspend_response = client.post(f"/api/v1/admin/patients/{patient.patient_id}/unsuspend", headers=admin_auth_header)
    assert unsuspend_response.status_code == status.HTTP_200_OK
    
    db_session.refresh(patient)
    assert patient.suspended_until is None

    # --- 7. Final Verification: Online check-in now succeeds ---
    schedule3 = Schedule(doctor_id=doctor.doctor_id, date=date.today(), time_period="night", max_patients=5, status="available")
    db_session.add(schedule3)
    db_session.flush() # Ensure schedule_id is populated
    appt3 = Appointment(patient_id=patient.patient_id, doctor_id=doctor.doctor_id, schedule_id=schedule3.schedule_id, date=schedule3.date, time_period=schedule3.time_period, status="scheduled")
    db_session.add(appt3)
    db_session.commit()

    final_checkin_response = client.post(f"/api/v1/patient/appointments/{appt3.appointment_id}/check-in", headers=patient_headers, json=online_checkin_payload)
    assert final_checkin_response.status_code == status.HTTP_200_OK
    assert final_checkin_response.json()["message"] == "報到成功"
