import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch, ANY
from sqlalchemy.orm import Session
import uuid
from datetime import datetime, date

# Assuming main.py is in the backend/app directory
from app.main import app
from app.api.dependencies import get_db, get_current_user
from app.schemas.profile import (
    PatientProfileUpdate,
    DoctorProfileUpdate,
    AdminProfileUpdate,
    PatientProfileResponse,
    DoctorProfileResponse,
    AdminProfileResponse,
)
from app.schemas.admin import AdminUpdate
from app.schemas.doctor import DoctorUpdate
from app.schemas.patient import PatientUpdate
from app.models import Admin, Doctor, Patient
from app.crud import crud_profile

# --- Mock Dependencies ---
def override_get_db():
    yield MagicMock(spec=Session)

@pytest.fixture(autouse=True, scope="module")
def setup_db_override():
    original_get_db_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    yield
    if original_get_db_override is not None:
        app.dependency_overrides[get_db] = original_get_db_override
    else:
        app.dependency_overrides.pop(get_db, None)

@pytest.fixture(scope="module")
def client():
    return TestClient(app)

# Global UUIDs to ensure consistency across tests
_mock_admin_id_global = uuid.uuid4()
_mock_doctor_id_global = uuid.uuid4()
_mock_patient_id_global = uuid.uuid4()

@pytest.fixture
def get_current_admin_user():
    mock_admin_obj = MagicMock(spec=Admin)
    mock_admin_obj.admin_id = _mock_admin_id_global
    mock_admin_obj.account_username = "admin_test"
    mock_admin_obj.name = "Admin Test"
    mock_admin_obj.email = "admin@example.com"
    mock_admin_obj.is_system_admin = True
    mock_admin_obj.department = "IT"
    mock_admin_obj.created_at = datetime.now()
    
    current_user_data = {
        "user_id": _mock_admin_id_global,
        "role": "admin",
        "user_obj": mock_admin_obj
    }

    def _override_dependency():
        return current_user_data
        
    app.dependency_overrides[get_current_user] = _override_dependency
    yield current_user_data
    app.dependency_overrides.pop(get_current_user, None)

@pytest.fixture
def get_current_doctor_user():
    mock_doctor_obj = MagicMock(spec=Doctor)
    mock_doctor_obj.doctor_id = _mock_doctor_id_global
    mock_doctor_obj.doctor_login_id = "doc_test"
    mock_doctor_obj.name = "Dr. Test"
    mock_doctor_obj.email = "doctor@example.com"
    mock_doctor_obj.specialty = "Cardiology"
    mock_doctor_obj.created_at = datetime.now()
    
    current_user_data = {
        "user_id": _mock_doctor_id_global, # Use doctor_id as user_id for simplicity
        "role": "doctor",
        "user_obj": mock_doctor_obj
    }

    def _override_dependency():
        return current_user_data
        
    app.dependency_overrides[get_current_user] = _override_dependency
    yield current_user_data
    app.dependency_overrides.pop(get_current_user, None)

@pytest.fixture
def get_current_patient_user():
    mock_patient_obj = MagicMock(spec=Patient)
    mock_patient_obj.patient_id = _mock_patient_id_global
    mock_patient_obj.name = "Patient Test"
    mock_patient_obj.email = "patient@example.com"
    mock_patient_obj.phone = "0912345678"
    mock_patient_obj.dob = date(1990, 1, 1)
    mock_patient_obj.card_number = "P123456789"
    mock_patient_obj.created_at = datetime.now()
    mock_patient_obj.suspended_until = None
    mock_patient_obj.is_verified = True
    
    current_user_data = {
        "user_id": _mock_patient_id_global, # Use patient_id as user_id for simplicity
        "role": "patient",
        "user_obj": mock_patient_obj
    }

    def _override_dependency():
        return current_user_data
        
    app.dependency_overrides[get_current_user] = _override_dependency
    yield current_user_data
    app.dependency_overrides.pop(get_current_user, None)

@pytest.fixture
def get_current_unknown_role_user():
    def _override():
        mock_user_id = uuid.uuid4()
        mock_user_obj = MagicMock(id=mock_user_id, role="unknown")
        return {
            "user_id": mock_user_id,
            "role": "unknown",
            "user_obj": mock_user_obj
        }
    app.dependency_overrides[get_current_user] = _override
    yield _override()
    app.dependency_overrides.pop(get_current_user, None)



# Test GET /me
def test_read_current_user_profile_admin_success(get_current_admin_user, client):
    response = client.get("/api/v1/profile/me")
    assert response.status_code == 200
    assert response.json()["name"] == "Admin Test"
    assert response.json()["email"] == "admin@example.com"
    assert response.json()["admin_id"] == str(_mock_admin_id_global)


def test_read_current_user_profile_doctor_success(get_current_doctor_user, client):
    response = client.get("/api/v1/profile/me")
    assert response.status_code == 200
    assert response.json()["name"] == "Dr. Test"
    assert response.json()["specialty"] == "Cardiology"
    assert response.json()["doctor_id"] == str(_mock_doctor_id_global)


def test_read_current_user_profile_patient_success(get_current_patient_user, client):

    response = client.get("/api/v1/profile/me")
    assert response.status_code == 200
    assert response.json()["name"] == "Patient Test"
    assert response.json()["email"] == "patient@example.com"
    assert response.json()["patient_id"] == str(_mock_patient_id_global)


