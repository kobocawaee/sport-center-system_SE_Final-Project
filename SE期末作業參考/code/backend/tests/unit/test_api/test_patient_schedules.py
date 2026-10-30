import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch, ANY
from sqlalchemy.orm import Session
import uuid
from datetime import date, datetime

# Assuming main.py is in the backend/app directory
from app.main import app
from app.api.dependencies import get_db
from app.schemas.schedule import ScheduleDoctorPublic
from app.schemas.doctor import DoctorPublic
from app.crud import crud_schedule, crud_doctor

# --- Mock Dependencies ---
def override_get_db():
    yield MagicMock(spec=Session)

@pytest.fixture(scope="module", autouse=True)
def setup_db_override():
    original_get_db_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    yield
    if original_get_db_override is not None:
        app.dependency_overrides[get_db] = original_get_db_override
    else:
        app.dependency_overrides.pop(get_db, None)

client = TestClient(app)

# --- Test Data ---
mock_doctor_id = str(uuid.uuid4())
mock_schedule_id = str(uuid.uuid4())

mock_schedule_doctor_public = ScheduleDoctorPublic(
    schedule_id=mock_schedule_id,
    doctor_id=mock_doctor_id,
    doctor_name="Dr. Test",
    specialty="Cardiology",
    date=date(2023, 1, 1),
    time_period="morning",
    status="available",
    max_patients=10,
    booked_patients=0,
    created_at=datetime.now()
)

mock_doctor_public = DoctorPublic(
    doctor_id=mock_doctor_id,
    doctor_login_id="doc_test",
    name="Dr. Test",
    specialty="Cardiology",
    email="dr.test@example.com",
    created_at=datetime.now()
)

# --- Test Cases ---

# Test GET /schedules
@patch.object(crud_schedule, "list_public_schedules")
def test_list_available_schedules_for_patients_success(mock_list_public_schedules):
    mock_list_public_schedules.return_value = [mock_schedule_doctor_public]
    
    response = client.get("/api/v1/patient/schedules")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["schedule_id"] == mock_schedule_id
    mock_list_public_schedules.assert_called_once_with(
        ANY,
        specialty=None,
        doctor_id=None,
        month=None,
        year=None,
        time_period=None
    )

@patch.object(crud_schedule, "list_public_schedules")
def test_list_available_schedules_for_patients_with_filters(mock_list_public_schedules):
    mock_list_public_schedules.return_value = [mock_schedule_doctor_public]
    
    doctor_uuid = uuid.UUID(mock_doctor_id) # Convert string UUID to UUID object
    
    response = client.get(f"/api/v1/patient/schedules?specialty=Cardiology&doctor_id={mock_doctor_id}&month=1&year=2023&time_period=morning")
    assert response.status_code == 200
    mock_list_public_schedules.assert_called_once_with(
        ANY,
        specialty="Cardiology",
        doctor_id=doctor_uuid,
        month=1,
        year=2023,
        time_period="morning"
    )

@patch.object(crud_schedule, "list_public_schedules")
def test_list_available_schedules_for_patients_no_schedules(mock_list_public_schedules):
    mock_list_public_schedules.return_value = []
    
    response = client.get("/api/v1/patient/schedules")
    assert response.status_code == 200
    assert len(response.json()) == 0
    mock_list_public_schedules.assert_called_once()

# Test GET /doctors
@patch.object(crud_doctor, "list_doctors")
def test_list_public_doctors_success(mock_list_doctors):
    mock_list_doctors.return_value = [mock_doctor_public]
    
    response = client.get("/api/v1/patient/doctors")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["doctor_id"] == str(mock_doctor_id)
    mock_list_doctors.assert_called_once_with(
        ANY, # Changed to positional argument
        specialty=None
    )

@patch.object(crud_doctor, "list_doctors")
def test_list_public_doctors_with_specialty_filter(mock_list_doctors):
    mock_list_doctors.return_value = [mock_doctor_public]
    
    response = client.get("/api/v1/patient/doctors?specialty=Cardiology")
    assert response.status_code == 200
    mock_list_doctors.assert_called_once_with(
        ANY, # Changed to positional argument
        specialty="Cardiology"
    )

@patch.object(crud_doctor, "list_doctors")
def test_list_public_doctors_no_doctors(mock_list_doctors):
    mock_list_doctors.return_value = []
    
    response = client.get("/api/v1/patient/doctors")
    assert response.status_code == 200
    assert len(response.json()) == 0
    mock_list_doctors.assert_called_once()
