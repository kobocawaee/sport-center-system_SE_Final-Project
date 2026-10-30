import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch, ANY # Import ANY
from sqlalchemy.orm import Session
import uuid

# Assuming main.py is in the backend/app directory
# We need to import the app instance from main.py to test the routes
from app.main import app
from app.api.dependencies import get_db, get_current_user
from app.schemas.medical_record import MedicalRecordCreate, MedicalRecord as MedicalRecordSchema
from app.models.medical_record import MedicalRecord as MedicalRecordModel
from app.models.doctor import Doctor
from app.models.patient import Patient
from datetime import datetime, date

# --- Mock Dependencies ---
# Mock get_db to return a mock Session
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
_mock_doctor_id_global = str(uuid.uuid4())
_mock_patient_id_global = str(uuid.uuid4())

# --- User Fixtures ---
@pytest.fixture
def get_current_doctor_user_fixture():
    def _override():
        return {"role": "doctor", "user_obj": MagicMock(spec=Doctor, doctor_id=_mock_doctor_id_global, specialty="Cardiology")}
    app.dependency_overrides[get_current_user] = _override
    yield _override()
    app.dependency_overrides.pop(get_current_user)

@pytest.fixture
def get_current_patient_user_fixture():
    def _override():
        return {"role": "patient", "user_obj": MagicMock(spec=Patient, patient_id=_mock_patient_id_global)}
    app.dependency_overrides[get_current_user] = _override
    yield _override()
    app.dependency_overrides.pop(get_current_user)

@pytest.fixture
def get_current_unauthorized_user_fixture():
    def _override():
        return {"role": "admin", "user_obj": MagicMock()} # Or some other role not authorized
    app.dependency_overrides[get_current_user] = _override
    yield _override()
    app.dependency_overrides.pop(get_current_user)

# --- Test Data ---
# Remove doctor_id and patient_id from here so they don't get passed twice
_mock_medical_record_model_base_data = {
    "department": "Cardiology",
    "created_at": datetime.now() 
}

# --- Test Cases ---

@patch("app.api.routers.medical_records.crud_medical_record.create_medical_record")
def test_create_medical_record_success(mock_create, get_current_doctor_user_fixture, client):
    mock_created_record_model = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        **_mock_medical_record_model_base_data
    )
    mock_created_record_model.doctor = MagicMock(name="mock_doctor_relationship")
    mock_created_record_model.doctor.name = "Dr. Test"
    mock_created_record_model.patient = MagicMock(name="mock_patient_relationship")
    mock_created_record_model.patient.name = "Patient Test"
    mock_create.return_value = mock_created_record_model
    
    request_body = {"patient_id": _mock_patient_id_global, "summary": "Test Summary", "prescription": "Test Prescription", "department": "Cardiology"}
    response = client.post("/api/v1/medical-records/", json=request_body)
    
    assert response.status_code == 201
    assert response.json()["record_id"] == mock_created_record_model.record_id
    # The router will convert the json request_body into this Pydantic object
    expected_medical_record_in = MedicalRecordCreate(**request_body)
    
    # Assert that the mocked function was called with the new signature
    mock_create.assert_called_once_with(
        db=ANY,
        medical_record_in=expected_medical_record_in,
        doctor_id=uuid.UUID(_mock_doctor_id_global),
        department="Cardiology"
    )

