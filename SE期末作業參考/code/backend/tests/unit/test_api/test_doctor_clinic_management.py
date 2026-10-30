import pytest
from unittest.mock import patch, ANY, MagicMock, AsyncMock
from uuid import uuid4
from datetime import datetime, date, timedelta, time
from types import SimpleNamespace # Moved to top

from app.main import app
from app.api.dependencies import get_current_active_doctor
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.checkin import Checkin
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.schemas.schedule import DoctorLeaveRequestInput, LeaveRequestRangeCreate, SchedulePublic
from app.schemas.room_day import RoomDayCreate
from app.schemas.leave_request import LeaveRequestCreate
from fastapi import HTTPException, status

# --- Test Setup ---
@pytest.fixture
def mock_doctor_user():
    return Doctor(doctor_id=str(uuid4()), name="Dr. Test", specialty="Testing", email="test@doctor.com", doctor_login_id="testdoc")

@pytest.fixture(autouse=True)
def patch_get_taiwan_current_date(mocker):
    """Patch _get_taiwan_current_date for consistent date testing."""
    mock_date = date(2025, 12, 10)
    mocker.patch('app.api.routers.doctor_clinic_management._get_taiwan_current_date', return_value=mock_date)
    return mock_date

# --- Test Suites ---

class TestGetDoctorSchedules:
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_doctor_schedules')
    def test_get_doctor_schedules_success(self, mock_get_schedules, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_schedule_data = [
            Schedule(
                schedule_id=str(uuid4()), doctor_id=str(mock_doctor_user.doctor_id), date=date(2025, 12, 10),
                time_period="morning", status="available", max_patients=20, booked_patients=5,
                recurring_group_id=None, created_at=datetime.now()
            )
        ]
        mock_get_schedules.return_value = mock_schedule_data
        response = client.get("/api/v1/doctor/schedules")
        assert response.status_code == 200
        assert len(response.json()) == 1
        mock_get_schedules.assert_called_once_with(ANY, doctor_id=mock_doctor_user.doctor_id, date_str=None, month=None, year=None)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_doctor_schedules')
    def test_get_doctor_schedules_empty_list(self, mock_get_schedules, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedules.return_value = []
        response = client.get("/api/v1/doctor/schedules")
        assert response.status_code == 200
        assert len(response.json()) == 0
        mock_get_schedules.assert_called_once_with(ANY, doctor_id=mock_doctor_user.doctor_id, date_str=None, month=None, year=None)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_doctor_schedules')
    def test_get_doctor_schedules_with_date_str_filter(self, mock_get_schedules, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedules.return_value = []
        response = client.get("/api/v1/doctor/schedules?date_str=2025-12-11")
        assert response.status_code == 200
        mock_get_schedules.assert_called_once_with(ANY, doctor_id=mock_doctor_user.doctor_id, date_str="2025-12-11", month=None, year=None)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_doctor_schedules')
    def test_get_doctor_schedules_with_month_year_filters(self, mock_get_schedules, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedules.return_value = []
        response = client.get("/api/v1/doctor/schedules?month=12&year=2025")
        assert response.status_code == 200
        mock_get_schedules.assert_called_once_with(ANY, doctor_id=mock_doctor_user.doctor_id, date_str=None, month=12, year=2025)
        del app.dependency_overrides[get_current_active_doctor]


class TestDoctorLeaveRequests:
    @patch('app.api.routers.doctor_clinic_management.schedule_service_instance.request_doctor_leave')
    def test_request_single_day_leave_success(self, mock_request_leave, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_request_leave.return_value = Schedule(schedule_id=str(uuid4()), doctor_id=str(mock_doctor_user.doctor_id), date=date(2025,12,24), time_period="morning", status='leave_pending', max_patients=0, booked_patients=0, created_at=datetime.now())
        leave_payload = {"date": "2025-12-24", "time_period": "morning", "reason": "Christmas Eve"}
        response = client.post("/api/v1/doctor/me/leave-requests", json=leave_payload)
        assert response.status_code == 201
        assert response.json()["status"] == "leave_pending"
        mock_request_leave.assert_called_once_with(
            ANY, doctor_id=mock_doctor_user.doctor_id, leave_request_in=ANY
        )
        del app.dependency_overrides[get_current_active_doctor]

    def test_request_single_day_leave_bad_payload(self, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        leave_payload = {"date": "2025-12-24", "time_period": "morning"} # Missing reason
        response = client.post("/api/v1/doctor/me/leave-requests", json=leave_payload)
        assert response.status_code == 422
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.schedule_service_instance.request_doctor_leave')
    def test_request_single_day_leave_http_exception(self, mock_request_leave, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_request_leave.side_effect = HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Conflict")
        leave_payload = {"date": "2025-12-24", "time_period": "morning", "reason": "Christmas Eve"}
        response = client.post("/api/v1/doctor/me/leave-requests", json=leave_payload)
        assert response.status_code == 409
        assert "Conflict" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.schedule_service_instance.request_doctor_leave')
    def test_request_single_day_leave_internal_error(self, mock_request_leave, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_request_leave.side_effect = Exception("Service internal error")
        leave_payload = {"date": "2025-12-24", "time_period": "morning", "reason": "Christmas Eve"}
        response = client.post("/api/v1/doctor/me/leave-requests", json=leave_payload)
        assert response.status_code == 500
        assert "單日停診申請失敗: Service internal error" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.schedule_service_instance.request_doctor_leave_range')
    def test_request_range_leave_success(self, mock_request_range, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_request_range.return_value = [
            Schedule(
                schedule_id=str(uuid4()), doctor_id=str(mock_doctor_user.doctor_id), date=date(2025, 12, 25),
                time_period="morning", status="leave_pending", max_patients=0, booked_patients=0,
                created_at=datetime.now()
            )
        ]
        leave_payload = {"start_date": "2025-12-25", "end_date": "2025-12-26", "time_periods": ["morning"], "reason": "Holiday"}
        response = client.post("/api/v1/doctor/me/leave-requests/range", json=leave_payload)
        assert response.status_code == 201
        assert len(response.json()) == 1
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.schedule_service_instance.request_doctor_leave_range')
    def test_request_range_leave_http_exception(self, mock_request_range, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_request_range.side_effect = HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Bad Range Request")
        leave_payload = {"start_date": "2025-12-25", "end_date": "2025-12-26", "time_periods": ["morning"], "reason": "Holiday"}
        response = client.post("/api/v1/doctor/me/leave-requests/range", json=leave_payload)
        assert response.status_code == 400
        assert "Bad Range Request" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.schedule_service_instance.request_doctor_leave_range')
    def test_request_range_leave_internal_error(self, mock_request_range, client, mock_doctor_user, patch_get_taiwan_current_date):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_request_range.side_effect = Exception("Range service internal error")
        leave_payload = {"start_date": "2025-12-25", "end_date": "2025-12-26", "time_periods": ["morning"], "reason": "Holiday"}
        response = client.post("/api/v1/doctor/me/leave-requests/range", json=leave_payload)
        assert response.status_code == 500
        assert "連續停診申請失敗: Range service internal error" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]


class TestClinicManagement:
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.update_schedule_status')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_open_clinic_creates_new_room_day(self, mock_get_schedule, mock_crud_room, mock_update_status, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        schedule_id_str = str(schedule_uuid)
        mock_schedule = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_crud_room.get_by_schedule_id.return_value = None
        mock_crud_room.create.return_value = MagicMock(room_id=str(uuid4()))
        
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/open-clinic")
        assert response.status_code == 200
        mock_crud_room.create.assert_called_once_with(ANY, obj_in=ANY)
        mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_uuid, new_status="open")
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.update_schedule_status')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_open_clinic_updates_existing_room_day(self, mock_get_schedule, mock_crud_room, mock_update_status, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        schedule_id_str = str(schedule_uuid)
        mock_schedule = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_existing_room_day = MagicMock(schedule_id=schedule_id_str, next_sequence=10, current_called_sequence=5)
        mock_crud_room.get_by_schedule_id.return_value = mock_existing_room_day
        
        with patch.object(db_session, 'add'), \
             patch.object(db_session, 'commit'), \
             patch.object(db_session, 'refresh'):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/open-clinic")
            assert response.status_code == 200
            assert mock_existing_room_day.current_called_sequence == 0 # Should be reset
            assert mock_existing_room_day.next_sequence == 10 # Should remain 10 if already > 1
            mock_crud_room.create.assert_not_called()
            mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_uuid, new_status="open")
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_open_clinic_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        schedule_id_str = str(uuid4())
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/open-clinic")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_open_clinic_schedule_belongs_to_another_doctor(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_id_str = str(uuid4())
        another_doctor_id = str(uuid4())
        mock_get_schedule.return_value = Schedule(schedule_id=schedule_id_str, doctor_id=another_doctor_id, date=patch_get_taiwan_current_date)
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/open-clinic")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_open_clinic_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_id_str = str(uuid4())
        mock_get_schedule.return_value = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/open-clinic")
        assert response.status_code == 400
        assert "只能開診今日的班表。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.update_schedule_status')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_open_clinic_exception_during_room_day_operation(self, mock_get_schedule, mock_crud_room, mock_update_status, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        schedule_id_str = str(schedule_uuid)
        mock_schedule = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_crud_room.get_by_schedule_id.side_effect = Exception("Database error during RoomDay check")
        
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/open-clinic")
        assert response.status_code == 500
        assert "開診失敗: Database error during RoomDay check" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.api.routers.doctor_clinic_management.crud_schedule.update_schedule_status')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_close_clinic_success(self, mock_get_schedule, mock_crud_room, mock_update_status, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        schedule_id_str = str(schedule_uuid)
        mock_schedule = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_room_day = MagicMock(schedule_id=schedule_id_str)
        mock_crud_room.get_by_schedule_id.return_value = mock_room_day
        
        with patch.object(db_session, 'delete'), \
             patch.object(db_session, 'commit'):
            response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/close-clinic")
            assert response.status_code == 200
            mock_crud_room.get_by_schedule_id.assert_called_once_with(ANY, schedule_id=schedule_uuid)
            mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_uuid, new_status="closed")
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_close_clinic_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        schedule_id_str = str(uuid4())
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/close-clinic")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_close_clinic_schedule_belongs_to_another_doctor(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_id_str = str(uuid4())
        another_doctor_id = str(uuid4())
        mock_get_schedule.return_value = Schedule(schedule_id=schedule_id_str, doctor_id=another_doctor_id, date=patch_get_taiwan_current_date)
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/close-clinic")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_close_clinic_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_id_str = str(uuid4())
        mock_get_schedule.return_value = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/close-clinic")
        assert response.status_code == 400
        assert "只能關診今日的班表。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.update_schedule_status')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_close_clinic_no_room_day(self, mock_get_schedule, mock_crud_room, mock_update_status, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        schedule_id_str = str(schedule_uuid)
        mock_schedule = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_crud_room.get_by_schedule_id.return_value = None # No RoomDay exists
        
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/close-clinic")
        assert response.status_code == 200
        assert "診間" in response.json()["message"] and "已成功關診。" in response.json()["message"]
        mock_crud_room.get_by_schedule_id.assert_called_once_with(ANY, schedule_id=schedule_uuid)
        mock_update_status.assert_called_once_with(ANY, schedule_id=schedule_uuid, new_status="closed")
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.update_schedule_status')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_close_clinic_exception_during_room_day_operation(self, mock_get_schedule, mock_crud_room, mock_update_status, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        schedule_id_str = str(schedule_uuid)
        mock_schedule = Schedule(schedule_id=schedule_id_str, doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_crud_room.get_by_schedule_id.side_effect = Exception("Database error during RoomDay delete")
        
        response = client.post(f"/api/v1/doctor/schedules/{schedule_id_str}/close-clinic")
        assert response.status_code == 500
        assert "關診失敗: Database error during RoomDay delete" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]


class TestQueueInformation:
    @patch('app.api.routers.doctor_clinic_management.crud_user.get_patient')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin.checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_doctor_schedule_queue_status_clinic_open_and_waiting(self, mock_get_schedule, mock_crud_room, mock_crud_checkin, mock_get_patient, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        mock_get_schedule.return_value = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_crud_room.get_by_schedule_id.return_value = MagicMock(current_called_sequence=3)
        
        # Patients with ticket_sequence > current_called_sequence
        mock_crud_checkin.get_checked_in_patients_for_schedule.return_value = [
            MagicMock(ticket_sequence=4), MagicMock(ticket_sequence=5)
        ]
        
        response = client.get(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/queue-status")
        assert response.status_code == 200
        assert response.json()["waiting_count"] == 2
        assert response.json()["clinic_status"] == "開診中"
        del app.dependency_overrides[get_current_active_doctor]
    
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_doctor_schedule_queue_status_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/queue-status")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_doctor_schedule_queue_status_schedule_belongs_to_another_doctor(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=str(uuid4())) # Another doctor
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/queue-status")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_doctor_schedule_queue_status_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/queue-status")
        assert response.status_code == 400
        assert "只能查詢今日班表的候診資訊。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_doctor_schedule_queue_status_clinic_not_open(self, mock_get_schedule, mock_crud_room, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_crud_room.get_by_schedule_id.return_value = None # Clinic not open
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/queue-status")
        assert response.status_code == 200
        assert response.json()["clinic_status"] == "未開診"
        assert response.json()["waiting_count"] == 0
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_user.get_patient')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin.checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_doctor_schedule_queue_status_no_waiting_patients(self, mock_get_schedule, mock_crud_room, mock_crud_checkin, mock_get_patient, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        mock_get_schedule.return_value = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_crud_room.get_by_schedule_id.return_value = MagicMock(current_called_sequence=3)
        
        # No patients checked in or all already called
        mock_crud_checkin.get_checked_in_patients_for_schedule.return_value = [
            MagicMock(ticket_sequence=1), MagicMock(ticket_sequence=2), MagicMock(ticket_sequence=3)
        ]
        
        response = client.get(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/queue-status")
        assert response.status_code == 200
        assert response.json()["waiting_count"] == 0
        assert response.json()["clinic_status"] == "開診中"
        del app.dependency_overrides[get_current_active_doctor]


class TestGetWaitingPatients:
    @patch('app.api.routers.doctor_clinic_management.crud_user')
    @patch('app.api.routers.doctor_clinic_management.crud_appointment')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_success(self, mock_get_schedule, mock_crud_room, mock_crud_checkin_module, mock_crud_appointment_module, mock_crud_user_module, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        patient_uuid = uuid4()
        appointment_uuid = uuid4()

        mock_schedule = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_crud_room.get_by_schedule_id.return_value = MagicMock(current_called_sequence=0)
        
        # Use actual Appointment model instance
        mock_appointment = Appointment(
            appointment_id=str(appointment_uuid),
            patient_id=str(patient_uuid),
            doctor_id=mock_doctor_user.doctor_id,
            schedule_id=str(schedule_uuid),
            date=patch_get_taiwan_current_date,
            time_period="morning",
            status="scheduled",
            created_at=datetime.now()
        )
        mock_crud_appointment_module.appointment_crud.get_multi_by_schedule_id.return_value = [mock_appointment]
        
        # Use SimpleNamespace for mock_patient to ensure direct attribute access
        mock_patient_obj = SimpleNamespace(patient_id=str(patient_uuid), name="Test Patient")
        mock_crud_user_module.get_patient.return_value = mock_patient_obj

        # Use actual Checkin model instance
        mock_checkin_obj = Checkin(
            checkin_id=str(uuid4()),
            appointment_id=str(appointment_uuid),
            patient_id=str(patient_uuid),
            ticket_number="A001",
            ticket_sequence=1,
            status="checked_in",
            checkin_time=datetime.now()
        )
        mock_crud_checkin_module.checkin.get_by_appointment_id.return_value = mock_checkin_obj

        response = client.get(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/waiting-patients")
        assert response.status_code == 200

        # Assert that the mocks were called as expected
        mock_get_schedule.assert_called_once_with(ANY, schedule_id=schedule_uuid)
        mock_crud_room.get_by_schedule_id.assert_called_once_with(ANY, schedule_id=schedule_uuid)
        mock_crud_appointment_module.appointment_crud.get_multi_by_schedule_id.assert_called_once_with(
            ANY, 
            schedule_id=schedule_uuid, 
            statuses=['scheduled', 'confirmed', 'checked_in', 'no_show', 'seen']
        )
        mock_crud_user_module.get_patient.assert_called_once_with(ANY, patient_id=str(patient_uuid))
        mock_crud_checkin_module.checkin.get_by_appointment_id.assert_called_once_with(ANY, appointment_id=str(appointment_uuid))

        assert len(response.json()) == 1
        assert response.json()[0]["patient_name"] == "Test Patient"
        assert response.json()[0]["status"] == "checked_in"
        assert response.json()[0]["ticket_number"] == "A001"
        assert response.json()[0]["ticket_sequence"] == 1
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/waiting-patients")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_schedule_belongs_to_another_doctor(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=str(uuid4())) # Another doctor
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/waiting-patients")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/waiting-patients")
        assert response.status_code == 400
        assert "只能查詢今日班表的候診病患。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_no_room_day(self, mock_get_schedule, mock_crud_room, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_crud_room.get_by_schedule_id.return_value = None # No RoomDay exists
        response = client.get(f"/api/v1/doctor/schedules/{str(uuid4())}/waiting-patients")
        assert response.status_code == 200
        assert len(response.json()) == 0
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_appointment.appointment_crud')
    @patch('app.api.routers.doctor_clinic_management.crud_user.get_patient')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin.checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_patient_not_found(self, mock_get_schedule, mock_crud_room, mock_crud_checkin, mock_get_patient, mock_crud_appointment, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        patient_uuid = uuid4()
        appointment_uuid = uuid4()

        mock_schedule = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        mock_crud_room.get_by_schedule_id.return_value = MagicMock(current_called_sequence=0)
        mock_appointment = MagicMock(appointment_id=str(appointment_uuid), patient_id=str(patient_uuid))
        mock_crud_appointment.get_multi_by_schedule_id.return_value = [mock_appointment]
        mock_crud_checkin.get_by_appointment_id.return_value = None # No checkin for this patient
        
        mock_get_patient.return_value = None # Patient not found

        response = client.get(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/waiting-patients")
        assert response.status_code == 200
        assert len(response.json()) == 0 # Patient info not added if patient is None
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_appointment.appointment_crud')
    @patch('app.api.routers.doctor_clinic_management.crud_user.get_patient')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin.checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_get_waiting_patients_no_checkin(self, mock_get_schedule, mock_crud_room, mock_crud_checkin, mock_get_patient, mock_crud_appointment, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        patient_uuid = uuid4()
        appointment_uuid = uuid4()

        mock_schedule = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        mock_crud_room.get_by_schedule_id.return_value = MagicMock(current_called_sequence=0)
        mock_appointment = MagicMock(appointment_id=str(appointment_uuid), patient_id=str(patient_uuid))
        mock_crud_appointment.get_multi_by_schedule_id.return_value = [mock_appointment]
        mock_crud_checkin.get_by_appointment_id.return_value = None # No checkin for this patient
        
        mock_patient = MagicMock(patient_id=str(patient_uuid), name="Test Patient")
        mock_get_patient.return_value = mock_patient

        response = client.get(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/waiting-patients")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["status"] == "pending" # Default status
        assert response.json()[0]["ticket_number"] == "N/A"
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.crud.crud_appointment.appointment_crud.update_status')
    @patch('app.api.routers.doctor_clinic_management.crud_user.get_patient')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin.checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_call_next_patient_success(self, mock_get_schedule, mock_crud_room, mock_crud_checkin, mock_get_patient, mock_update_appointment_status, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()
        checkin_uuid = uuid4()
        appointment_uuid = uuid4()

        mock_schedule = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_room_day = MagicMock(current_called_sequence=5)
        mock_crud_room.get_by_schedule_id.return_value = mock_room_day
        
        mock_called_checkin = Checkin(checkin_id=str(checkin_uuid), appointment_id=str(appointment_uuid))
        mock_crud_checkin.get_checkin_by_schedule_id_and_sequence.return_value = mock_called_checkin

        with patch.object(db_session, 'add'), \
             patch.object(db_session, 'commit'), \
             patch.object(db_session, 'refresh'):
            response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/call-next-patient")
            assert response.status_code == 200
            assert mock_room_day.current_called_sequence == 6
            mock_crud_checkin.get_checkin_by_schedule_id_and_sequence.assert_called_once_with(ANY, schedule_id=schedule_uuid, ticket_sequence=6)
            mock_update_appointment_status.assert_called_once_with(ANY, appointment_id=str(appointment_uuid), new_status="seen")
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_call_next_patient_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/call-next-patient")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_call_next_patient_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/call-next-patient")
        assert response.status_code == 400
        assert "只能叫號今日班表的病患。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_call_next_patient_clinic_not_open(self, mock_get_schedule, mock_crud_room, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_crud_room.get_by_schedule_id.return_value = None # Clinic not open
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/call-next-patient")
        assert response.status_code == 400
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_appointment.appointment_crud')
    @patch('app.api.routers.doctor_clinic_management.crud_checkin.checkin')
    @patch('app.api.routers.doctor_clinic_management.crud_room_day.room_day')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_call_next_patient_no_called_patient_checkin(self, mock_get_schedule, mock_crud_room, mock_crud_checkin, mock_crud_appointment, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid = uuid4()

        mock_schedule = Schedule(schedule_id=str(schedule_uuid), doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        mock_get_schedule.return_value = mock_schedule
        
        mock_room_day = MagicMock(current_called_sequence=5)
        mock_crud_room.get_by_schedule_id.return_value = mock_room_day
        
        mock_crud_checkin.get_checkin_by_schedule_id_and_sequence.return_value = None # No checkin found

        with patch.object(db_session, 'add'), \
             patch.object(db_session, 'commit'), \
             patch.object(db_session, 'refresh'):
            response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/call-next-patient")
            assert response.status_code == 200
            assert mock_room_day.current_called_sequence == 6
            mock_crud_checkin.get_checkin_by_schedule_id_and_sequence.assert_called_once_with(ANY, schedule_id=schedule_uuid, ticket_sequence=6)
            mock_crud_appointment.update_status.assert_not_called() # No appointment to update
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_mark_patient_no_show_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/checkins/{str(uuid4())}/mark-no-show")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_mark_patient_no_show_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/checkins/{str(uuid4())}/mark-no-show")
        assert response.status_code == 400
        assert "只能操作今日班表的報到記錄。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_mark_patient_no_show_http_exception(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, checkin_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.mark_no_show = AsyncMock(side_effect=HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Bad Request"))
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/checkins/{str(checkin_uuid)}/mark-no-show")
        assert response.status_code == 400
        assert "Bad Request" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_mark_patient_no_show_internal_server_error(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, checkin_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.mark_no_show = AsyncMock(side_effect=Exception("Service error"))
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/checkins/{str(checkin_uuid)}/mark-no-show")
        assert response.status_code == 500
        assert "標記未到失敗: Service error" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_re_check_in_patient_delegates_to_service(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, checkin_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.re_check_in = AsyncMock(return_value={"message": "Re-check-in success"})
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/checkins/{str(checkin_uuid)}/re-check-in")
        assert response.status_code == 200
        mock_queue_service_instance.re_check_in.assert_called_once_with(checkin_id=checkin_uuid)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_re_check_in_patient_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/checkins/{str(uuid4())}/re-check-in")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_re_check_in_patient_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/checkins/{str(uuid4())}/re-check-in")
        assert response.status_code == 400
        assert "只能操作今日班表的報到記錄。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_re_check_in_patient_http_exception(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, checkin_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.re_check_in = AsyncMock(side_effect=HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Bad Re-check-in Request"))
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/checkins/{str(checkin_uuid)}/re-check-in")
        assert response.status_code == 400
        assert "Bad Re-check-in Request" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_re_check_in_patient_internal_server_error(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, checkin_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.re_check_in = AsyncMock(side_effect=Exception("Re-check-in service error"))
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/checkins/{str(checkin_uuid)}/re-check-in")
        assert response.status_code == 500
        assert "補報到失敗: Re-check-in service error" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_doctor_manual_check_in_delegates_to_service(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, appointment_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.manual_check_in = AsyncMock(return_value={"message": "Manual check-in success"})
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/appointments/{str(appointment_uuid)}/check-in")
        assert response.status_code == 200
        mock_queue_service_instance.manual_check_in.assert_called_once_with(schedule_id=schedule_uuid, appointment_id=appointment_uuid)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_doctor_manual_check_in_schedule_not_found(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = None
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/appointments/{str(uuid4())}/check-in")
        assert response.status_code == 404
        assert "Schedule not found or does not belong to this doctor." in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_doctor_manual_check_in_schedule_not_today(self, mock_get_schedule, patch_get_taiwan_current_date, client, mock_doctor_user):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=date(2025, 12, 11)) # Not today
        response = client.post(f"/api/v1/doctor/schedules/{str(uuid4())}/appointments/{str(uuid4())}/check-in")
        assert response.status_code == 400
        assert "只能操作今日班表的報到記錄。" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_doctor_manual_check_in_http_exception(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, appointment_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.manual_check_in = AsyncMock(side_effect=HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Manual Check-in Bad Request"))
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/appointments/{str(appointment_uuid)}/check-in")
        assert response.status_code == 400
        assert "Manual Check-in Bad Request" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_clinic_management.QueueService')
    @patch('app.api.routers.doctor_clinic_management.crud_schedule.get_schedule')
    def test_doctor_manual_check_in_internal_server_error(self, mock_get_schedule, MockQueueService, patch_get_taiwan_current_date, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        schedule_uuid, appointment_uuid = uuid4(), uuid4()
        mock_get_schedule.return_value = Schedule(doctor_id=mock_doctor_user.doctor_id, date=patch_get_taiwan_current_date)
        
        mock_queue_service_instance = MagicMock()
        mock_queue_service_instance.manual_check_in = AsyncMock(side_effect=Exception("Manual check-in service error"))
        MockQueueService.return_value = mock_queue_service_instance
        
        response = client.post(f"/api/v1/doctor/schedules/{str(schedule_uuid)}/appointments/{str(appointment_uuid)}/check-in")
        assert response.status_code == 500
        assert "手動報到失敗: Manual check-in service error" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]