import pytest
from unittest.mock import MagicMock, patch, PropertyMock, ANY
import uuid
from datetime import datetime, date

from app.main import app
from app.api.dependencies import get_current_user
from app.models import Admin, Doctor, Patient
from app.crud import crud_user, crud_doctor, crud_admin

# --- Reusable Mock Factories ---

def create_mock_patient(patient_id, name="Patient Test", email="patient@example.com"):
    mock = MagicMock(spec=Patient)
    mock.patient_id = patient_id
    mock.name = name
    mock.email = email
    mock.phone = "0912345678"
    mock.dob = date(1990, 1, 1)
    mock.card_number = "A123456789"
    mock.created_at = datetime(2023, 1, 1)
    mock.suspended_until = None
    mock.is_verified = True
    return mock

def create_mock_doctor(doctor_id, name="Dr. Test", email="doctor@example.com"):
    mock = MagicMock(spec=Doctor)
    mock.doctor_id = doctor_id
    mock.name = name
    mock.email = email
    mock.specialty = "Cardiology"
    mock.doctor_login_id = "doc_test"
    mock.created_at = datetime(2023, 1, 1)
    return mock

def create_mock_admin(admin_id, name="Admin Test", email="admin@example.com"):
    mock = MagicMock(spec=Admin)
    mock.admin_id = admin_id
    mock.name = name
    mock.email = email
    mock.account_username = "admin_test"
    mock.is_system_admin = False
    mock.department = "General"
    mock.created_at = datetime(2023, 1, 1)
    return mock

# --- Pytest Fixtures for Mocks ---

@pytest.fixture
def mock_patient_user_data():
    patient_id = uuid.uuid4()
    return {
        "user_id": patient_id,
        "role": "patient",
        "user_obj": create_mock_patient(patient_id)
    }

@pytest.fixture
def mock_doctor_user_data():
    doctor_id = uuid.uuid4()
    return {
        "user_id": doctor_id,
        "role": "doctor",
        "user_obj": create_mock_doctor(doctor_id)
    }

@pytest.fixture
def mock_admin_user_data():
    admin_id = uuid.uuid4()
    return {
        "user_id": admin_id,
        "role": "admin",
        "user_obj": create_mock_admin(admin_id)
    }

@pytest.fixture
def mock_unknown_role_user_data():
    user_id = uuid.uuid4()
    return {
        "user_id": user_id,
        "role": "unknown",
        "user_obj": MagicMock(id=user_id, role="unknown")
    }

# --- Test Cases ---

