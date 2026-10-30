import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, ANY
from uuid import uuid4
from datetime import datetime, date

from app.main import app
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin
from app.models.patient import Patient
from app.api.dependencies import get_current_active_admin

# --- Test Setup ---
@pytest.fixture(scope="function", autouse=True)
def set_admin_user_dependency(mock_admin_user):
    """Overrides get_current_active_admin with a mock admin for each test function."""
    def override_admin_dependency():
        return {
            "user_id": mock_admin_user.admin_id,
            "role": "admin",
            "user_obj": mock_admin_user
        }
    app.dependency_overrides[get_current_active_admin] = override_admin_dependency
    yield
    app.dependency_overrides.pop(get_current_active_admin, None)


# Set the dependency override for all tests in this file




# --- Test Suite for Patients ---

@patch('app.api.routers.patients.crud_user.create_patient')
def test_create_patient(mock_create_patient, client):
    """Test successful creation of a patient."""
    patient_payload = {
        "card_number": "P123456789",
        "name": "New Patient",
        "password": "newpassword",
        "dob": "1990-01-01", # Reverted to ISO formatted string
        "phone": "0987654321",
        "email": "new.patient@example.com",
    }
    # Mock the return value to be a dictionary matching the response model
    mock_patient_return = {
        "patient_id": str(uuid4()),
        "name": patient_payload["name"],
        "email": patient_payload["email"],
        "card_number": patient_payload["card_number"],
        "phone": patient_payload["phone"],
                    "dob": patient_payload["dob"], # Use the string directly
                    "is_verified": False,
                    "created_at": datetime.now().isoformat(),    }
    mock_create_patient.return_value = mock_patient_return

    response = client.post("/api/v1/patients/", json=patient_payload)

    assert response.status_code == 201
    assert response.json()["name"] == "New Patient"
    mock_create_patient.assert_called_once()

def test_create_patient_invalid_payload(client):
    """Test that creating a patient with an invalid payload returns 422."""
    # Missing 'name' field
    invalid_payload = {
        "card_number": "P123456789",
        "password": "newpassword",
        "dob": "1990-01-01",
        "phone": "0987654321",
        "email": "new.patient@example.com",
    }
    response = client.post("/api/v1/patients/", json=invalid_payload)
    assert response.status_code == 422

@patch('app.api.routers.patients.crud_user.list_patients')
def test_list_patients(mock_list_patients, client):
    """Test successfully listing patients."""
    mock_list_patients.return_value = [
        {
            "patient_id": str(uuid4()), "name": "Patient One", "email": "p1@test.com",
            "card_number": "P1", "phone": "111", "dob": date(1991, 1, 1).isoformat(),
            "is_verified": True, "created_at": datetime.now().isoformat(),
        }
    ]
    response = client.get("/api/v1/patients/")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Patient One"
    mock_list_patients.assert_called_once_with(db=ANY, skip=0, limit=100, name=None, email=None)

@patch('app.api.routers.patients.crud_user.get_patient')
def test_get_patient_not_found(mock_get_patient, client):
    """Test getting a patient that does not exist returns 404."""
    mock_get_patient.return_value = None
    response = client.get(f"/api/v1/patients/{uuid4()}")
    assert response.status_code == 404
    assert "Patient not found" in response.json()["detail"]

@patch('app.api.routers.patients.crud_user.update_patient')
def test_update_patient_success(mock_update_patient, client):
    """Test successful update of a patient."""
    patient_id = uuid4()
    update_payload = {"name": "Updated Name"}
    
    mock_patient_return = {
        "patient_id": str(patient_id), "name": "Updated Name", "email": "p1@test.com",
        "card_number": "P1", "phone": "111", "dob": date(1991, 1, 1).isoformat(),
        "is_verified": True, "created_at": datetime.now().isoformat(),
    }
    mock_update_patient.return_value = mock_patient_return
    
    response = client.put(f"/api/v1/patients/{patient_id}", json=update_payload)
    
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"
    mock_update_patient.assert_called_once()

@patch('app.api.routers.patients.crud_user.delete_patient')
def test_delete_patient_success(mock_delete_patient, client):
    """Test successful deletion of a patient."""
    patient_id = uuid4()
    mock_delete_patient.return_value = Patient(
        patient_id=patient_id,
        card_number="P999999999",
        name="Deleted Patient",
        password_hash="hashedpassword",
        dob=date(1990, 1, 1),
        phone="0912345678",
        email="deleted.patient@example.com",
        is_verified=True,
        created_at=datetime.now(),
    ) # CRUD returns the object
    
    response = client.delete(f"/api/v1/patients/{patient_id}")
    
    assert response.status_code == 204
    mock_delete_patient.assert_called_once_with(db=ANY, patient_id=patient_id)
