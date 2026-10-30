import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import date, timedelta, datetime
import uuid
from contextlib import contextmanager
from unittest.mock import patch
import pytz

# Import all required models and utilities
from app.models.schedule import Schedule
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.admin import Admin
from app.models.patient import Patient
from app.models.checkin import Checkin
from app.models.room_day import RoomDay # Import RoomDay to assert its existence
from app.main import app
from app.api.dependencies import get_current_user, oauth2_scheme

# Helper context manager for setting user overrides
@contextmanager
def as_user(user_obj, role: str):
    """A context manager to temporarily set the authenticated user for a test client call."""
    if role == 'doctor':
        user_id_attr = 'doctor_id'
    elif role == 'admin':
        user_id_attr = 'admin_id'
    elif role == 'patient':
        user_id_attr = 'patient_id'
    else:
        raise ValueError(f"Unknown role: {role}")

    try:
        user_id = getattr(user_obj, user_id_attr)
        
        def override_get_current_user():
            return {
                "user_id": str(user_id), "user_obj": user_obj, "role": role,
                "patient_id": str(user_id) if role == 'patient' else None
            }

        app.dependency_overrides[get_current_user] = override_get_current_user
        app.dependency_overrides[oauth2_scheme] = lambda: "dummy-token"
        yield
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(oauth2_scheme, None)

def get_today() -> date:
    """Helper to get the current date, which can be mocked in tests."""
    return date.today()

@pytest.fixture
def mock_patient_user_2(db_session: Session) -> Patient:
    """Creates a second mock patient for multi-patient tests."""
    from app.core.security import get_password_hash
    patient = Patient(
        email=f"testpatient2_{uuid.uuid4().hex}@test.com",
        password_hash=get_password_hash("testpassword"),
        name="Test Patient Two",
        dob=date(1991, 1, 1),
        phone="0987654322",
        card_number=f"CARD_{uuid.uuid4().hex.upper()[:8]}",
        is_verified=True,
    )
    return patient

