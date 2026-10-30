import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch, MagicMock
from datetime import date, timedelta
import uuid
from contextlib import contextmanager

from app.main import app
from app.models.doctor import Doctor
from app.models.admin import Admin
from app.models.patient import Patient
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

class TestNotificationFlows:
    """
    Integration tests for notification and email sending flows.
    """

    @pytest.fixture(autouse=True)
    def setup_users(self, db_session: Session, mock_doctor_user: Doctor, mock_admin_user: Admin, mock_patient_user: Patient):
        """Add users to the DB for the tests."""
        db_session.add(mock_doctor_user)
        db_session.add(mock_admin_user)
        db_session.add(mock_patient_user)
        db_session.commit()

    @pytest.fixture
    def schedule_for_booking(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor) -> dict:
        """Creates a schedule for the mock doctor for a future date."""
        future_date = date.today() + timedelta(days=5)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "date": future_date.isoformat(),
            "time_period": "afternoon",
            "max_patients": 5
        }
        with as_user(mock_admin_user, "admin"):
            response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert response.status_code == 201
        return response.json()

    @patch('app.services.appointment_service.email_sender.send_appointment_confirmation')
    def test_appointment_booking_sends_confirmation_email(
        self,
        mock_send_email: MagicMock,
        client: TestClient,
        mock_patient_user: Patient,
        mock_doctor_user: Doctor,
        schedule_for_booking: dict,
        db_session: Session
    ):
        """
        Tests that booking an appointment successfully triggers a confirmation email.
        """
        appointment_payload = {
            "doctor_id": schedule_for_booking["doctor_id"],
            "date": schedule_for_booking["date"],
            "time_period": schedule_for_booking["time_period"]
        }
        
        with as_user(mock_patient_user, "patient"):
            response = client.post("/api/v1/patient/appointments", json=appointment_payload)
        
        assert response.status_code == 201
        
        mock_send_email.assert_called_once()
        
        call_args, call_kwargs = mock_send_email.call_args
        assert call_kwargs['recipient_email'] == mock_patient_user.email
        appointment_details = call_kwargs['appointment_details']
        assert appointment_details['patient_name'] == mock_patient_user.name
        assert appointment_details['doctor_name'] == mock_doctor_user.name
        assert appointment_details['date'] == schedule_for_booking["date"]

    @patch('app.api.routers.auth.email_sender.send_password_reset_email')
    def test_password_reset_sends_email(
        self,
        mock_send_email: MagicMock,
        client: TestClient,
        mock_patient_user: Patient,
        db_session: Session
    ):
        """
        Tests that requesting a password reset triggers a password reset email.
        """
        db_session.add(mock_patient_user)
        db_session.commit()

        password_reset_payload = {"email": mock_patient_user.email}

        response = client.post("/api/v1/auth/forgot-password", json=password_reset_payload)

        assert response.status_code == 200
        assert "a password reset link has been sent" in response.json()["message"]

        mock_send_email.assert_called_once()
        
        call_args, call_kwargs = mock_send_email.call_args
        assert call_args[0] == mock_patient_user.email
        assert isinstance(call_args[1], str)

    @patch('app.api.routers.auth.email_sender.send_verification_email')
    def test_patient_registration_sends_verification_email(
        self,
        mock_send_email: MagicMock,
        client: TestClient,
        db_session: Session
    ):
        """
        Tests that patient registration successfully triggers a verification email.
        """
        # Generate a unique email for a new patient
        new_patient_email = f"newpatient_{uuid.uuid4().hex}@test.com"
        patient_payload = {
            "email": new_patient_email,
            "password": "testpassword",
            "name": "New Patient",
            "dob": "1990-01-01",
            "phone": "0912345678",
            "card_number": "CARD12345678"
        }

        # Action: New patient registers
        response = client.post("/api/v1/auth/register/patient", json=patient_payload)

        # Assertions
        assert response.status_code == 201
        assert response.json()["email"] == new_patient_email
        assert response.json()["is_verified"] is False
        
        # Verify that the email sending function was called
        mock_send_email.assert_called_once()
        
        # Verify the call arguments
        call_args, call_kwargs = mock_send_email.call_args
        assert call_args[0] == new_patient_email
        assert isinstance(call_args[1], str) # OTP should be a string

    @patch('app.api.routers.auth.email_sender.send_verification_email')
    def test_resend_verification_email(
        self,
        mock_send_email: MagicMock,
        client: TestClient,
        db_session: Session
    ):
        """
        Tests that an unverified patient can request a resend of the verification email.
        """
        # 1. Register a new patient (unverified)
        new_patient_email = f"resendpatient_{uuid.uuid4().hex}@test.com"
        patient_payload = {
            "email": new_patient_email,
            "password": "testpassword",
            "name": "Resend Patient",
            "dob": "1990-01-01",
            "phone": "0912345678",
            "card_number": "CARD12345679"
        }
        client.post("/api/v1/auth/register/patient", json=patient_payload)
        mock_send_email.reset_mock() # Reset mock call count from initial registration

        # 2. Request to resend verification email
        resend_payload = {"email": new_patient_email}
        response = client.post("/api/v1/auth/resend-verification-email", json=resend_payload)

        # Assertions
        assert response.status_code == 200
        assert "Verification email resent successfully" in response.json()["message"]

        # Verify that the email sending function was called again
        mock_send_email.assert_called_once()
        
        # Verify the call arguments
        call_args, call_kwargs = mock_send_email.call_args
        assert call_args[0] == new_patient_email
        assert isinstance(call_args[1], str) # OTP should be a string