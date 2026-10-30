import pytest
from unittest.mock import patch, ANY, MagicMock
from uuid import uuid4
from datetime import datetime, date

from app.main import app
from app.api.dependencies import get_current_active_doctor
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.schemas.schedule import SchedulePublic, ScheduleDoctorPublic, DoctorLeaveRequestInput, LeaveRequestRangeCreate
from fastapi import HTTPException, status

# --- Test Setup ---
@pytest.fixture
def mock_doctor_user():
    return Doctor(doctor_id=str(uuid4()), name="Dr. Test", specialty="Testing", email="test@doctor.com", doctor_login_id="testdoc")

# ... (other code) ...

class TestDoctorSchedules:

    @patch('app.api.routers.doctor_schedules.crud_doctor.get_patients_by_doctor_id')
    def test_list_my_patients_success(self, mock_get_patients, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_patient_data_obj = Patient(
            patient_id=str(uuid4()), name="Test Patient", email="patient@test.com",
            card_number="A123", phone="0912345678", dob=date(1990, 1, 1),
            is_verified=True, created_at=datetime.now(), suspended_until=None
        )
        mock_get_patients.return_value = [mock_patient_data_obj]
        
        response = client.get("/api/v1/doctor-schedules/me/patients")

        assert response.status_code == 200
        response_json = response.json()
        assert len(response_json) == 1
        assert response_json[0]["patient_id"] == str(mock_patient_data_obj.patient_id)
        assert response_json[0]["name"] == mock_patient_data_obj.name
        mock_get_patients.assert_called_once_with(db=db_session, doctor_id=mock_doctor_user.doctor_id)
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.api.routers.doctor_schedules.crud_schedule.get_doctor_schedules')
    def test_list_my_schedules_success(self, mock_get_schedules, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_schedule_data_obj = MagicMock(
            schedule_id=str(uuid4()), doctor_id=str(mock_doctor_user.doctor_id), date=date(2025, 12, 10),
            time_period="morning", status="available", max_patients=20, booked_patients=5,
            created_at=datetime.now(), recurring_group_id=None,
            doctor_name=mock_doctor_user.name, specialty=mock_doctor_user.specialty
        )
        mock_get_schedules.return_value = [mock_schedule_data_obj]
        
        response = client.get("/api/v1/doctor-schedules/me/schedules")
        
        assert response.status_code == 200
        response_json = response.json()
        assert len(response_json) == 1
        assert response_json[0]["schedule_id"] == str(mock_schedule_data_obj.schedule_id)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_schedules.crud_schedule.get_doctor_schedules')
    def test_list_my_schedules_with_filters_success(self, mock_get_schedules, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_schedule_data_obj = MagicMock(
            schedule_id=str(uuid4()), doctor_id=str(mock_doctor_user.doctor_id), date=date(2025, 12, 10),
            time_period="morning", status="available", max_patients=20, booked_patients=5,
            created_at=datetime.now(), recurring_group_id=None,
            doctor_name=mock_doctor_user.name, specialty=mock_doctor_user.specialty
        )
        mock_get_schedules.return_value = [mock_schedule_data_obj]
        
        response = client.get("/api/v1/doctor-schedules/me/schedules?month=12&year=2025&time_period=morning")
        
        assert response.status_code == 200
        response_json = response.json()
        assert len(response_json) == 1
        mock_get_schedules.assert_called_once_with(
            db=db_session, doctor_id=mock_doctor_user.doctor_id, month=12, year=2025, time_period="morning"
        )
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.api.routers.doctor_schedules.schedule_service.request_doctor_leave')
    def test_submit_leave_request_success(self, mock_request_leave, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        schedule_id = str(uuid4())
        mock_request_leave.return_value = MagicMock(
            schedule_id=schedule_id, doctor_id=str(mock_doctor_user.doctor_id), date=date(2025, 12, 24),
            time_period="morning", status="leave_pending", max_patients=0, booked_patients=0,
            created_at=datetime.now(), recurring_group_id=None
        )
        leave_payload = {"date": "2025-12-24", "time_period": "morning", "reason": "Holiday"}

        response = client.post("/api/v1/doctor-schedules/me/leave-requests", json=leave_payload)

        assert response.status_code == 201
        assert response.json()["status"] == "leave_pending"
        
        mock_request_leave.assert_called_once()
        call_args, call_kwargs = mock_request_leave.call_args
        assert call_args[0] == db_session
        assert call_kwargs['doctor_id'] == mock_doctor_user.doctor_id
        assert isinstance(call_kwargs['leave_request_in'], DoctorLeaveRequestInput)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_schedules.schedule_service.request_doctor_leave')
    def test_submit_leave_request_internal_server_error(self, mock_request_leave, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_request_leave.side_effect = Exception("Service failed")
        leave_payload = {"date": "2025-12-24", "time_period": "morning", "reason": "Holiday"}

        response = client.post("/api/v1/doctor-schedules/me/leave-requests", json=leave_payload)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "Failed to submit leave request" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_schedules.schedule_service.request_doctor_leave')
    def test_submit_leave_request_http_exception(self, mock_request_leave, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_request_leave.side_effect = HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Test Conflict")
        leave_payload = {"date": "2025-12-24", "time_period": "morning", "reason": "Holiday"}

        response = client.post("/api/v1/doctor-schedules/me/leave-requests", json=leave_payload)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert "Test Conflict" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.api.routers.doctor_schedules.crud_user.get_patient')
    def test_get_my_patient_details_success(self, mock_get_patient_crud, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        patient_uuid = uuid4()
        patient_id_str = str(patient_uuid)
        
        mock_query_result = MagicMock()
        mock_query_result.filter.return_value.first.return_value = MagicMock(spec=Appointment)
        with patch.object(db_session, 'query', return_value=mock_query_result):
            mock_patient_obj = Patient(
                patient_id=patient_id_str, name="Specific Patient", email="specific@test.com",
                card_number="S123", phone="0911222333", dob=date(1995, 5, 5),
                is_verified=True, created_at=datetime.now(), suspended_until=None
            )
            mock_get_patient_crud.return_value = mock_patient_obj
            
            response = client.get(f"/api/v1/doctor-schedules/me/patients/{patient_id_str}")

            assert response.status_code == 200
            assert response.json()["name"] == "Specific Patient"
            mock_get_patient_crud.assert_called_once_with(db_session, patient_id=patient_uuid)
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.api.routers.doctor_schedules.crud_user.get_patient')
    def test_get_my_patient_details_forbidden(self, mock_get_patient_crud, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        patient_id = str(uuid4())
        
        mock_query_result = MagicMock()
        mock_query_result.filter.return_value.first.return_value = None
        with patch.object(db_session, 'query', return_value=mock_query_result):
            response = client.get(f"/api/v1/doctor-schedules/me/patients/{patient_id}")

            assert response.status_code == 403
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_schedules.crud_user.get_patient')
    def test_get_my_patient_details_patient_not_found(self, mock_get_patient_crud, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        patient_uuid = uuid4()
        patient_id_str = str(patient_uuid)
        
        mock_query_result = MagicMock()
        mock_query_result.filter.return_value.first.return_value = MagicMock(spec=Appointment) # Doctor has appointment
        with patch.object(db_session, 'query', return_value=mock_query_result):
            mock_get_patient_crud.return_value = None # Patient not found in crud_user
            
            response = client.get(f"/api/v1/doctor-schedules/me/patients/{patient_id_str}")

            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert "Patient not found" in response.json()["detail"]
            mock_get_patient_crud.assert_called_once_with(db_session, patient_id=patient_uuid)
        del app.dependency_overrides[get_current_active_doctor]


    @patch('app.api.routers.doctor_schedules.schedule_service.request_doctor_leave_range')
    def test_submit_leave_request_range_success(self, mock_request_range, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_request_range.return_value = [MagicMock(
            schedule_id=str(uuid4()), doctor_id=str(mock_doctor_user.doctor_id), date=date(2025, 12, 25),
            time_period="morning", status="leave_pending", max_patients=0, booked_patients=0,
            created_at=datetime.now(), recurring_group_id=None
        )]
        leave_payload = {
            "start_date": "2025-12-25", "end_date": "2025-12-26",
            "time_periods": ["morning"], "reason": "Long Holiday"
        }
        
        response = client.post("/api/v1/doctor-schedules/me/leave-requests/range", json=leave_payload)

        assert response.status_code == 201
        assert len(response.json()) == 1
        mock_request_range.assert_called_once()
        call_args, call_kwargs = mock_request_range.call_args
        assert call_args[0] == db_session
        assert call_kwargs['doctor_id'] == mock_doctor_user.doctor_id
        
        leave_request_arg = call_kwargs['leave_request_in']
        assert isinstance(leave_request_arg, LeaveRequestRangeCreate)
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_schedules.schedule_service.request_doctor_leave_range')
    def test_submit_leave_request_range_internal_server_error(self, mock_request_range, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_request_range.side_effect = Exception("Service failed during range request")
        leave_payload = {
            "start_date": "2025-12-25", "end_date": "2025-12-26",
            "time_periods": ["morning"], "reason": "Long Holiday"
        }
        
        response = client.post("/api/v1/doctor-schedules/me/leave-requests/range", json=leave_payload)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "Failed to submit leave request for range" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]

    @patch('app.api.routers.doctor_schedules.schedule_service.request_doctor_leave_range')
    def test_submit_leave_request_range_http_exception(self, mock_request_range, client, mock_doctor_user, db_session):
        app.dependency_overrides[get_current_active_doctor] = lambda: mock_doctor_user
        
        mock_request_range.side_effect = HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Range Conflict")
        leave_payload = {
            "start_date": "2025-12-25", "end_date": "2025-12-26",
            "time_periods": ["morning"], "reason": "Long Holiday"
        }
        
        response = client.post("/api/v1/doctor-schedules/me/leave-requests/range", json=leave_payload)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert "Range Conflict" in response.json()["detail"]
        del app.dependency_overrides[get_current_active_doctor]