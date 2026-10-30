import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch, ANY, AsyncMock
from sqlalchemy.orm import Session
import uuid
from datetime import date, datetime

# Assuming main.py is in the backend/app directory
from app.main import app
from app.api.dependencies import get_db, get_current_patient
from app.services.queue_service import QueueService
from app.services.checkin_service import CheckinService
from app.models.patient import Patient
from fastapi import HTTPException, status
from app.api.dependencies import get_current_patient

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
_mock_patient_id_global = uuid.uuid4()

@pytest.fixture
def get_current_patient_fixture():
    def _override():
        return {
            "user_id": _mock_patient_id_global,
            "role": "patient",
            "patient_id": _mock_patient_id_global,
            "user_obj": MagicMock(
                spec=Patient,
                patient_id=_mock_patient_id_global,
                name="Patient Test",
                email="patient@example.com",
                is_verified=True,
                created_at=datetime.now()
            )
        }
    app.dependency_overrides[get_current_patient] = _override
    yield _override()
    app.dependency_overrides.pop(get_current_patient, None)

@pytest.fixture
def get_unauthorized_user_fixture():
    def _override():
        return {
            "user_id": uuid.uuid4(),
            "role": "doctor", # A role that is not patient for these endpoints
            "patient_id": None,
            "user_obj": MagicMock()
        }
    app.dependency_overrides[get_current_patient] = _override
    yield _override()
    app.dependency_overrides.pop(get_current_patient, None)

# --- Test Data ---
mock_patient_id = _mock_patient_id_global
mock_appointment_id = uuid.uuid4()
mock_schedule_id = uuid.uuid4()

# --- Test Cases ---

# Test GET /checkin/queue/{appointment_id}
@patch.object(QueueService, "get_patient_queue_status", new_callable=AsyncMock)
@patch("app.api.routers.queue.QueueService", autospec=True) # Patch the class where it's imported
def test_get_patient_queue_status_success(mock_queue_service_class, mock_get_patient_queue_status, get_current_patient_fixture, client):

    
    mock_queue_instance = MagicMock()
    mock_queue_service_class.return_value = mock_queue_instance
    mock_queue_instance.get_patient_queue_status = AsyncMock(return_value={
        "current_ticket": 5,
        "your_ticket": 7,
        "waiting_patients": 2,
        "estimated_wait_time": "10 minutes"
    })
    
    response = client.get(f"/api/v1/checkin/queue/{mock_appointment_id}")
    assert response.status_code == 200
    assert response.json()["your_ticket"] == 7
    mock_queue_service_class.assert_called_once()
    mock_queue_instance.get_patient_queue_status.assert_called_once_with(
        appointment_id=mock_appointment_id,
        patient_id=mock_patient_id
    )


@patch.object(QueueService, "get_patient_queue_status", new_callable=AsyncMock)
@patch("app.api.routers.queue.QueueService", autospec=True)
@patch('app.api.dependencies.get_current_user', new_callable=AsyncMock) # Patch get_current_user as an AsyncMock
def test_get_patient_queue_status_unauthorized(mock_queue_service_class, mock_get_patient_queue_status, mock_get_current_user, client):
    # Simulate a user that is authenticated but not a patient
    mock_get_current_user.return_value = {
        "user_id": uuid.uuid4(),
        "role": "doctor",
        "user_obj": MagicMock()
    }
    
    response = client.get(f"/api/v1/checkin/queue/{mock_appointment_id}")
    assert response.status_code == 401
    assert "Not authenticated" in response.json()["detail"]


@patch.object(QueueService, "get_patient_queue_status", new_callable=AsyncMock)
@patch("app.api.routers.queue.QueueService", autospec=True)
def test_get_patient_queue_status_service_exception(mock_queue_service_class, mock_get_patient_queue_status, get_current_patient_fixture, client):

    
    mock_queue_instance = MagicMock()
    mock_queue_service_class.return_value = mock_queue_instance
    mock_queue_instance.get_patient_queue_status = AsyncMock(side_effect=HTTPException(status_code=404, detail="Appointment not found"))
    
    response = client.get(f"/api/v1/checkin/queue/{mock_appointment_id}")
    assert response.status_code == 404
    assert "Appointment not found" in response.json()["detail"]
    mock_queue_service_class.assert_called_once()
    mock_queue_instance.get_patient_queue_status.assert_called_once()

@patch.object(QueueService, "get_patient_queue_status", new_callable=AsyncMock)
@patch("app.api.routers.queue.QueueService", autospec=True)
def test_get_patient_queue_status_internal_server_error(mock_queue_service_class, mock_get_patient_queue_status, get_current_patient_fixture, client):
    mock_queue_instance = MagicMock()
    mock_queue_service_class.return_value = mock_queue_instance
    mock_queue_instance.get_patient_queue_status = AsyncMock(side_effect=Exception("Something unexpected happened"))
    
    response = client.get(f"/api/v1/checkin/queue/{mock_appointment_id}")
    assert response.status_code == 500
    assert "Something unexpected happened" in response.json()["detail"]
    mock_queue_service_class.assert_called_once()
    mock_queue_instance.get_patient_queue_status.assert_called_once()


