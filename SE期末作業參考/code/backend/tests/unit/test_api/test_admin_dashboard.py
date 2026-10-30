import pytest
from unittest.mock import patch, ANY
from uuid import uuid4
from app.main import app
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin

# --- Test Setup ---
@pytest.fixture
def mock_admin_user_system():
    return Admin(admin_id=uuid4(), name="System Admin", is_system_admin=True, department="IT")

@pytest.fixture
def mock_admin_user_dept():
    return Admin(admin_id=uuid4(), name="Dept Admin", is_system_admin=False, department="Cardiology")

# --- Test Suite for Admin Dashboard ---

@patch('app.api.routers.admin_dashboard.get_admin_dashboard_stats')
def test_get_dashboard_stats_as_system_admin(mock_get_stats, client, mock_admin_user_system):
    """Test that a system admin calls the service with no department filter."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    mock_get_stats.return_value = {
        "total_appointments_today": 0, "checked_in_count": 0,
        "waiting_count": 0, "completed_count": 0, "clinic_load": []
    }

    response = client.get("/api/v1/admin/dashboard-stats")

    assert response.status_code == 200
    mock_get_stats.assert_called_once_with(db=ANY, department=None)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admin_dashboard.get_admin_dashboard_stats')
def test_get_dashboard_stats_as_dept_admin(mock_get_stats, client, mock_admin_user_dept):
    """Test that a department admin calls the service with their department filter."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    mock_get_stats.return_value = {
        "total_appointments_today": 0, "checked_in_count": 0,
        "waiting_count": 0, "completed_count": 0, "clinic_load": []
    }

    response = client.get("/api/v1/admin/dashboard-stats")

    assert response.status_code == 200
    mock_get_stats.assert_called_once_with(db=ANY, department="Cardiology")
    del app.dependency_overrides[get_current_active_admin]