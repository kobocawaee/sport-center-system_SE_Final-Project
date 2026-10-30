import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date

from app.models.patient import Patient
from app.core.security import get_password_hash

@pytest.fixture
def patient_credentials():
    """Provides credentials for a test patient."""
    return {
        "card_number": f"ID{uuid.uuid4().hex[:8].upper()}",
        "password": "old_secure_password123",
        "name": "Test Patient",
        "email": f"test.patient_{uuid.uuid4().hex[:6]}@example.com",
        "phone": "1234567890",
        "dob": date(1990, 1, 1)
    }

@pytest.fixture
def pre_created_patient(db_session: Session, patient_credentials):
    """Creates and persists a patient in the database."""
    hashed_password = get_password_hash(patient_credentials["password"])
    patient = Patient(
        patient_id=str(uuid.uuid4()),
        card_number=patient_credentials["card_number"],
        password_hash=hashed_password,
        name=patient_credentials["name"],
        email=patient_credentials["email"],
        phone=patient_credentials["phone"],
        dob=patient_credentials["dob"],
        is_verified=True
    )
    db_session.add(patient)
    db_session.commit()
    db_session.refresh(patient)
    return patient

def test_password_reset_flow(client: TestClient, db_session: Session, pre_created_patient: Patient, patient_credentials):
    """
    Tests the full password reset flow:
    1. Request a password reset.
    2. Retrieve the reset token from the database.
    3. Use the token to set a new password.
    4. Verify the old password fails and the new one succeeds.
    """
    # === 1. Request Password Reset ===
    response = client.post("/api/v1/auth/forgot-password", json={"email": pre_created_patient.email})
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"message": "If an account with this email exists, a password reset link has been sent."}

    # === 2. Retrieve Reset Token from DB ===
    db_session.refresh(pre_created_patient)
    reset_token = pre_created_patient.reset_password_token
    assert reset_token is not None, "Password reset token was not generated in the database."

    # === 3. Execute Password Reset ===
    new_password = "new_super_secure_password456"
    reset_response = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "password": new_password}
    )
    assert reset_response.status_code == status.HTTP_200_OK
    assert reset_response.json() == {"message": "Password has been reset successfully."}

    # Verify token is cleared after use
    db_session.refresh(pre_created_patient)
    assert pre_created_patient.reset_password_token is None, "Reset token was not cleared after use."
    
    # === 4. Verify Old and New Passwords ===
    login_data_old_password = {
        "username": patient_credentials["email"],
        "password": patient_credentials["password"], # Old password
    }
    old_login_response = client.post("/api/v1/auth/token", data=login_data_old_password)
    assert old_login_response.status_code == status.HTTP_401_UNAUTHORIZED, "Login with old password should fail."

    # --- Verify New Password ---
    login_data_new_password = {
        "username": patient_credentials["email"],
        "password": new_password, # New password
    }
    new_login_response = client.post("/api/v1/auth/token", data=login_data_new_password)
    assert new_login_response.status_code == status.HTTP_200_OK, "Login with new password should succeed."
    token_data = new_login_response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"
