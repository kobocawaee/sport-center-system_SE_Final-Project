import pytest
from starlette.testclient import TestClient
from starlette import status
from app.models.doctor import Doctor
from app.core.security import get_password_hash, verify_password
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user # To override for pre_created_doctor
import uuid


@pytest.fixture
def doctor_credentials():
    return {
        "doctor_login_id": "doc_test_1",
        "password": "supersecretpassword",
        "name": "Dr. Alice Smith",
        "specialty": "Pediatrics",
        "email": "alice.smith@example.com"
    }

@pytest.fixture
def pre_created_doctor(db_session: Session, doctor_credentials):
    """
    Fixture to create and persist a doctor in the database directly.
    """
    hashed_password = get_password_hash(doctor_credentials["password"])
    doctor = Doctor(
        doctor_id=str(uuid.uuid4()),
        doctor_login_id=doctor_credentials["doctor_login_id"],
        password_hash=hashed_password,
        name=doctor_credentials["name"],
        specialty=doctor_credentials["specialty"],
        email=doctor_credentials["email"]
    )
    db_session.add(doctor)
    db_session.commit()
    db_session.refresh(doctor)
    return doctor


def test_doctor_login_happy_path(client: TestClient, pre_created_doctor: Doctor, doctor_credentials):
    """
    Test a doctor's successful login and token retrieval.
    """
    login_data = {
        "username": doctor_credentials["doctor_login_id"],
        "password": doctor_credentials["password"],
    }
    response = client.post("/api/v1/auth/token", data=login_data)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_doctor_view_schedule_permission(client: TestClient, pre_created_doctor: Doctor, doctor_credentials):
    """
    Test a doctor can access their schedule endpoint with a valid token.
    """
    # 1. Log in the doctor to get a token
    login_data = {
        "username": doctor_credentials["doctor_login_id"],
        "password": doctor_credentials["password"],
    }
    login_response = client.post("/api/v1/auth/token", data=login_data)
    assert login_response.status_code == status.HTTP_200_OK
    doctor_token = login_response.json()["access_token"]

    # 2. Access the schedule endpoint with the token
    headers = {"Authorization": f"Bearer {doctor_token}"}
    response = client.get("/api/v1/doctor-schedules/me/schedules", headers=headers)

    # Assuming a successful response means they have permission to view schedules.
    # The actual content of the schedule is not part of this specific test's scope.
    assert response.status_code == status.HTTP_200_OK


def test_doctor_login_incorrect_password(client: TestClient, pre_created_doctor: Doctor, doctor_credentials):
    """
    Test doctor login with an incorrect password.
    """
    login_data = {
        "username": doctor_credentials["doctor_login_id"],
        "password": "wrong_password",
    }
    response = client.post("/api/v1/auth/token", data=login_data)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Incorrect username or password" in response.json()["detail"]
