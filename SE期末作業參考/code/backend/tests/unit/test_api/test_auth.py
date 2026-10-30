import pytest
from unittest.mock import patch, MagicMock
from uuid import uuid4
from datetime import datetime, timedelta, timezone, date

from fastapi import HTTPException
from app.models.patient import Patient

@pytest.fixture
def full_patient_payload():
    """A complete, valid payload for creating a patient."""
    return {
        "patient_id": str(uuid4()),
        "card_number": f"P{uuid4().hex[:9]}",
        "name": "Test Patient",
        "password_hash": "a_very_secure_hash",
        "dob": date(1990, 5, 15),
        "phone": "0912345678",
        "email": f"test.patient.{uuid4().hex[:6]}@example.com",
        "created_at": datetime.now(timezone.utc)
    }

# --- Test Suite for /token endpoint ---
class TestLogin:
    @patch('app.api.routers.auth.crud_user.authenticate_user')
    @patch('app.api.routers.auth.security.create_access_token')
    def test_login_success_verified_patient(self, mock_create_token, mock_authenticate, client, full_patient_payload):
        payload = full_patient_payload.copy()
        payload['is_verified'] = True
        mock_patient = Patient(**payload)
        mock_authenticate.return_value = (mock_patient, "patient")
        mock_create_token.return_value = "fake-access-token"
        response = client.post("/api/v1/auth/token", data={"username": "test@patient.com", "password": "password"})
        assert response.status_code == 200
        assert response.json()["access_token"] == "fake-access-token"

    @patch('app.api.routers.auth.crud_user.authenticate_user')
    def test_login_unverified_patient(self, mock_authenticate, client, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, is_verified=False)
        mock_authenticate.return_value = (mock_patient, "patient")
        response = client.post("/api/v1/auth/token", data={"username": "unverified@patient.com", "password": "password"})
        assert response.status_code == 403

    @patch('app.api.routers.auth.crud_user.authenticate_user')
    def test_login_incorrect_credentials(self, mock_authenticate, client):
        mock_authenticate.return_value = None
        response = client.post("/api/v1/auth/token", data={"username": "wrong@user.com", "password": "wrongpassword"})
        assert response.status_code == 401

    @patch('app.api.routers.auth.crud_user.authenticate_user')
    @patch('app.api.routers.auth.security.create_access_token')
    def test_login_success_admin(self, mock_create_token, mock_authenticate, client):
        admin_id = str(uuid4())
        mock_admin = MagicMock(admin_id=admin_id, is_system_admin=True, department="IT")
        mock_authenticate.return_value = (mock_admin, "admin")
        mock_create_token.return_value = "fake-admin-token"
        response = client.post("/api/v1/auth/token", data={"username": "admin_user", "password": "password"})
        assert response.status_code == 200
        assert response.json()["access_token"] == "fake-admin-token"
        mock_create_token.assert_called_once()
        # Verify token_data content
        token_data_arg = mock_create_token.call_args[0][0]
        assert token_data_arg["sub"] == admin_id
        assert token_data_arg["role"] == "admin"
        assert token_data_arg["is_system_admin"] is True
        assert token_data_arg["department"] == "IT"


    @patch('app.api.routers.auth.crud_user.authenticate_user')
    @patch('app.api.routers.auth.security.create_access_token')
    def test_login_success_doctor(self, mock_create_token, mock_authenticate, client):
        doctor_id = str(uuid4())
        mock_doctor = MagicMock(doctor_id=doctor_id, specialty="General") # Doctor model might have specialty
        mock_authenticate.return_value = (mock_doctor, "doctor")
        mock_create_token.return_value = "fake-doctor-token"
        response = client.post("/api/v1/auth/token", data={"username": "doctor_user", "password": "password"})
        assert response.status_code == 200
        assert response.json()["access_token"] == "fake-doctor-token"
        mock_create_token.assert_called_once()
        # Verify token_data content (no specialty field for doctors in current auth.py)
        token_data_arg = mock_create_token.call_args[0][0]
        assert token_data_arg["sub"] == doctor_id
        assert token_data_arg["role"] == "doctor"
        assert "specialty" not in token_data_arg # Assuming no specialty is added to token for doctors


