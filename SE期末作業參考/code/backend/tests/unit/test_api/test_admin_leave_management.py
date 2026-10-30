import pytest
from unittest.mock import patch, ANY
from uuid import uuid4
from datetime import datetime, date

from app.main import app
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin
from app.models.schedule import Schedule

# --- Test Setup ---
@pytest.fixture
def mock_admin_user():
    return Admin(
        admin_id=uuid4(), 
        name="Test Admin", 
        is_system_admin=True,
        email="test@admin.com",
        account_username="testadmin",
        password_hash="testhash"
    )

# --- Test Suite ---

@patch('app.api.routers.admin_leave_management.crud_schedule.list_pending_leave_requests')
def test_get_pending_leave_requests_success(mock_list_pending, client, mock_admin_user):
    """Test successfully retrieving a list of pending leave requests."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    schedule_id = uuid4()
    mock_data = [
        {
            "schedule_id": str(schedule_id),
            "doctor_name": "Dr. House",
            "specialty": "Cardiology",
            "date": "2025-12-20",
            "doctor_id": str(uuid4()),
            "time_period": "morning",
            "leave_reason": "Conference",
            "status": "leave_pending",
            "max_patients": 0,
            "booked_patients": 0,
            "created_at": datetime.now().isoformat(),
            "recurring_group_id": None
        }
    ]
    mock_list_pending.return_value = mock_data

    response = client.get("/api/v1/admin/leave-requests")

    assert response.status_code == 200
    response_json = response.json()
    assert len(response_json) == 1
    assert response_json[0]['leave_reason'] == "Conference"
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_leave_request.delete_leave_request_by_schedule_id') # Add patch for delete_leave_request
@patch('app.api.routers.admin_leave_management.crud_schedule.update_schedule_status')
@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_approve_leave_request_success(mock_get_schedule, mock_update_status, mock_delete_leave_request, client, mock_admin_user):
    """Test successfully approving a valid leave request."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    schedule_id = uuid4()
    mock_get_schedule.return_value = Schedule(schedule_id=schedule_id, status='leave_pending', booked_patients=0)
    
    updated_schedule_dict = {
        "schedule_id": str(schedule_id),
        "doctor_id": str(uuid4()),
        "date": date.today().isoformat(),
        "time_period": "morning",
        "status": "leave_approved",
        "max_patients": 0,
        "booked_patients": 0,
        "created_at": datetime.now().isoformat(),
        "recurring_group_id": None,
        "doctor_name": "Dr. Test",
        "specialty": "Testing",
    }
    mock_update_status.return_value = updated_schedule_dict

    response = client.put(f"/api/v1/admin/leave-requests/{schedule_id}/approve")

    assert response.status_code == 200
    mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_id, new_status='leave_approved')
    mock_delete_leave_request.assert_called_once_with(ANY, schedule_id=str(schedule_id))
    assert response.json()["doctor_name"] == "Dr. Test"
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_approve_leave_request_not_found(mock_get_schedule, client, mock_admin_user):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    mock_get_schedule.return_value = None
    response = client.put(f"/api/v1/admin/leave-requests/{uuid4()}/approve")
    assert response.status_code == 404
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_approve_leave_request_not_pending(mock_get_schedule, client, mock_admin_user):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    mock_get_schedule.return_value = Schedule(status='active', booked_patients=0)
    response = client.put(f"/api/v1/admin/leave-requests/{uuid4()}/approve")
    assert response.status_code == 400
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_approve_leave_request_with_bookings_conflict(mock_get_schedule, client, mock_admin_user):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    mock_get_schedule.return_value = Schedule(status='leave_pending', booked_patients=5)
    response = client.put(f"/api/v1/admin/leave-requests/{uuid4()}/approve")
    assert response.status_code == 409
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admin_leave_management.crud_leave_request.delete_leave_request_by_schedule_id')
@patch('app.api.routers.admin_leave_management.crud_schedule.update_schedule_status', return_value=None)
@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_approve_leave_request_fails_in_crud(mock_get_schedule, mock_update_status, mock_delete_leave_request, client, mock_admin_user):
    """Test that if the CRUD update fails for approve, a 500 error is returned."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    schedule_id = uuid4()
    mock_get_schedule.return_value = Schedule(schedule_id=schedule_id, status='leave_pending', booked_patients=0)

    response = client.put(f"/api/v1/admin/leave-requests/{schedule_id}/approve")

    assert response.status_code == 500
    assert "Failed to update schedule" in response.json()["detail"]
    mock_get_schedule.assert_called_once_with(ANY, schedule_id=schedule_id)
    mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_id, new_status='leave_approved')
    mock_delete_leave_request.assert_called_once_with(ANY, schedule_id=str(schedule_id)) # Still called even on update failure
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admin_leave_management.crud_leave_request.delete_leave_request_by_schedule_id')
@patch('app.api.routers.admin_leave_management.crud_schedule.update_schedule_status')
@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_reject_leave_request_success(mock_get_schedule, mock_update_status, mock_delete_leave_request, client, mock_admin_user):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    schedule_id = uuid4()
    mock_get_schedule.return_value = Schedule(schedule_id=schedule_id, status='leave_pending')

    updated_schedule_dict = {
        "schedule_id": str(schedule_id), "doctor_id": str(uuid4()), "date": "2025-12-25",
        "time_period": "morning", "status": "available", "max_patients": 20, "booked_patients": 0,
        "created_at": "2025-12-01T12:00:00", "recurring_group_id": None,
        "doctor_name": "Dr. Reject", "specialty": "Rejection"
    }
    mock_update_status.return_value = updated_schedule_dict

    response = client.put(f"/api/v1/admin/leave-requests/{schedule_id}/reject")

    assert response.status_code == 200
    mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_id, new_status='available')
    mock_delete_leave_request.assert_called_once_with(ANY, schedule_id=str(schedule_id))
    assert response.json()["status"] == "available"
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_reject_leave_request_not_found(mock_get_schedule, client, mock_admin_user):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    mock_get_schedule.return_value = None
    response = client.put(f"/api/v1/admin/leave-requests/{uuid4()}/reject")
    assert response.status_code == 404
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_reject_leave_request_not_pending(mock_get_schedule, client, mock_admin_user):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    mock_get_schedule.return_value = Schedule(status='active', booked_patients=0)
    response = client.put(f"/api/v1/admin/leave-requests/{uuid4()}/reject")
    assert response.status_code == 400
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_leave_management.crud_leave_request.delete_leave_request_by_schedule_id')
@patch('app.api.routers.admin_leave_management.crud_schedule.update_schedule_status', return_value=None)
@patch('app.api.routers.admin_leave_management.crud_schedule.get_schedule')
def test_reject_leave_request_fails_in_crud(mock_get_schedule, mock_update_status, mock_delete_leave_request, client, mock_admin_user):
    """Test that if the CRUD update fails for reject, a 500 error is returned."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user
    schedule_id = uuid4()
    mock_get_schedule.return_value = Schedule(schedule_id=schedule_id, status='leave_pending')

    response = client.put(f"/api/v1/admin/leave-requests/{schedule_id}/reject")

    assert response.status_code == 500
    assert "Failed to update schedule" in response.json()["detail"]
    mock_get_schedule.assert_called_once_with(ANY, schedule_id=schedule_id)
    mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_id, new_status='available')
    mock_delete_leave_request.assert_called_once_with(ANY, schedule_id=str(schedule_id))
    del app.dependency_overrides[get_current_active_admin]