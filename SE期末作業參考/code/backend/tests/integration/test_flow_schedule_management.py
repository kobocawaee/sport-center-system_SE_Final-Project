import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import date, timedelta, datetime
import uuid
from contextlib import contextmanager

# Import all required models and utilities
from app.models.schedule import Schedule
from app.models.leave_request import LeaveRequest
from app.models.doctor import Doctor
from app.models.admin import Admin
from app.models.patient import Patient
from app.schemas.appointment import AppointmentCreate
from app.core.security import get_password_hash
from app.main import app # Import the main app
from app.api.dependencies import get_current_user, oauth2_scheme

# Helper context manager for setting user overrides
@contextmanager
def as_user(user_obj, role: str):
    """A context manager to temporarily set the authenticated user for a test client call."""
    try:
        user_id_attr = f"{role}_id"
        user_id = getattr(user_obj, user_id_attr)
        
        def override_get_current_user():
            return {"user_id": str(user_id), "user_obj": user_obj, "role": role}

        # Apply overrides
        app.dependency_overrides[get_current_user] = override_get_current_user
        app.dependency_overrides[oauth2_scheme] = lambda: "dummy-token"
        
        yield
    finally:
        # Clean up overrides
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(oauth2_scheme, None)


# --- Test Cases for Schedule and Leave Management Flow ---