# --- Test Suite for Registration & Verification ---
class TestRegistrationVerification:
    @patch('app.api.routers.auth.email_sender.send_verification_email')
    @patch('app.api.routers.auth.crud_user.create_patient')
    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_register_patient_success(self, mock_get_email, mock_create_patient, mock_send_email, client, full_patient_payload):
        mock_get_email.return_value = None
        api_payload = {
            "card_number": full_patient_payload["card_number"],
            "name": full_patient_payload["name"],
            "password": "newpassword",
            "dob": full_patient_payload["dob"].isoformat(),
            "phone": full_patient_payload["phone"],
            "email": full_patient_payload["email"],
        }
        mock_patient_return = Patient(**full_patient_payload, is_verified=False)
        mock_create_patient.return_value = mock_patient_return
        
        response = client.post("/api/v1/auth/register/patient", json=api_payload)
        
        assert response.status_code == 201
        assert response.json()["name"] == "Test Patient"

    @patch('app.api.routers.auth.crud_user.create_patient')
    def test_register_patient_email_exists(self, mock_create_patient, client, full_patient_payload):
        mock_create_patient.side_effect = HTTPException(status_code=400, detail="Email already registered")
        patient_payload = { "card_number": "P123456789", "name": "New Patient", "password": "newpassword", "dob": "1990-01-01", "phone": "0987654321", "email": "existing@example.com"}
        response = client.post("/api/v1/auth/register/patient", json=patient_payload)
        assert response.status_code == 400

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_verify_email_success(self, mock_get_email, client, db_session, full_patient_payload):
        otp = "123456"
        payload = full_patient_payload.copy()
        # Ensure the mock patient returned by the CRUD function has an aware datetime
        mock_patient = Patient(**payload, verification_code=otp, code_expires_at=datetime.now(timezone.utc) + timedelta(minutes=5))
        mock_get_email.return_value = mock_patient
        
        response = client.post("/api/v1/auth/verify-email", json={"email": mock_patient.email, "otp": otp})
        
        assert response.status_code == 200
        assert mock_patient.is_verified is True
    

    @patch('app.api.routers.auth.datetime')
    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_verify_email_expired_code(self, mock_get_email, mock_datetime_patch, client, full_patient_payload):
        now = datetime.now(timezone.utc)
        expired_time = now - timedelta(minutes=1) # Keep it aware
        mock_datetime_patch.now.return_value = now
        
        mock_patient = Patient(**full_patient_payload, verification_code="123456", code_expires_at=expired_time)
        mock_get_email.return_value = mock_patient
        
        response = client.post("/api/v1/auth/verify-email", json={"email": "test@test.com", "otp": "123456"})
        assert response.status_code == 400

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_resend_verification_patient_not_found(self, mock_get_email, client):
        mock_get_email.return_value = None
        response = client.post("/api/v1/auth/resend-verification-email", json={"email": "notfound@example.com"})
        assert response.status_code == 404
        assert "Patient not found with this email" in response.json()["detail"]

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_resend_verification_patient_already_verified(self, mock_get_email, client, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, is_verified=True)
        mock_get_email.return_value = mock_patient
        response = client.post("/api/v1/auth/resend-verification-email", json={"email": mock_patient.email})
        assert response.status_code == 400
        assert "Email already verified" in response.json()["detail"]

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_verify_email_patient_not_found(self, mock_get_email, client):
        mock_get_email.return_value = None
        response = client.post("/api/v1/auth/verify-email", json={"email": "notfound@example.com", "otp": "123456"})
        assert response.status_code == 404
        assert "Patient not found with this email" in response.json()["detail"]

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_verify_email_patient_already_verified(self, mock_get_email, client, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, is_verified=True)
        mock_get_email.return_value = mock_patient
        response = client.post("/api/v1/auth/verify-email", json={"email": mock_patient.email, "otp": "123456"})
        assert response.status_code == 400
        assert "Email already verified" in response.json()["detail"]

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_verify_email_invalid_code(self, mock_get_email, client, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, verification_code="correct_code", code_expires_at=datetime.now(timezone.utc) + timedelta(minutes=5))
        mock_get_email.return_value = mock_patient
        response = client.post("/api/v1/auth/verify-email", json={"email": mock_patient.email, "otp": "wrong_code"})
        assert response.status_code == 400
        assert "Invalid verification code" in response.json()["detail"]

    @patch('app.api.routers.auth.email_sender.send_verification_email')
    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_resend_verification_email_success(self, mock_get_email, mock_send_email, client, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, is_verified=False, verification_code="old_otp", code_expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)) # Unverified, expired code
        mock_get_email.return_value = mock_patient
        
        response = client.post("/api/v1/auth/resend-verification-email", json={"email": mock_patient.email})
        
        assert response.status_code == 200
        assert "Verification email resent successfully." in response.json()["message"]
        mock_send_email.assert_called_once()
        # Verify that the patient's verification code and expiry were updated
        assert mock_patient.verification_code != "old_otp"