def test_read_current_user_profile_unknown_role(get_current_unknown_role_user, client):

    response = client.get("/api/v1/profile/me")
    assert response.status_code == 400
    assert "Unknown user role" in response.json()["detail"]


# Test PUT /me
    @patch('app.crud.crud_profile.update_admin_profile') # Correct patch target
    def test_update_current_user_profile_admin_success(mock_update_admin_profile, get_current_admin_user, client):
        update_data = {"name": "Admin Updated", "email": "admin_updated@example.com"}
        original_admin_obj = get_current_admin_user["user_obj"]
        
        updated_admin_mock = MagicMock(spec=Admin)
        updated_admin_mock.admin_id = original_admin_obj.admin_id
        updated_admin_mock.account_username = original_admin_obj.account_username
        updated_admin_mock.name = update_data["name"]
        updated_admin_mock.email = update_data["email"]
        updated_admin_mock.is_system_admin = original_admin_obj.is_system_admin
        updated_admin_mock.department = original_admin_obj.department
        updated_admin_mock.created_at = original_admin_obj.created_at
    
        mock_update_admin_profile.return_value = updated_admin_mock
        
        response = client.put("/api/v1/profile/me", json=update_data)
        assert response.status_code == 200
        assert response.json()["name"] == "Admin Updated"
        assert response.json()["email"] == "admin_updated@example.com"
        mock_update_admin_profile.assert_called_once_with(
            ANY, # db session
            admin_id=original_admin_obj.admin_id,
            admin_in=ANY
        )
    
    
    @patch('app.crud.crud_profile.update_doctor_profile') # Correct patch target
    def test_update_current_user_profile_doctor_success(mock_update_doctor_profile, get_current_doctor_user, client):
        update_data = {"name": "Dr. Updated", "email": "doctor_updated@example.com"}
        original_doctor_obj = get_current_doctor_user["user_obj"]
    
        updated_doctor_mock = MagicMock(spec=Doctor)
        updated_doctor_mock.doctor_id = original_doctor_obj.doctor_id
        updated_doctor_mock.doctor_login_id = original_doctor_obj.doctor_login_id
        updated_doctor_mock.name = update_data["name"]
        updated_doctor_mock.email = update_data["email"]
        updated_doctor_mock.specialty = original_doctor_obj.specialty
        updated_doctor_mock.created_at = original_doctor_obj.created_at
    
        mock_update_doctor_profile.return_value = updated_doctor_mock
        
        response = client.put("/api/v1/profile/me", json=update_data)
        assert response.status_code == 200
        assert response.json()["name"] == "Dr. Updated"
        assert response.json()["specialty"] == "Cardiology" # Specialty is not updated via profile
        mock_update_doctor_profile.assert_called_once_with(
            ANY, # db session
            doctor_id=original_doctor_obj.doctor_id,
            doctor_in=ANY
        )
    
    
    @patch('app.crud.crud_profile.update_patient_profile') # Correct patch target
    def test_update_current_user_profile_patient_success(mock_update_patient_profile, get_current_patient_user, client):
        update_data = {"name": "Patient Updated", "email": "patient_updated@example.com"}
        original_patient_obj = get_current_patient_user["user_obj"]
    
        updated_patient_mock = MagicMock(spec=Patient)
        updated_patient_mock.patient_id = original_patient_obj.patient_id
        updated_patient_mock.name = update_data["name"]
        updated_patient_mock.email = update_data["email"]
        updated_patient_mock.phone = original_patient_obj.phone
        updated_patient_mock.dob = original_patient_obj.dob
        updated_patient_mock.card_number = original_patient_obj.card_number
        updated_patient_mock.created_at = original_patient_obj.created_at
        updated_patient_mock.suspended_until = original_patient_obj.suspended_until
        updated_patient_mock.is_verified = original_patient_obj.is_verified
    
        mock_update_patient_profile.return_value = updated_patient_mock
        
        response = client.put("/api/v1/profile/me", json=update_data)
        assert response.status_code == 200
        assert response.json()["name"] == "Patient Updated"
        assert response.json()["email"] == "patient_updated@example.com"
        mock_update_patient_profile.assert_called_once_with(
            ANY, # db session
            patient_id=original_patient_obj.patient_id,
            patient_in=ANY
        )
    
    
    @patch('app.crud.crud_profile.update_admin_profile') # Correct patch target
    def test_update_current_user_profile_not_found(mock_update_admin_profile, get_current_admin_user, client):
        mock_update_admin_profile.return_value = None # Simulate update failure/not found
        
        update_data = {"name": "Admin Updated"}
        response = client.put("/api/v1/profile/me", json=update_data)
        assert response.status_code == 404
        assert "Admin not found" in response.json()["detail"]
        mock_update_admin_profile.assert_called_once_with(
            ANY,
            admin_id=get_current_admin_user["user_obj"].admin_id,
            admin_in=ANY
        )


def test_update_current_user_profile_unknown_role(get_current_unknown_role_user, client):

    update_data = {"name": "Unknown User"}
    response = client.put("/api/v1/profile/me", json=update_data)
    assert response.status_code == 400
    assert "Unknown user role" in response.json()["detail"]