class TestClinicQueueFlow:
    """
    Integration tests for the complete live clinic and queue management flow.
    """

    @pytest.fixture(autouse=True)
    def setup_users(self, db_session: Session, mock_doctor_user: Doctor, mock_admin_user: Admin, mock_patient_user: Patient, mock_patient_user_2: Patient):
        db_session.add(mock_doctor_user)
        db_session.add(mock_admin_user)
        db_session.add(mock_patient_user)
        db_session.add(mock_patient_user_2)
        db_session.commit()

    @pytest.fixture
    def today_schedule(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor, db_session: Session) -> dict:
        today = get_today()
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "date": today.isoformat(),
            "time_period": "morning", "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert response.status_code == 201
        return response.json()

    @pytest.fixture
    def appointment_for_today(self, client: TestClient, mock_patient_user: Patient, today_schedule: dict) -> dict:
        appointment_payload = {
            "doctor_id": today_schedule["doctor_id"],
            "date": today_schedule["date"],
            "time_period": today_schedule["time_period"]
        }
        with as_user(mock_patient_user, "patient"):
            response = client.post("/api/v1/patient/appointments", json=appointment_payload)
        assert response.status_code == 201
        return response.json()

    def test_full_clinic_flow_successful(self, client: TestClient, mock_doctor_user: Doctor, mock_patient_user: Patient, today_schedule: dict, appointment_for_today: dict, db_session: Session):
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        with as_user(mock_patient_user, "patient"):
            client.post(f"/api/v1/checkin/{appointment_id}")
        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/call-next-patient")
        
        appt_in_db = db_session.query(Appointment).get(appointment_id)
        checkin_in_db = db_session.query(Checkin).filter(Checkin.appointment_id == appointment_id).first()
        assert appt_in_db.status == "seen"
        assert checkin_in_db.status == "seen"

    def test_no_show_flow(self, client: TestClient, mock_doctor_user: Doctor, mock_patient_user: Patient, today_schedule: dict, appointment_for_today: dict, db_session: Session):
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        with as_user(mock_patient_user, "patient"):
            client.post(f"/api/v1/checkin/{appointment_id}")

        checkin_in_db = db_session.query(Checkin).filter(Checkin.appointment_id == appointment_id).first()
        checkin_id = checkin_in_db.checkin_id

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/mark-no-show")

        appt_in_db = db_session.query(Appointment).get(appointment_id)
        assert appt_in_db.status == "no_show"
        assert checkin_in_db.status == "no_show"

    def test_open_and_close_clinic_flow(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, db_session: Session):
        schedule_id = today_schedule["schedule_id"]

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        
        schedule_in_db = db_session.query(Schedule).get(schedule_id)
        assert schedule_in_db.status == "open"
        # Verify RoomDay is created
        room_day_in_db = db_session.query(RoomDay).filter(RoomDay.schedule_id == schedule_id).first()
        assert room_day_in_db is not None
        assert room_day_in_db.next_sequence == 1

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/close-clinic")
        
        db_session.refresh(schedule_in_db)
        assert schedule_in_db.status == "closed"
        # Verify RoomDay is deleted
        room_day_in_db_after_close = db_session.query(RoomDay).filter(RoomDay.schedule_id == schedule_id).first()
        assert room_day_in_db_after_close is None


    def test_get_queue_status_flow(self, client: TestClient, mock_doctor_user: Doctor, mock_patient_user: Patient, today_schedule: dict, appointment_for_today: dict, db_session: Session):
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        with as_user(mock_patient_user, "patient"):
            client.post(f"/api/v1/checkin/{appointment_id}")

        with as_user(mock_doctor_user, "doctor"):
            response = client.get(f"/api/v1/doctor/schedules/{schedule_id}/queue-status")
        assert response.status_code == 200
        assert response.json()["current_number"] == "A000"

        with as_user(mock_patient_user, "patient"):
            response = client.get(f"/api/v1/checkin/queue/{appointment_id}")
        assert response.status_code == 200
        assert response.json()["my_position"] == "A001"

    def test_re_checkin_flow(self, client: TestClient, mock_doctor_user: Doctor, mock_patient_user: Patient, today_schedule: dict, appointment_for_today: dict, db_session: Session):
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        with as_user(mock_patient_user, "patient"):
            client.post(f"/api/v1/checkin/{appointment_id}")

        checkin_in_db = db_session.query(Checkin).filter(Checkin.appointment_id == appointment_id).first()
        checkin_id = checkin_in_db.checkin_id

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/mark-no-show")
        
        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/re-check-in")
        
        db_session.refresh(checkin_in_db)
        assert checkin_in_db.status == "checked_in"
        assert checkin_in_db.ticket_sequence == 2

    @patch('app.services.queue_service.datetime')
    @patch('app.services.checkin_service.datetime')
    def test_doctor_manual_checkin_flow(self, mock_checkin_dt, mock_queue_dt, client: TestClient, mock_doctor_user: Doctor, mock_patient_user_2: Patient, today_schedule: dict, db_session: Session):
        schedule_date_str = today_schedule["date"]
        schedule_date = date.fromisoformat(schedule_date_str)
        
        # Mock datetime.now() in both services to control the date check
        # The service exclusively calls datetime.now(tz).date().
        tz = pytz.timezone('Asia/Taipei')
        mocked_now_dt_aware = datetime.combine(schedule_date, datetime.min.time())
        
        mock_checkin_dt.now.side_effect = lambda tzinfo=None: mocked_now_dt_aware.astimezone(tz) if tzinfo else mocked_now_dt_aware
        mock_queue_dt.now.side_effect = lambda tzinfo=None: mocked_now_dt_aware.astimezone(tz) if tzinfo else mocked_now_dt_aware

        schedule_id = today_schedule["schedule_id"]
        
        appointment_payload = { "doctor_id": today_schedule["doctor_id"], "date": schedule_date_str, "time_period": today_schedule["time_period"] }
        with as_user(mock_patient_user_2, "patient"):
            response = client.post("/api/v1/patient/appointments", json=appointment_payload)
        assert response.status_code == 201
        appointment_id_2 = response.json()["appointment_id"]

        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        db_session.expire_all() # Force session to reload any committed data, including RoomDay
        
        # Verify RoomDay is created and visible after open-clinic
        room_day_in_db = db_session.query(RoomDay).filter(RoomDay.schedule_id == schedule_id).first()
        assert room_day_in_db is not None, "RoomDay should exist after open-clinic call"
        
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/appointments/{appointment_id_2}/check-in")
        assert response.status_code == 200, response.text

        checkin_in_db = db_session.query(Checkin).filter(Checkin.appointment_id == appointment_id_2).first()
        assert checkin_in_db is not None
        assert checkin_in_db.status == "checked_in"
        assert checkin_in_db.ticket_sequence == 1

    def test_open_clinic_non_existent_schedule_fails(self, client: TestClient, mock_doctor_user: Doctor):
        """Tests that opening a clinic for a non-existent schedule fails with 404."""
        non_existent_schedule_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{non_existent_schedule_id}/open-clinic")
        assert response.status_code == 404
        assert "Schedule not found" in response.json()["detail"]

    def test_open_clinic_wrong_doctor_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, db_session: Session):
        """Tests that a doctor cannot open another doctor's schedule."""
        # Create a schedule for the mock_doctor_user
        schedule_id = today_schedule["schedule_id"]
        
        # Create a different doctor (not mock_doctor_user)
        other_doctor = Doctor(doctor_id=str(uuid.uuid4()), doctor_login_id="otherdoc", name="Other Doctor", password_hash="hashed", specialty="General")
        db_session.add(other_doctor)
        db_session.commit()

        # Attempt to open the clinic with the other doctor
        with as_user(other_doctor, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        assert response.status_code == 404 # Schedule not found or does not belong to this doctor.

    def test_open_clinic_not_today_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """Tests that opening a clinic for a schedule not for today fails with 400."""
        # Create a schedule for a future date
        future_date = get_today() + timedelta(days=1)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(),
            "time_period": "morning", "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert create_response.status_code == 201
        future_schedule_id = create_response.json()["schedule_id"]

        # Attempt to open this future clinic
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{future_schedule_id}/open-clinic")
        assert response.status_code == 400
        assert "只能開診今日的班表。" in response.json()["detail"]

    def test_close_clinic_non_existent_schedule_fails(self, client: TestClient, mock_doctor_user: Doctor):
        """Tests that closing a clinic for a non-existent schedule fails with 404."""
        non_existent_schedule_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{non_existent_schedule_id}/close-clinic")
        assert response.status_code == 404
        assert "Schedule not found" in response.json()["detail"]

    def test_close_clinic_wrong_doctor_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, db_session: Session):
        """Tests that a doctor cannot close another doctor's schedule."""
        schedule_id = today_schedule["schedule_id"]
        
        other_doctor = Doctor(doctor_id=str(uuid.uuid4()), doctor_login_id="otherdoc2", name="Other Doctor 2", password_hash="hashed", specialty="General")
        db_session.add(other_doctor)
        db_session.commit()

        with as_user(other_doctor, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/close-clinic")
        assert response.status_code == 404 # Schedule not found or does not belong to this doctor.

    def test_close_clinic_not_today_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """Tests that closing a clinic for a schedule not for today fails with 400."""
        future_date = get_today() + timedelta(days=1)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(),
            "time_period": "morning", "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert create_response.status_code == 201
        future_schedule_id = create_response.json()["schedule_id"]

        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{future_schedule_id}/close-clinic")
        assert response.status_code == 400
        assert "只能關診今日的班表。" in response.json()["detail"]

    def test_call_next_patient_non_existent_schedule_fails(self, client: TestClient, mock_doctor_user: Doctor):
        """Tests that calling next patient for a non-existent schedule fails with 404."""
        non_existent_schedule_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{non_existent_schedule_id}/call-next-patient")
        assert response.status_code == 404
        assert "Schedule not found" in response.json()["detail"]

    def test_call_next_patient_wrong_doctor_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, db_session: Session):
        """Tests that a doctor cannot call next patient for another doctor's schedule."""
        schedule_id = today_schedule["schedule_id"]
        
        other_doctor = Doctor(doctor_id=str(uuid.uuid4()), doctor_login_id="otherdoc3", name="Other Doctor 3", password_hash="hashed", specialty="General")
        db_session.add(other_doctor)
        db_session.commit()

        with as_user(other_doctor, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/call-next-patient")
        assert response.status_code == 404 # Schedule not found or does not belong to this doctor.

    def test_call_next_patient_not_today_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """Tests that calling next patient for a schedule not for today fails with 400."""
        future_date = get_today() + timedelta(days=1)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(),
            "time_period": "morning", "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert create_response.status_code == 201
        future_schedule_id = create_response.json()["schedule_id"]

        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{future_schedule_id}/call-next-patient")
        assert response.status_code == 400
        assert "只能叫號今日班表的病患。" in response.json()["detail"]

    def test_call_next_patient_clinic_not_open_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict):
        """Tests that calling next patient when clinic is not open fails with 400."""
        schedule_id = today_schedule["schedule_id"]

        # Clinic is not opened, attempt to call next patient
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/call-next-patient")
        assert response.status_code == 400
        assert "診間尚未開診，無法叫號。" in response.json()["detail"]

    def test_mark_no_show_non_existent_schedule_fails(self, client: TestClient, mock_doctor_user: Doctor):
        """Tests that marking no-show for a non-existent schedule fails with 404."""
        non_existent_schedule_id = uuid.uuid4()
        non_existent_checkin_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{non_existent_schedule_id}/checkins/{non_existent_checkin_id}/mark-no-show")
        assert response.status_code == 404
        assert "Schedule not found" in response.json()["detail"]

    def test_mark_no_show_wrong_doctor_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, db_session: Session, mock_admin_user: Admin, mock_patient_user: Patient, appointment_for_today: dict):
        """Tests that a doctor cannot mark no-show for another doctor's schedule."""
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]

        other_doctor = Doctor(doctor_id=str(uuid.uuid4()), doctor_login_id="otherdoc4", name="Other Doctor 4", password_hash="hashed", specialty="General")
        db_session.add(other_doctor)
        db_session.commit()

        # Mock doctor opens clinic for their schedule
        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        
        # Patient checks in for mock_doctor_user's schedule
        with as_user(mock_patient_user, "patient"):
            checkin_response = client.post(f"/api/v1/checkin/{appointment_id}")
        assert checkin_response.status_code == 200
        checkin_id = checkin_response.json()["checkin_info"]["checkin_id"]

        # Now, other_doctor tries to mark no-show for mock_doctor_user's schedule
        with as_user(other_doctor, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/mark-no-show")
        assert response.status_code == 404 # Schedule not found or does not belong to this doctor.
        
    def test_mark_no_show_not_today_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor, mock_patient_user: Patient, db_session: Session):
        """Tests that marking no-show for a schedule not for today fails with 400."""
        # Create a schedule for a future date
        future_date = get_today() + timedelta(days=1)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(),
            "time_period": "morning", "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert create_response.status_code == 201
        future_schedule_id = create_response.json()["schedule_id"]

        # Create an appointment for this future schedule and check-in
        appointment_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(), "time_period": "morning"
        }
        with as_user(mock_patient_user, "patient"):
            appt_response = client.post("/api/v1/patient/appointments", json=appointment_payload)
        assert appt_response.status_code == 201
        appointment_id = appt_response.json()["appointment_id"]

        # Manual check-in (needed to get a checkin_id) - assuming admin can perform this
        # For simplicity, we'll mark the appointment as checked_in directly
        checkin_obj = Checkin(
            checkin_id=str(uuid.uuid4()),
            appointment_id=appointment_id,
            patient_id=str(mock_patient_user.patient_id),
            checkin_time=datetime.now(),
            checkin_method="onsite",
            ticket_sequence=1,
            ticket_number="A001",
            status="checked_in"
        )
        db_session.add(checkin_obj)
        db_session.commit()
        
        # Attempt to mark no-show for this future schedule's checkin
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{future_schedule_id}/checkins/{checkin_obj.checkin_id}/mark-no-show")
        assert response.status_code == 400
        assert "只能操作今日班表的報到記錄。" in response.json()["detail"]

    def test_mark_no_show_invalid_checkin_id_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict):
        """Tests that marking no-show with an invalid checkin_id fails with 404."""
        schedule_id = today_schedule["schedule_id"]
        invalid_checkin_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{invalid_checkin_id}/mark-no-show")
        assert response.status_code == 404
        assert "報到記錄未找到。" in response.json()["detail"]

    def test_re_checkin_non_existent_schedule_fails(self, client: TestClient, mock_doctor_user: Doctor):
        """Tests that re-checking in for a non-existent schedule fails with 404."""
        non_existent_schedule_id = uuid.uuid4()
        non_existent_checkin_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{non_existent_schedule_id}/checkins/{non_existent_checkin_id}/re-check-in")
        assert response.status_code == 404
        assert "Schedule not found" in response.json()["detail"]

    def test_re_checkin_wrong_doctor_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, db_session: Session, mock_admin_user: Admin, mock_patient_user: Patient, appointment_for_today: dict):
        """Tests that a doctor cannot re-check-in for another doctor's schedule."""
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]
        
        other_doctor = Doctor(doctor_id=str(uuid.uuid4()), doctor_login_id="otherdoc5", name="Other Doctor 5", password_hash="hashed", specialty="General")
        db_session.add(other_doctor)
        db_session.commit()

        # Need a valid checkin_id for the original doctor's schedule
        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        with as_user(mock_patient_user, "patient"):
            checkin_response = client.post(f"/api/v1/checkin/{appointment_id}")
        checkin_id = checkin_response.json()["checkin_info"]["checkin_id"]

        # Mark as no-show
        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/mark-no-show")

        # Now, other_doctor tries to re-check-in
        with as_user(other_doctor, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/re-check-in")
        assert response.status_code == 404 # Schedule not found or does not belong to this doctor.

    def test_re_checkin_not_today_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor, mock_patient_user: Patient, db_session: Session):
        """Tests that re-checking in for a schedule not for today fails with 400."""
        future_date = get_today() + timedelta(days=1)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(),
            "time_period": "morning", "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=schedule_payload)
        future_schedule_id = create_response.json()["schedule_id"]

        appointment_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": future_date.isoformat(), "time_period": "morning"
        }
        with as_user(mock_patient_user, "patient"):
            appt_response = client.post("/api/v1/patient/appointments", json=appointment_payload)
        appointment_id = appt_response.json()["appointment_id"]

        checkin_obj = Checkin(
            checkin_id=str(uuid.uuid4()), appointment_id=appointment_id, patient_id=str(mock_patient_user.patient_id),
            checkin_time=datetime.now(), checkin_method="onsite", ticket_sequence=1, ticket_number="A001", status="no_show"
        )
        db_session.add(checkin_obj)
        db_session.commit()
        
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{future_schedule_id}/checkins/{checkin_obj.checkin_id}/re-check-in")
        assert response.status_code == 400
        assert "只能操作今日班表的報到記錄。" in response.json()["detail"]

    def test_re_checkin_invalid_checkin_id_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict):
        """Tests that re-checking in with an invalid checkin_id fails with 404."""
        schedule_id = today_schedule["schedule_id"]
        invalid_checkin_id = uuid.uuid4()
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{invalid_checkin_id}/re-check-in")
        assert response.status_code == 404
        assert "報到記錄未找到。" in response.json()["detail"]

    def test_re_checkin_not_no_show_status_fails(self, client: TestClient, mock_doctor_user: Doctor, today_schedule: dict, appointment_for_today: dict, db_session: Session, mock_patient_user: Patient):
        """Tests that re-checking in a patient whose checkin status is not 'no_show' fails with 400."""
        schedule_id = today_schedule["schedule_id"]
        appointment_id = appointment_for_today["appointment_id"]

        # Set up a checked-in patient (not no_show)
        with as_user(mock_doctor_user, "doctor"):
            client.post(f"/api/v1/doctor/schedules/{schedule_id}/open-clinic")
        with as_user(mock_patient_user, "patient"):
            checkin_response = client.post(f"/api/v1/checkin/{appointment_id}")
        assert checkin_response.status_code == 200
        checkin_id = checkin_response.json()["checkin_info"]["checkin_id"]

        # Attempt to re-check-in (should fail because status is 'checked_in', not 'no_show')
        with as_user(mock_doctor_user, "doctor"):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id}/checkins/{checkin_id}/re-check-in")
        assert response.status_code == 400
        assert "病患未被標記為未到，無法補報到。" in response.json()["detail"]