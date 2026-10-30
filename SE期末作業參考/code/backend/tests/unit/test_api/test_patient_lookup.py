import pytest
from unittest.mock import MagicMock, patch, ANY
from sqlalchemy.orm import Session
import uuid
from fastapi import HTTPException, status
from datetime import date, datetime

from app.main import app
from app.api.dependencies import get_db, get_current_active_doctor, get_current_user, oauth2_scheme, get_current_active_admin
from app.schemas.patient import PatientPublic
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.admin import Admin

# Global UUIDs for consistency across tests
_mock_doctor_id_global = uuid.uuid4()
_mock_patient_id_global = uuid.uuid4()
_mock_admin_id_global = uuid.uuid4()

# --- Test Data ---
class MockPatient:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


# --- Test Data ---
mock_patient_id = _mock_patient_id_global
mock_patient_data = {
    "patient_id": mock_patient_id,
    "name": "John Doe",
    "phone": "123-456-7890",
    "email": "john.doe@example.com",
    "dob": date(1990, 1, 1),
    "card_number": "CARD123",
    "is_verified": True,
    "created_at": datetime.now(),
    "suspended_until": None
}
# Use the custom MockPatient class instead of MagicMock
mock_patient_obj = MockPatient(**mock_patient_data)




# Test GET /patients/lookup

# Test for successful lookup by a doctor
@patch("app.crud.crud_patient.get_patient_by_name_and_email")
def test_lookup_patient_doctor_success(
    mock_get_patient_by_name_and_email, authenticated_client_doctor, db_session
):
    mock_get_patient_by_name_and_email.return_value = [mock_patient_obj]
    
    response = authenticated_client_doctor.get("/api/v1/patient-search/search?patient_name=John Doe&patient_email=john.doe@example.com")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "unique_match", "patient_id": str(mock_patient_id)}
    mock_get_patient_by_name_and_email.assert_called_once_with(db_session, "John Doe", "john.doe@example.com")

# Test for successful lookup by an admin
@patch("app.crud.crud_patient.get_patient_by_name_and_email")
def test_lookup_patient_admin_success(
    mock_get_patient_by_name_and_email, authenticated_client_admin, db_session
):
    mock_get_patient_by_name_and_email.return_value = [mock_patient_obj]
    
    response = authenticated_client_admin.get("/api/v1/patient-search/search?patient_name=John Doe&patient_email=john.doe@example.com")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "unique_match", "patient_id": str(mock_patient_id)}
    mock_get_patient_by_name_and_email.assert_called_once_with(db_session, "John Doe", "john.doe@example.com")

# Test for no match
@patch("app.crud.crud_patient.get_patient_by_name_and_email")
def test_lookup_patient_no_match(
    mock_get_patient_by_name_and_email, authenticated_client_doctor, db_session
):
    mock_get_patient_by_name_and_email.return_value = []
    
    response = authenticated_client_doctor.get("/api/v1/patient-search/search?patient_name=NonExistent&patient_email=no@example.com")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "no_match"}
    mock_get_patient_by_name_and_email.assert_called_once_with(db_session, "NonExistent", "no@example.com")

# Test for multiple matches
@patch("app.crud.crud_patient.get_patient_by_name_and_email")
def test_lookup_patient_multiple_matches(
    mock_get_patient_by_name_and_email, authenticated_client_doctor, db_session
):
    mock_get_patient_by_name_and_email.return_value = [mock_patient_obj, mock_patient_obj]
    
    response = authenticated_client_doctor.get("/api/v1/patient-search/search?patient_name=John Doe")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "multiple_matches"}
    mock_get_patient_by_name_and_email.assert_called_once_with(db_session, "John Doe", None)

# Test for bad request (no name or email provided)
def test_lookup_patient_bad_request(authenticated_client_doctor):
    response = authenticated_client_doctor.get("/api/v1/patient-search/search")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "At least one of patient_name or patient_email must be provided" in response.json()["detail"]

# Test for unauthorized access to lookup (e.g., by a patient)
def test_lookup_patient_unauthorized(authenticated_client_unauthorized):
    response = authenticated_client_unauthorized.get("/api/v1/patient-search/search?patient_name=John Doe")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED # Expect 401 from override_get_current_user_unauthorized
    assert "Could not validate credentials" in response.json()["detail"]