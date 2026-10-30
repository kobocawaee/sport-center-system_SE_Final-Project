import pytest
from starlette.testclient import TestClient
from starlette import status
from datetime import date
from app.models.patient import Patient
from app.core.security import verify_password


@pytest.fixture
def patient_data():
    """Fixture to provide consistent patient registration data."""
    return {
        "name": "Test Patient",
        "dob": "1990-01-01",
        "phone": "0912345678",
        "email": "test@example.com",
        "card_number": "CARD123456",
        "password": "securepassword123",
    }


def test_patient_registration(client: TestClient, db_session, patient_data):
    """
    Test the patient registration flow.
    - POST /auth/register
    - Verify 201 Created and database entry.
    """
    response = client.post("/api/v1/auth/register/patient", json=patient_data)

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert "patient_id" in data
    assert data["name"] == patient_data["name"]
    assert data["email"] == patient_data["email"]

    # Verify database entry
    patient_in_db = db_session.query(Patient).filter(Patient.email == patient_data["email"]).first()
    assert patient_in_db is not None
    assert patient_in_db.name == patient_data["name"]
    assert patient_in_db.dob == date(1990, 1, 1)  # Ensure date conversion
    assert patient_in_db.phone == patient_data["phone"]
    assert patient_in_db.card_number == patient_data["card_number"]
    assert verify_password(patient_data["password"], patient_in_db.password_hash)


def test_patient_login(client: TestClient, db_session, patient_data):
    """
    Test the patient login flow.
    - First, register a patient.
    - Then, POST /auth/login.
    - Verify 200 OK and access_token.
    """
    client.post("/api/v1/auth/register/patient", json=patient_data)

    # Retrieve OTP from the database
    patient_in_db = db_session.query(Patient).filter(Patient.email == patient_data["email"]).first()
    assert patient_in_db is not None
    otp = patient_in_db.verification_code
    assert otp is not None

    # Verify email
    verify_payload = {"email": patient_data["email"], "otp": otp}
    verify_response = client.post("/api/v1/auth/verify-email", json=verify_payload)
    assert verify_response.status_code == status.HTTP_200_OK
    assert "Email verified successfully" in verify_response.json()["message"]

    login_data = {
        "username": patient_data["email"],
        "password": patient_data["password"],
    }
    response = client.post("/api/v1/auth/token", data=login_data)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_patient_profile_access(client: TestClient, db_session, patient_data):
    """
    Test patient profile access after login.
    - Register and log in a patient to get an access token.
    - Use the token to call GET /users/me.
    - Verify 200 OK and matching profile data.
    """
    # Register the patient
    client.post("/api/v1/auth/register/patient", json=patient_data)

    # Retrieve OTP from the database
    patient_in_db = db_session.query(Patient).filter(Patient.email == patient_data["email"]).first()
    assert patient_in_db is not None
    otp = patient_in_db.verification_code
    assert otp is not None

    # Verify email
    verify_payload = {"email": patient_data["email"], "otp": otp}
    verify_response = client.post("/api/v1/auth/verify-email", json=verify_payload)
    assert verify_response.status_code == status.HTTP_200_OK
    assert "Email verified successfully" in verify_response.json()["message"]

    # Log in to get a token
    login_data = {
        "username": patient_data["email"],
        "password": patient_data["password"],
    }
    login_response = client.post("/api/v1/auth/token", data=login_data)
    token = login_response.json()["access_token"]

    # Access profile
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/profile/me", headers=headers)

    assert response.status_code == status.HTTP_200_OK
    profile_data = response.json()
    assert profile_data["email"] == patient_data["email"]
    assert profile_data["name"] == patient_data["name"]
    assert profile_data["phone"] == patient_data["phone"]
    assert profile_data["card_number"] == patient_data["card_number"]
    # Note: dob might be returned as string, need to handle format if strict comparison is needed
    assert profile_data["dob"] == patient_data["dob"]


def test_patient_duplicate_registration(client: TestClient, db_session, patient_data):
    """
    Test attempting to register with an already used email.
    - Register a patient successfully.
    - Attempt to register another patient with the same email.
    - Verify 400 Bad Request or 409 Conflict.
    """
    # First successful registration
    response_first = client.post("/api/v1/auth/register/patient", json=patient_data)
    assert response_first.status_code == status.HTTP_201_CREATED

    # Attempt duplicate registration
    response_second = client.post("/api/v1/auth/register/patient", json=patient_data)

    # Assuming 400 Bad Request for duplicate email, adjust if API returns 409 Conflict
    assert response_second.status_code == status.HTTP_400_BAD_REQUEST
    assert "email already registered" in response_second.json()["detail"].lower()