class TestScheduleManagementFlow:
    """
    Integration tests for the complete schedule and leave management flow,
    involving both Admin and Doctor roles.
    """

    @pytest.fixture(autouse=True)
    def setup_and_commit_users(self, db_session: Session, mock_doctor_user: Doctor, mock_admin_user: Admin, mock_patient_user: Patient):
        """
        Explicit fixture to add users to the DB for tests that need them.
        Flush makes them available in the current transaction without committing.
        """
        db_session.add(mock_doctor_user)
        db_session.add(mock_admin_user)
        db_session.add(mock_admin_user)
        db_session.add(mock_patient_user)
        db_session.flush()

    def test_recurring_schedule_creation(self, client: TestClient, mock_doctor_user: Doctor, mock_admin_user: Admin):
        """
        Test Case 1: Admin creates a recurring schedule for a doctor.
        """
        start_date = date.today() + timedelta(days=1)
        while start_date.weekday() != 1: # 1 = Tuesday
            start_date += timedelta(days=1)

        payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "start_date": start_date.isoformat(),
            "months_to_create": 1, "day_of_week": 1, "time_period": "morning", "max_patients": 15
        }
        
        with as_user(mock_admin_user, "admin"):
            response = client.post("/api/v1/schedules/recurring", json=payload)
        
        assert response.status_code == 201, response.text
        schedules = response.json()
        assert len(schedules) >= 4
        assert all(s["doctor_id"] == str(mock_doctor_user.doctor_id) for s in schedules)

    def test_leave_request_approve_flow(self, client: TestClient, mock_doctor_user: Doctor, mock_admin_user: Admin, db_session: Session):
        """
        Test Case 2: The full leave request and approval flow.
        """
        schedule_date = date.today() + timedelta(days=10)
        create_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": schedule_date.isoformat(),
            "time_period": "afternoon", "max_patients": 10
        }
        
        # --- Step 1: Admin creates a single schedule ---
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=create_payload)
        assert create_response.status_code == 201, create_response.text
        schedule_id = create_response.json()["schedule_id"]

        # --- Step 2: Doctor requests leave ---
        leave_payload = {"date": schedule_date.isoformat(), "time_period": "afternoon", "reason": "Personal matters"}
        with as_user(mock_doctor_user, "doctor"):
            leave_response = client.post("/api/v1/doctor-schedules/me/leave-requests", json=leave_payload)
        assert leave_response.status_code == 201, leave_response.text
        
        # --- Step 3 & 4: Admin lists and approves ---
        with as_user(mock_admin_user, "admin"):
            pending_list_response = client.get("/api/v1/admin/leave-requests")
            assert pending_list_response.status_code == 200
            assert any(req["schedule_id"] == schedule_id for req in pending_list_response.json())

            approve_response = client.put(f"/api/v1/admin/leave-requests/{schedule_id}/approve")
        assert approve_response.status_code == 200, approve_response.text
        
        # Verify final state
        schedule_in_db = db_session.query(Schedule).filter(Schedule.schedule_id == schedule_id).first()
        assert schedule_in_db.status == "leave_approved"
        assert db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == schedule_id).first() is None

    def test_leave_request_reject_flow(self, client: TestClient, mock_doctor_user: Doctor, mock_admin_user: Admin, db_session: Session):
        """
        Test Case 3: The full leave request and rejection flow.
        """
        schedule_date = date.today() + timedelta(days=20)
        create_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id), "date": schedule_date.isoformat(),
            "time_period": "night", "max_patients": 10
        }
        
        # Admin creates schedule
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=create_payload)
        assert create_response.status_code == 201, create_response.text
        schedule_id = create_response.json()["schedule_id"]
        
        # Doctor requests leave
        leave_payload = {"date": schedule_date.isoformat(), "time_period": "night", "reason": "Conference"}
        with as_user(mock_doctor_user, "doctor"):
            leave_response = client.post("/api/v1/doctor-schedules/me/leave-requests", json=leave_payload)
        assert leave_response.status_code == 201, leave_response.text

        # Admin rejects
        with as_user(mock_admin_user, "admin"):
            reject_response = client.put(f"/api/v1/admin/leave-requests/{schedule_id}/reject")
        assert reject_response.status_code == 200, reject_response.text
        
        schedule_in_db = db_session.query(Schedule).filter(Schedule.schedule_id == schedule_id).first()
        assert schedule_in_db.status == "available"

    def test_approve_leave_with_bookings_fails(self, client: TestClient, mock_doctor_user: Doctor, mock_admin_user: Admin, mock_patient_user: Patient, db_session: Session):
        """
        Test Case 4: Admin cannot approve leave for a schedule with patient bookings.
        The test now manually creates the leave request to isolate and test the admin approval logic,
        as the doctor-facing endpoint correctly blocks this scenario earlier.
        """
        schedule_date = date.today() + timedelta(days=30)
        
        # Step 1: Admin creates schedule
        with as_user(mock_admin_user, "admin"):
            create_payload = {"doctor_id": str(mock_doctor_user.doctor_id), "date": schedule_date.isoformat(), "time_period": "morning", "max_patients": 10}
            create_response = client.post("/api/v1/schedules/", json=create_payload)
        assert create_response.status_code == 201, create_response.text
        schedule_json = create_response.json()
        schedule_id_str = schedule_json["schedule_id"]

        # Step 2: Patient books an appointment
        booking_payload = {"doctor_id": str(mock_doctor_user.doctor_id), "date": schedule_date.isoformat(), "time_period": "morning"}
        with as_user(mock_patient_user, "patient"):
            booking_response = client.post("/api/v1/patient/appointments", json=booking_payload)
        assert booking_response.status_code == 201, booking_response.text

        # Step 3: Manually create the leave request state to test admin-side validation
        # This is because the doctor-side endpoint correctly prevents this.
        schedule_in_db = db_session.query(Schedule).filter(Schedule.schedule_id == schedule_id_str).first()
        assert schedule_in_db is not None
        
        # Manually create LeaveRequest and update Schedule status
        leave_request = LeaveRequest(
            schedule_id=schedule_id_str,
            doctor_id=str(mock_doctor_user.doctor_id),
            reason="Feeling unwell"
        )
        db_session.add(leave_request)
        
        schedule_in_db.status = 'leave_pending'
        db_session.add(schedule_in_db)
        db_session.commit()

        # Step 4: Admin tries to approve, which should fail
        with as_user(mock_admin_user, "admin"):
            approve_response = client.put(f"/api/v1/admin/leave-requests/{schedule_id_str}/approve")
        
        assert approve_response.status_code == 409, approve_response.text
        assert "Cannot approve leave for a schedule with existing bookings" in approve_response.json()["detail"]
