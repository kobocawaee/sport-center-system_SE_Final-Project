import pytest
from unittest.mock import patch, ANY
from uuid import uuid4
from app.main import app
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin
from app.models.patient import Patient

# --- Test Setup ---
@pytest.fixture
def mock_system_admin():
    """Provides a mock system admin user."""
    return Admin(
        admin_id=uuid4(), 
        name="Test System Admin", 
        is_system_admin=True,
        email="test@admin.com",
        account_username="testadmin",
        password_hash="testhash"
    )

# --- Test Suite ---

@pytest.mark.parametrize("endpoint", ["suspend", "unsuspend"])
@patch('app.api.routers.admin_infractions.get_patient')
def test_action_patient_not_found(mock_get_patient, endpoint, client, mock_system_admin, db_session):
    """Test 404 when patient not found for suspend/unsuspend."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_system_admin
    mock_get_patient.return_value = None
    patient_id = uuid4()

    response = client.post(f"/api/v1/admin/patients/{patient_id}/{endpoint}")

    assert response.status_code == 404
    assert "Patient not found" in response.json()["detail"]
    mock_get_patient.assert_called_once_with(db_session, patient_id=patient_id)
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admin_infractions.update_patient_suspended_until')
@patch('app.api.routers.admin_infractions.get_patient')
def test_suspend_patient_success(mock_get_patient, mock_update_patient, client, mock_system_admin, db_session):
    """Test successful suspension of a patient."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_system_admin
    patient_id = uuid4()
    mock_patient = Patient(patient_id=patient_id)
    mock_get_patient.return_value = mock_patient
    mock_update_patient.return_value = mock_patient

    response = client.post(f"/api/v1/admin/patients/{patient_id}/suspend")

    assert response.status_code == 200
    assert "suspended until" in response.json()["message"]
    mock_get_patient.assert_called_once_with(db_session, patient_id=patient_id)
    mock_update_patient.assert_called_once()
    assert mock_update_patient.call_args[1]['suspended_until'] is not None
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admin_infractions.update_patient_suspended_until')
@patch('app.api.routers.admin_infractions.get_patient')
def test_unsuspend_patient_success(mock_get_patient, mock_update_patient, client, mock_system_admin, db_session):
    """Test successful unsuspension of a patient."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_system_admin
    patient_id = uuid4()
    mock_patient = Patient(patient_id=patient_id)
    mock_get_patient.return_value = mock_patient
    mock_update_patient.return_value = mock_patient

    response = client.post(f"/api/v1/admin/patients/{patient_id}/unsuspend")

    assert response.status_code == 200
    assert "unsuspended" in response.json()["message"]
    mock_get_patient.assert_called_once_with(db_session, patient_id=patient_id)
    mock_update_patient.assert_called_once()
    assert mock_update_patient.call_args[1]['suspended_until'] is None
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admin_infractions.update_patient_suspended_until', return_value=None)
@patch('app.api.routers.admin_infractions.get_patient')
def test_suspend_fails_in_crud(mock_get_patient, mock_update_patient, client, mock_system_admin, db_session):
    """Test that if the CRUD update fails, a 500 error is returned."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_system_admin
    patient_id = uuid4()
    mock_patient = Patient(patient_id=patient_id)
    mock_get_patient.return_value = mock_patient

    response = client.post(f"/api/v1/admin/patients/{patient_id}/suspend")

    assert response.status_code == 500
    assert "Failed to suspend patient" in response.json()["detail"]
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admin_infractions.update_patient_suspended_until', return_value=None)
@patch('app.api.routers.admin_infractions.get_patient')
def test_unsuspend_fails_in_crud(mock_get_patient, mock_update_patient, client, mock_system_admin, db_session):
    """Test that if the CRUD update fails for unsuspend, a 500 error is returned."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_system_admin
    patient_id = uuid4()
    mock_patient = Patient(patient_id=patient_id)
    mock_get_patient.return_value = mock_patient

    response = client.post(f"/api/v1/admin/patients/{patient_id}/unsuspend")

    assert response.status_code == 500
    assert "Failed to unsuspend patient" in response.json()["detail"]
    del app.dependency_overrides[get_current_active_admin]


def test_suspend_unauthorized_access(client):
    """
    Test that accessing the endpoint without admin privileges is forbidden.
    The default client fixture from conftest has no authenticated user.
    """
    if get_current_active_admin in app.dependency_overrides:
        del app.dependency_overrides[get_current_active_admin]
        
    response = client.post(f"/api/v1/admin/patients/{uuid4()}/suspend")

    assert response.status_code == 401