@patch("app.crud.medical_record.get_medical_records_by_doctor")
def test_read_doctor_medical_records_success(mock_get, get_current_doctor_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = [(mock_record, "Dr. Test", "Patient Test")]
    
    response = client.get("/api/v1/medical-records/doctor/medical-records")
    
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["doctor_name"] == "Dr. Test"
    mock_get.assert_called_once_with(db=ANY, doctor_id=uuid.UUID(_mock_doctor_id_global), patient_id=None)

@patch("app.crud.medical_record.get_medical_records_by_doctor")
def test_read_doctor_medical_records_with_patient_id(mock_get, get_current_doctor_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = [(mock_record, "Dr. Test", "Patient Test")]
    
    response = client.get(f"/api/v1/medical-records/doctor/medical-records?patient_id={_mock_patient_id_global}")
    
    assert response.status_code == 200
    mock_get.assert_called_once_with(db=ANY, doctor_id=uuid.UUID(_mock_doctor_id_global), patient_id=uuid.UUID(_mock_patient_id_global))

@patch("app.crud.medical_record.get_medical_records_by_doctor")
def test_read_doctor_medical_records_forbidden(mock_get, get_current_unauthorized_user_fixture, client):
    response = client.get("/api/v1/medical-records/doctor/medical-records")
    assert response.status_code == 403

@patch("app.crud.medical_record.get_medical_records_by_patient")
def test_read_patient_medical_records_success(mock_get, get_current_patient_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = [(mock_record, "Dr. Test", "Patient Test")]
    
    response = client.get("/api/v1/medical-records/patient/me")
    
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["patient_name"] == "Patient Test"
    mock_get.assert_called_once_with(db=ANY, patient_id=uuid.UUID(_mock_patient_id_global), department=None)

@patch("app.crud.medical_record.get_medical_records_by_patient")
def test_read_patient_medical_records_with_department(mock_get, get_current_patient_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = [(mock_record, "Dr. Test", "Patient Test")]
    
    response = client.get("/api/v1/medical-records/patient/me?department=Cardiology")
    
    assert response.status_code == 200
    mock_get.assert_called_once_with(db=ANY, patient_id=uuid.UUID(_mock_patient_id_global), department="Cardiology")

@patch("app.crud.medical_record.get_medical_records_by_patient")
def test_read_patient_medical_records_forbidden(mock_get, get_current_unauthorized_user_fixture, client):
    response = client.get("/api/v1/medical-records/patient/me")
    assert response.status_code == 403

@patch("app.crud.medical_record.get_medical_record")
def test_read_medical_record_success_doctor(mock_get, get_current_doctor_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    response = client.get(f"/api/v1/medical-records/{mock_record.record_id}")
    
    assert response.status_code == 200
    mock_get.assert_called_once_with(db=ANY, record_id=uuid.UUID(mock_record.record_id))

@patch("app.crud.medical_record.get_medical_record")
def test_read_medical_record_forbidden_doctor(mock_get, get_current_doctor_user_fixture, client):
    other_doctor_id = str(uuid.uuid4())
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=other_doctor_id, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Other Dr."
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    response = client.get(f"/api/v1/medical-records/{mock_record.record_id}")
    
    assert response.status_code == 403

@patch("app.crud.medical_record.get_medical_record")
def test_read_medical_record_forbidden_patient(mock_get, get_current_patient_user_fixture, client):
    other_patient_id = str(uuid.uuid4())
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=other_patient_id, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Other Patient"
    mock_get.return_value = mock_record
    
    response = client.get(f"/api/v1/medical-records/{mock_record.record_id}")
    
    assert response.status_code == 403

@patch("app.crud.medical_record.update_medical_record")
@patch("app.crud.medical_record.get_medical_record")
def test_update_medical_record_success(mock_get, mock_update, get_current_doctor_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    mock_updated_record = MedicalRecordModel(
        record_id=mock_record.record_id, 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Updated", 
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_updated_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_updated_record.doctor.name = "Dr. Test"
    mock_updated_record.patient = MagicMock(name="mock_patient_relationship")
    mock_updated_record.patient.name = "Patient Test"
    mock_update.return_value = mock_updated_record

    response = client.put(f"/api/v1/medical-records/{mock_record.record_id}", json={"summary": "Updated"})
    
    assert response.status_code == 200
    assert response.json()["summary"] == "Updated"

@patch("app.crud.medical_record.get_medical_record")
def test_update_medical_record_not_found(mock_get, get_current_doctor_user_fixture, client):
    mock_get.return_value = None
    response = client.put(f"/api/v1/medical-records/{str(uuid.uuid4())}", json={"summary": "Common Cold"})
    assert response.status_code == 404

@patch("app.crud.medical_record.get_medical_record")
def test_update_medical_record_forbidden_not_owner(mock_get, get_current_doctor_user_fixture, client):
    other_doctor_id = str(uuid.uuid4())
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=other_doctor_id, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Other Dr."
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    response = client.put(f"/api/v1/medical-records/{mock_record.record_id}", json={"summary": "Common Cold"})
    assert response.status_code == 403

@patch("app.crud.medical_record.get_medical_record")
def test_update_medical_record_forbidden_not_doctor(mock_get, get_current_patient_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    response = client.put(f"/api/v1/medical-records/{mock_record.record_id}", json={"summary": "Common Cold"})
    assert response.status_code == 403

@patch("app.crud.medical_record.delete_medical_record")
@patch("app.crud.medical_record.get_medical_record")
def test_delete_medical_record_success(mock_get, mock_delete, get_current_doctor_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record

    response = client.delete(f"/api/v1/medical-records/{mock_record.record_id}")
    
    assert response.status_code == 204
    mock_delete.assert_called_once_with(db=ANY, record_id=uuid.UUID(mock_record.record_id))

@patch("app.crud.medical_record.get_medical_record")
def test_delete_medical_record_not_found(mock_get, get_current_doctor_user_fixture, client):
    mock_get.return_value = None
    response = client.delete(f"/api/v1/medical-records/{str(uuid.uuid4())}")
    assert response.status_code == 404

@patch("app.crud.medical_record.get_medical_record")
def test_delete_medical_record_forbidden_not_owner(mock_get, get_current_doctor_user_fixture, client):
    other_doctor_id = str(uuid.uuid4())
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=other_doctor_id, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Other Dr."
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    response = client.delete(f"/api/v1/medical-records/{mock_record.record_id}")
    assert response.status_code == 403

@patch("app.crud.medical_record.get_medical_record")
def test_delete_medical_record_forbidden_not_doctor(mock_get, get_current_patient_user_fixture, client):
    mock_record = MedicalRecordModel(
        record_id=str(uuid.uuid4()), 
        patient_id=_mock_patient_id_global, 
        doctor_id=_mock_doctor_id_global, 
        summary="Test Summary", # Explicitly passed
        prescription="Test Prescription", # Explicitly passed
        department=_mock_medical_record_model_base_data["department"],
        created_at=_mock_medical_record_model_base_data["created_at"]
    )
    mock_record.doctor = MagicMock(name="mock_doctor_relationship")
    mock_record.doctor.name = "Dr. Test"
    mock_record.patient = MagicMock(name="mock_patient_relationship")
    mock_record.patient.name = "Patient Test"
    mock_get.return_value = mock_record
    
    response = client.delete(f"/api/v1/medical-records/{mock_record.record_id}")
    assert response.status_code == 403