# Test POST /checkin/{appointment_id}
@patch.object(CheckinService, "create_checkin")
@patch("app.api.routers.queue.CheckinService", autospec=True)
def test_patient_online_checkin_success(mock_checkin_service_class, mock_create_checkin, get_current_patient_fixture, client):

    
    mock_checkin_instance = MagicMock()
    mock_checkin_service_class.return_value = mock_checkin_instance
    mock_checkin_instance.create_checkin.return_value = {"ticket_number": 1, "status": "checked_in"}
    
    response = client.post(f"/api/v1/checkin/{mock_appointment_id}")
    assert response.status_code == 200
    assert response.json()["message"] == "報到成功！"
    assert response.json()["checkin_info"]["ticket_number"] == 1
    mock_checkin_service_class.assert_called_once()
    mock_checkin_instance.create_checkin.assert_called_once_with(
        db=ANY,
        patient_id=mock_patient_id,
        appointment_id=mock_appointment_id,
        checkin_method="online"
    )


@patch.object(CheckinService, "create_checkin")
@patch("app.api.routers.queue.CheckinService", autospec=True)
@patch('app.api.dependencies.get_current_user', new_callable=AsyncMock) # Patch get_current_user as an AsyncMock
def test_patient_online_checkin_unauthorized(mock_checkin_service_class, mock_create_checkin, mock_get_current_user, client):
    # Simulate a user that is authenticated but not a patient
    mock_get_current_user.return_value = {
        "user_id": uuid.uuid4(),
        "role": "doctor",
        "user_obj": MagicMock()
    }
    
    response = client.post(f"/api/v1/checkin/{mock_appointment_id}")
    assert response.status_code == 401
    assert "Not authenticated" in response.json()["detail"]


@patch.object(CheckinService, "create_checkin")
@patch("app.api.routers.queue.CheckinService", autospec=True)
def test_patient_online_checkin_service_exception(mock_checkin_service_class, mock_create_checkin, get_current_patient_fixture, client):

    
    mock_checkin_instance = MagicMock()
    mock_checkin_service_class.return_value = mock_checkin_instance
    mock_checkin_instance.create_checkin.side_effect = HTTPException(status_code=400, detail="Already checked in")
    
    response = client.post(f"/api/v1/checkin/{mock_appointment_id}")
    assert response.status_code == 400
    assert "Already checked in" in response.json()["detail"]
    mock_checkin_service_class.assert_called_once()
    mock_checkin_instance.create_checkin.assert_called_once()

@patch.object(CheckinService, "create_checkin")
@patch("app.api.routers.queue.CheckinService", autospec=True)
def test_patient_online_checkin_internal_server_error(mock_checkin_service_class, mock_create_checkin, get_current_patient_fixture, client):
    mock_checkin_instance = MagicMock()
    mock_checkin_service_class.return_value = mock_checkin_instance
    mock_checkin_instance.create_checkin.side_effect = Exception("Check-in failed unexpectedly")
    
    response = client.post(f"/api/v1/checkin/{mock_appointment_id}")
    assert response.status_code == 500
    assert "Check-in failed unexpectedly" in response.json()["detail"]
    mock_checkin_service_class.assert_called_once()
    mock_checkin_instance.create_checkin.assert_called_once()


# Test POST /schedules/{schedule_id}/call-next
@patch.object(QueueService, "call_next")
@patch("app.api.routers.queue.QueueService", autospec=True)
def test_call_next_ticket_success(mock_queue_service_class, mock_call_next, client):
    # This endpoint does not use get_current_patient, so no override needed for it
    mock_queue_instance = MagicMock()
    mock_queue_service_class.return_value = mock_queue_instance
    mock_queue_instance.call_next = AsyncMock(return_value=None) # Correctly mock the async method on the instance
    
    response = client.post(
        f"/api/v1/schedules/{mock_schedule_id}/call-next",
        json={"called_ticket_sequence": 1}
    )
    assert response.status_code == 200
    assert "Ticket 1 called" in response.json()["message"]
    mock_queue_service_class.assert_called_once()
    mock_queue_instance.call_next.assert_called_once_with(
        schedule_id=mock_schedule_id,
        called_ticket_sequence=1
    )

@patch.object(QueueService, "call_next")
@patch("app.api.routers.queue.QueueService", autospec=True)
def test_call_next_ticket_service_exception(mock_queue_service_class, mock_call_next, client):
    mock_queue_instance = MagicMock()
    mock_queue_service_class.return_value = mock_queue_instance
    mock_queue_instance.call_next = AsyncMock(side_effect=HTTPException(status_code=400, detail="Invalid ticket sequence")) # Correctly mock the async method on the instance
    
    response = client.post(
        f"/api/v1/schedules/{mock_schedule_id}/call-next",
        json={"called_ticket_sequence": 1}
    )
    assert response.status_code == 400
    assert "Invalid ticket sequence" in response.json()["detail"]
    mock_queue_service_class.assert_called_once()
    mock_queue_instance.call_next.assert_called_once()

@patch.object(QueueService, "call_next", new_callable=AsyncMock)
@patch("app.api.routers.queue.QueueService", autospec=True)
def test_call_next_ticket_internal_server_error(mock_queue_service_class, mock_call_next, client):
    mock_queue_instance = MagicMock()
    mock_queue_service_class.return_value = mock_queue_instance
    mock_queue_instance.call_next = AsyncMock(side_effect=Exception("Call next failed unexpectedly"))
    
    response = client.post(
        f"/api/v1/schedules/{mock_schedule_id}/call-next",
        json={"called_ticket_sequence": 1}
    )
    assert response.status_code == 500
    assert "Call next failed unexpectedly" in response.json()["detail"]
    mock_queue_service_class.assert_called_once()
    mock_queue_instance.call_next.assert_called_once()