# --- Test Suite for Password Reset ---
class TestPasswordReset:
    @patch('app.api.routers.auth.email_sender.send_password_reset_email')
    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_forgot_password_user_found(self, mock_get_email, mock_send_email, client, db_session, full_patient_payload):
        mock_patient = Patient(**full_patient_payload)
        mock_get_email.return_value = mock_patient
        
        response = client.post("/api/v1/auth/forgot-password", json={"email": mock_patient.email})
        
        assert response.status_code == 200
        mock_send_email.assert_called_once()
    

    @patch('app.api.routers.auth.crud_user.get_patient_by_email_specific')
    def test_forgot_password_user_not_found(self, mock_get_email, client, db_session):
        mock_get_email.return_value = None
        with patch.object(db_session, 'commit') as mock_commit:
            response = client.post("/api/v1/auth/forgot-password", json={"email": "notfound@user.com"})
            assert response.status_code == 200
            mock_commit.assert_not_called()
    

    @patch('app.api.routers.auth.security.get_password_hash')
    @patch('app.api.routers.auth.crud_user.get_patient_by_reset_token')
    def test_reset_password_success(self, mock_get_patient, mock_get_hash, client, db_session, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, reset_password_token="valid-token", reset_token_expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)))
        mock_get_patient.return_value = mock_patient
        mock_get_hash.return_value = "new-hashed-password"
    
        payload = {"token": "valid-token", "password": "new-strong-password"}
        response = client.post("/api/v1/auth/reset-password", json=payload)
    
        assert response.status_code == 200
        assert mock_patient.password_hash == "new-hashed-password"
        
    @patch('app.api.routers.auth.crud_user.get_patient_by_reset_token')
    def test_reset_password_invalid_token(self, mock_get_patient, client):
        mock_get_patient.return_value = None
        payload = {"token": "invalid-token", "password": "new-strong-password"}
        response = client.post("/api/v1/auth/reset-password", json=payload)
        assert response.status_code == 400

    @patch('app.api.routers.auth.crud_user.get_patient_by_reset_token')
    def test_reset_password_too_short(self, mock_get_patient, client, full_patient_payload):
        mock_patient = Patient(**full_patient_payload, reset_password_token="valid-token", reset_token_expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)))
        mock_get_patient.return_value = mock_patient # Patient found but password will be too short
        payload = {"token": "valid-token", "password": "short"} # Password less than 6 characters
        response = client.post("/api/v1/auth/reset-password", json=payload)
        assert response.status_code == 400
        assert "Password must be at least 6 characters long." in response.json()["detail"]