def test_read_users_me_patient_success(client, mock_patient_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_patient_user_data
    response = client.get("/api/v1/profile/me")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == mock_patient_user_data["user_obj"].name
    assert data["email"] == mock_patient_user_data["user_obj"].email
    assert data["patient_id"] == str(mock_patient_user_data["user_id"])
    del app.dependency_overrides[get_current_user]

def test_read_users_me_doctor_success(client, mock_doctor_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_doctor_user_data
    response = client.get("/api/v1/profile/me")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == mock_doctor_user_data["user_obj"].name
    assert data["specialty"] == mock_doctor_user_data["user_obj"].specialty
    assert data["doctor_id"] == str(mock_doctor_user_data["user_id"])
    del app.dependency_overrides[get_current_user]

def test_read_users_me_admin_success(client, mock_admin_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_admin_user_data
    response = client.get("/api/v1/profile/me")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == mock_admin_user_data["user_obj"].name
    assert data["email"] == mock_admin_user_data["user_obj"].email
    assert data["admin_id"] == str(mock_admin_user_data["user_id"])
    del app.dependency_overrides[get_current_user]

def test_read_users_me_unknown_role(client, mock_unknown_role_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_unknown_role_user_data
    response = client.get("/api/v1/profile/me")
    assert response.status_code == 400
    assert "Unknown user role" in response.json()["detail"]
    del app.dependency_overrides[get_current_user]

@patch('app.crud.crud_profile.update_patient_profile')
def test_update_users_me_patient_success(mock_update_patient_profile, client, mock_patient_user_data, db_session):
    app.dependency_overrides[get_current_user] = lambda: mock_patient_user_data
    
    updated_patient = create_mock_patient(mock_patient_user_data["user_id"], name="Patient Updated", email="patient_updated@example.com")
    mock_update_patient_profile.return_value = updated_patient
    
    update_data = {"name": "Patient Updated", "email": "patient_updated@example.com"}
    response = client.put("/api/v1/profile/me", json=update_data)
    
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["name"] == "Patient Updated"
    assert data["email"] == "patient_updated@example.com"
    mock_update_patient_profile.assert_called_once_with(
        db_session,
        patient_id=mock_patient_user_data["user_obj"].patient_id,
        patient_in=ANY
    )

@patch('app.crud.crud_profile.update_doctor_profile')
def test_update_users_me_doctor_success(mock_update_doctor_profile, client, mock_doctor_user_data, db_session):
    app.dependency_overrides[get_current_user] = lambda: mock_doctor_user_data
    
    updated_doctor = create_mock_doctor(mock_doctor_user_data["user_id"], name="Dr. Updated")
    mock_update_doctor_profile.return_value = updated_doctor
    
    update_data = {"name": "Dr. Updated", "email": "doctor@example.com"}
    response = client.put("/api/v1/profile/me", json=update_data)

    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Dr. Updated"
    mock_update_doctor_profile.assert_called_once_with(
        db_session,
        doctor_id=mock_doctor_user_data["user_obj"].doctor_id,
        doctor_in=ANY
    )

@patch('app.crud.crud_profile.update_admin_profile')
def test_update_users_me_admin_success(mock_update_admin_profile, client, mock_admin_user_data, db_session):
    app.dependency_overrides[get_current_user] = lambda: mock_admin_user_data
    
    updated_admin = create_mock_admin(mock_admin_user_data["user_id"], name="Admin Updated")
    mock_update_admin_profile.return_value = updated_admin
    
    update_data = {"name": "Admin Updated", "email": "admin@example.com"}
    response = client.put("/api/v1/profile/me", json=update_data)
    
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Admin Updated"
    mock_update_admin_profile.assert_called_once_with(
        db_session,
        admin_id=mock_admin_user_data["user_obj"].admin_id,
        admin_in=ANY
    )

@patch('app.crud.crud_profile.update_patient_profile')
def test_update_users_me_patient_validation_error(mock_update_patient_profile, client, mock_patient_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_patient_user_data
    update_data = {"invalid_field": "value"}
    response = client.put("/api/v1/profile/me", json=update_data)
    assert response.status_code == 400
    assert "detail" in response.json()
    assert isinstance(response.json()["detail"], list)
    assert len(response.json()["detail"]) > 0 # Assert that there are some validation errors
    mock_update_patient_profile.assert_not_called()
    del app.dependency_overrides[get_current_user]

@patch('app.crud.crud_profile.update_patient_profile', side_effect=Exception("Database error"))
def test_update_users_me_patient_crud_exception(mock_update_patient_profile, client, mock_patient_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_patient_user_data
    update_data = {"name": "Patient Updated"}
    response = client.put("/api/v1/profile/me", json=update_data)
    assert response.status_code == 500
    assert "An internal error occurred." in response.json()["detail"]
    mock_update_patient_profile.assert_called_once()

def test_update_users_me_unknown_role(client, mock_unknown_role_user_data):
    app.dependency_overrides[get_current_user] = lambda: mock_unknown_role_user_data
    update_data = {"name": "Unknown User"}
    response = client.put("/api/v1/profile/me", json=update_data)
    assert response.status_code == 400
    assert "Unknown user role" in response.json()["detail"]
    del app.dependency_overrides[get_current_user]
