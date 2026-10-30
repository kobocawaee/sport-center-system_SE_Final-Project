import pytest
from unittest.mock import patch, ANY, MagicMock
from uuid import uuid4
from datetime import datetime, date, time
import os

from app import main
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin
from app.models.schedule import Schedule
from starlette.testclient import TestClient
import importlib

# --- Test Setup ---
@pytest.fixture(scope="module")
def mock_admin_user():
    return Admin(admin_id=uuid4(), name="Test Admin", is_system_admin=True)

@pytest.fixture(scope="module")
def dev_client(mock_admin_user):
    original_env = os.getenv("ENV")
    os.environ["ENV"] = "development"

    from app import main
    importlib.reload(main)
    
    original_admin_override = main.app.dependency_overrides.get(get_current_active_admin)
    main.app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user

    with TestClient(main.app) as client:
        yield client
    
    if original_env is not None:
        os.environ["ENV"] = original_env
    else:
        del os.environ["ENV"]
    
    if original_admin_override is not None:
        main.app.dependency_overrides[get_current_active_admin] = original_admin_override
    else:
        main.app.dependency_overrides.pop(get_current_active_admin, None)

# --- Test Suite for Dev Tools ---

class TestTriggerAutoClinicOpen:
    @patch('app.api.routers.dev_tools.crud_room_day.room_day')
    @patch('app.api.routers.dev_tools.crud_schedule.list_schedules')
    @patch('app.api.routers.dev_tools.datetime')
    @patch('app.api.routers.dev_tools.date')
    def test_opens_clinic_within_time_window(self, mock_date, mock_datetime, mock_list_schedules, mock_crud_room_day, dev_client, mock_admin_user):
        """Test that a new RoomDay is created for a schedule within the open time window."""

        
        today = date(2025, 12, 25)
        now_time = time(10, 0, 0)
        mock_date.today.return_value = today
        mock_datetime.now.return_value.time.return_value = now_time
        
        schedule_id_morning = uuid4()
        doctor_id_morning = uuid4()
        schedule_morning = Schedule(schedule_id=schedule_id_morning, doctor_id=doctor_id_morning, time_period="morning", max_patients=10)
        schedule_id_afternoon = uuid4()
        doctor_id_afternoon = uuid4()
        schedule_afternoon = Schedule(schedule_id=schedule_id_afternoon, doctor_id=doctor_id_afternoon, time_period="afternoon", max_patients=10)
        mock_list_schedules.return_value = [schedule_morning, schedule_afternoon]
        
        mock_crud_room_day.get_by_room_id_and_date.return_value = None

        response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 200
        
        mock_list_schedules.assert_called_once_with(ANY, date=today.strftime("%Y-%m-%d"))
        
        mock_crud_room_day.get_by_room_id_and_date.assert_called_once_with(ANY, room_id=doctor_id_morning, date=today)
        
        mock_crud_room_day.create.assert_called_once()
        created_obj = mock_crud_room_day.create.call_args[1]['obj_in']
        assert created_obj.schedule_id == schedule_morning.schedule_id
        
        json_response = response.json()
        assert len(json_response["opened_clinics"]) == 1
        assert "(新開)" in json_response["opened_clinics"][0]



    @patch('app.api.routers.dev_tools.crud_room_day.room_day')
    @patch('app.api.routers.dev_tools.crud_schedule.list_schedules')
    @patch('app.api.routers.dev_tools.datetime')
    @patch('app.api.routers.dev_tools.date')
    def test_skips_clinic_outside_time_window(self, mock_date, mock_datetime, mock_list_schedules, mock_crud_room_day, dev_client, mock_admin_user):
        """Test that schedules outside the open time window are ignored."""

        
        today = date(2025, 12, 25)
        now_time = time(14, 0, 0) # 2:00 PM
        mock_date.today.return_value = today
        mock_datetime.now.return_value.time.return_value = now_time
        
        schedule_morning = Schedule(doctor_id=uuid4(), time_period="morning")
        response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 200
        mock_crud_room_day.get_by_room_id_and_date.assert_not_called()
        mock_crud_room_day.create.assert_not_called()
        assert response.json()["opened_clinics"] == []



    @patch('app.api.routers.dev_tools.crud_room_day.room_day')
    @patch('app.api.routers.dev_tools.crud_schedule.list_schedules')
    @patch('app.api.routers.dev_tools.datetime')
    @patch('app.api.routers.dev_tools.date')
    def test_skips_clinic_if_room_day_exists(self, mock_date, mock_datetime, mock_list_schedules, mock_crud_room_day, dev_client, mock_admin_user):
        """Test that no new RoomDay is created if one already exists."""

        
        today = date(2025, 12, 25)
        now_time = time(10, 0, 0)
        mock_date.today.return_value = today
        mock_datetime.now.return_value.time.return_value = now_time
        
        schedule_id_morning = uuid4()
        doctor_id_morning = uuid4()
        schedule_morning = Schedule(schedule_id=schedule_id_morning, doctor_id=doctor_id_morning, time_period="morning", max_patients=10)
        mock_list_schedules.return_value = [schedule_morning]
        
        mock_room_day_obj = MagicMock(room_id=doctor_id_morning, date=today, current_sequence=0)
        mock_crud_room_day.get_by_room_id_and_date.return_value = mock_room_day_obj

        response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 200
        mock_crud_room_day.get_by_room_id_and_date.assert_called_once_with(ANY, room_id=doctor_id_morning, date=today)
        mock_crud_room_day.create.assert_not_called()
        json_response = response.json()
        assert len(json_response["opened_clinics"]) == 1
        assert "(已存在)" in json_response["opened_clinics"][0]


    def test_forbidden_in_production_env(self, dev_client, mock_admin_user):
        """Test that the endpoint is forbidden if ENV is not 'development'."""
        with patch('app.api.routers.dev_tools.os.getenv', return_value='production'):
            # The dev_client already has dev_tools router included and get_current_active_admin mocked
            # So we just need to ensure os.getenv returns 'production' during the call
            response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 403
        assert "此端點僅限開發環境使用。" in response.json()["detail"]

    @patch('app.api.routers.dev_tools.crud_schedule.list_schedules')
    @patch('app.api.routers.dev_tools.date')
    def test_no_schedules_today(self, mock_date, mock_list_schedules, dev_client, mock_admin_user):
        """Test that the system handles the case where no schedules are found for today."""
        today = date(2025, 12, 25)
        mock_date.today.return_value = today
        mock_list_schedules.return_value = [] # No schedules for today

        response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 200
        json_response = response.json()
        assert json_response["message"] == f"今天 {today} 沒有找到任何班表。"
        assert json_response["opened_clinics"] == []
        assert json_response["failed_clinics"] == []
        mock_list_schedules.assert_called_once_with(ANY, date=today.strftime("%Y-%m-%d"))

    @patch('app.api.routers.dev_tools.crud_room_day.room_day')
    @patch('app.api.routers.dev_tools.crud_schedule.list_schedules')
    @patch('app.api.routers.dev_tools.datetime')
    @patch('app.api.routers.dev_tools.date')
    def test_unknown_time_period(self, mock_date, mock_datetime, mock_list_schedules, mock_crud_room_day, dev_client, mock_admin_user):
        """Test that schedules with unknown time periods are handled gracefully (logged and skipped)."""
        today = date(2025, 12, 25)
        now_time = time(10, 0, 0) # Within "morning" time slot
        mock_date.today.return_value = today
        mock_datetime.now.return_value.time.return_value = now_time

        schedule_unknown = Schedule(schedule_id=uuid4(), doctor_id=uuid4(), time_period="unknown", max_patients=10)
        mock_list_schedules.return_value = [schedule_unknown]

        response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 200
        json_response = response.json()
        assert json_response["opened_clinics"] == []
        assert json_response["failed_clinics"] == [] # Should not fail, just warn
        # Verify that create was not called for this schedule
        mock_crud_room_day.create.assert_not_called()
        # The warning is logged, which is harder to assert in a unit test without capturing logs.
        # But we can assert the outcome (no clinics opened, no failures recorded)

    @patch('app.api.routers.dev_tools.crud_room_day.room_day')
    @patch('app.api.routers.dev_tools.crud_schedule.list_schedules')
    @patch('app.api.routers.dev_tools.datetime')
    @patch('app.api.routers.dev_tools.date')
    def test_exception_during_room_day_operation(self, mock_date, mock_datetime, mock_list_schedules, mock_crud_room_day, dev_client, mock_admin_user):
        """Test that exceptions during RoomDay operations are caught and recorded."""
        today = date(2025, 12, 25)
        now_time = time(10, 0, 0)
        mock_date.today.return_value = today
        mock_datetime.now.return_value.time.return_value = now_time

        schedule_id_morning = uuid4()
        doctor_id_morning = uuid4()
        schedule_morning = Schedule(schedule_id=schedule_id_morning, doctor_id=doctor_id_morning, time_period="morning", max_patients=10)
        mock_list_schedules.return_value = [schedule_morning]

        # Mock crud_room_day.get_by_room_id_and_date to raise an exception
        mock_crud_room_day.get_by_room_id_and_date.side_effect = Exception("Database connection error")

        response = dev_client.post("/api/v1/dev/trigger_auto_clinic_open")

        assert response.status_code == 200
        json_response = response.json()
        assert len(json_response["opened_clinics"]) == 0
        assert len(json_response["failed_clinics"]) == 1
        assert f"Dr. {doctor_id_morning} - morning (錯誤: Database connection error)" in json_response["failed_clinics"]
        mock_crud_room_day.create.assert_not_called()