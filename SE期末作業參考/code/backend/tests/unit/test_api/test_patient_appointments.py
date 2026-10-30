import pytest
from unittest.mock import MagicMock, patch, ANY # Import ANY
import uuid
from datetime import datetime, date
from fastapi import HTTPException, status # Import status
from fastapi.background import BackgroundTasks # Import BackgroundTasks

# Assuming main.py is in the backend/app directory
from app.main import app
from app.api.dependencies import get_db, get_current_patient
from app.schemas.appointment import AppointmentCreate, AppointmentPublic, AppointmentInDB
from app.schemas.schedule import SchedulePublic, ScheduleDoctorPublic
from app.schemas.doctor import DoctorPublic
from app.models.patient import Patient
from app.models.doctor import Doctor
from app.models.appointment import Appointment as AppointmentModel # Import Appointment model
from app.services.appointment_service import AppointmentService
from app.services.checkin_service import CheckinService

# --- Test Data ---
mock_patient_id = uuid.uuid4()
mock_doctor_id = uuid.uuid4()
mock_schedule_id = uuid.uuid4()
mock_appointment_id = uuid.uuid4()

# Updated mock_appointment_public_data to match AppointmentPublic schema requirements
# Ensuring all fields are present and in the correct format for direct validation
mock_appointment_public_data = AppointmentPublic(
    appointment_id=mock_appointment_id,
    patient_id=mock_patient_id,
    doctor_id=mock_doctor_id,
    status="scheduled",
    doctor_name="Dr. Test", # Actual string
    specialty="General", # Actual string
    patient_name="Patient Test", # Actual string
    schedule_id=mock_schedule_id,
    date=date(2023, 1, 1),
    time_period="morning",
    created_at=datetime.now(),
)


# Create a concrete AppointmentInDB instance for mocking (if needed, though AppointmentPublic is used above)
mock_appointment_in_db_instance = AppointmentInDB(
    appointment_id=mock_appointment_id,
    patient_id=mock_patient_id,
    doctor_id=mock_doctor_id,
    date=date(2023, 1, 1),
    time_period="morning",
    status="scheduled",
    created_at=datetime.now(),
)


# --- Test Suites ---

class TestPatientAppointments:

    @pytest.fixture
    def mock_patient_user(self):
        mock_patient_obj = MagicMock(spec=Patient, patient_id=mock_patient_id, name="Patient Test")
        return {
            "user_id": uuid.uuid4(),
            "role": "patient",
            "patient_id": mock_patient_id,
            "user_obj": mock_patient_obj
        }

    
    # Test POST /appointments
    @patch("app.api.routers.patient_appointments.crud_doctor.get_doctor")
    @patch("app.api.routers.patient_appointments.get_patient") # Corrected patch target
    @patch.object(AppointmentService, "create_appointment")
    def test_create_patient_appointment_success(
        self, mock_create_appointment, mock_get_patient, mock_get_doctor, client, mock_patient_user, db_session
    ):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        # mock_create_appointment should return an AppointmentModel instance
        # that the router can then use to construct AppointmentPublic
        mock_appointment_model_return = MagicMock(
            spec=AppointmentModel,
            appointment_id=mock_appointment_public_data.appointment_id,
            patient_id=mock_appointment_public_data.patient_id,
            doctor_id=mock_appointment_public_data.doctor_id,
            date=mock_appointment_public_data.date,
            time_period=mock_appointment_public_data.time_period,
            status=mock_appointment_public_data.status,
            created_at=mock_appointment_public_data.created_at,
        )
        mock_create_appointment.return_value = mock_appointment_model_return
        # Configure return values for name and specialty attributes directly
        mock_doctor_mock = MagicMock(spec=Doctor, doctor_id=mock_doctor_id)
        mock_doctor_mock.name = "Dr. Test"
        mock_doctor_mock.specialty = "General"
        mock_get_doctor.return_value = mock_doctor_mock

        mock_patient_mock = MagicMock(spec=Patient, patient_id=mock_patient_id)
        mock_patient_mock.name = "Patient Test"
        mock_get_patient.return_value = mock_patient_mock
        
        response = client.post(
            "/api/v1/patient/appointments",
            json={
                "doctor_id": str(mock_doctor_id), 
                "date": "2023-01-01", # Corrected field name
                "time_period": "morning", # Corrected field name
            }
        )
        assert response.status_code == 201
        assert response.json()["patient_id"] == str(mock_patient_id)
        assert response.json()["doctor_name"] == "Dr. Test"
        mock_create_appointment.assert_called_once_with(
            db_session,
            patient_id=mock_patient_user["patient_id"],
            appointment_in=ANY,
            background_tasks=ANY # Added
        )
        mock_get_doctor.assert_called_once_with(db_session, doctor_id=mock_doctor_id)
        mock_get_patient.assert_called_once_with(db_session, patient_id=mock_patient_id)
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.dependencies.get_current_patient") # Patch the dependency directly
    @patch.object(AppointmentService, "create_appointment")
    def test_create_patient_appointment_unauthorized(self, mock_create_appointment, mock_get_current_patient, client):
        mock_get_current_patient.side_effect = HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authenticated")
        response = client.post(
            "/api/v1/patient/appointments",
            json={
                "doctor_id": str(mock_doctor_id),
                "date": "2023-01-01",
                "time_period": "morning",
            }
        )
        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]
        mock_create_appointment.assert_not_called()

    @patch("app.api.routers.patient_appointments.crud_doctor.get_doctor")
    @patch("app.api.routers.patient_appointments.get_patient") # Corrected patch target
    @patch.object(AppointmentService, "create_appointment")
    def test_create_patient_appointment_service_exception(
        self, mock_create_appointment, mock_get_patient, mock_get_doctor, client, mock_patient_user, db_session # Added db_session
    ):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        mock_create_appointment.side_effect = HTTPException(status_code=400, detail="Invalid schedule")
        
        response = client.post(
            "/api/v1/patient/appointments",
            json={
                "doctor_id": str(mock_doctor_id),
                "date": "2023-01-01",
                "time_period": "morning",
            }
        )
        assert response.status_code == 400
        assert "Invalid schedule" in response.json()["detail"]
        mock_create_appointment.assert_called_once_with(
            db_session, # db_session is injected as a fixture, so it's a concrete object
            patient_id=mock_patient_user["patient_id"],
            appointment_in=ANY,
            background_tasks=ANY # Added
        )
        mock_get_doctor.assert_not_called() # Changed to assert_not_called
        mock_get_patient.assert_not_called() # Changed to assert_not_called
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.routers.patient_appointments.crud_doctor.get_doctor")
    @patch("app.api.routers.patient_appointments.get_patient")
    @patch.object(AppointmentService, "create_appointment")
    def test_create_patient_appointment_generic_exception(
        self, mock_create_appointment, mock_get_patient, mock_get_doctor, client, mock_patient_user, db_session
    ):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        mock_create_appointment.side_effect = Exception("Something went wrong during service call")
        
        response = client.post(
            "/api/v1/patient/appointments",
            json={
                "doctor_id": str(mock_doctor_id),
                "date": "2023-01-01",
                "time_period": "morning",
            }
        )
        assert response.status_code == 500
        assert "Failed to create appointment" in response.json()["detail"]
        mock_create_appointment.assert_called_once()
        mock_get_doctor.assert_not_called()
        mock_get_patient.assert_not_called()
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.routers.patient_appointments.crud_doctor.get_doctor")
    @patch("app.api.routers.patient_appointments.get_patient")
    @patch.object(AppointmentService, "create_appointment")
    def test_create_patient_appointment_doctor_not_found(
        self, mock_create_appointment, mock_get_patient, mock_get_doctor, client, mock_patient_user, db_session
    ):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_appointment_model_return = MagicMock(
            spec=AppointmentModel,
            appointment_id=mock_appointment_public_data.appointment_id,
            patient_id=mock_appointment_public_data.patient_id,
            doctor_id=mock_appointment_public_data.doctor_id,
            date=mock_appointment_public_data.date,
            time_period=mock_appointment_public_data.time_period,
            status=mock_appointment_public_data.status,
            created_at=mock_appointment_public_data.created_at,
        )
        mock_create_appointment.return_value = mock_appointment_model_return
        mock_get_doctor.return_value = None # Simulate doctor not found
        mock_get_patient.return_value = MagicMock(spec=Patient, name="Patient Test") # Patient found
        
        response = client.post(
            "/api/v1/patient/appointments",
            json={
                "doctor_id": str(mock_doctor_id),
                "date": "2023-01-01",
                "time_period": "morning",
            }
        )
        assert response.status_code == 500
        assert "Could not retrieve doctor or patient details" in response.json()["detail"]
        mock_create_appointment.assert_called_once()
        mock_get_doctor.assert_called_once()
        mock_get_patient.assert_called_once()
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.routers.patient_appointments.crud_doctor.get_doctor")
    @patch("app.api.routers.patient_appointments.get_patient")
    @patch.object(AppointmentService, "create_appointment")
    def test_create_patient_appointment_patient_not_found_enrichment(
        self, mock_create_appointment, mock_get_patient, mock_get_doctor, client, mock_patient_user, db_session
    ):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_appointment_model_return = MagicMock(
            spec=AppointmentModel,
            appointment_id=mock_appointment_public_data.appointment_id,
            patient_id=mock_appointment_public_data.patient_id,
            doctor_id=mock_appointment_public_data.doctor_id,
            date=mock_appointment_public_data.date,
            time_period=mock_appointment_public_data.time_period,
            status=mock_appointment_public_data.status,
            created_at=mock_appointment_public_data.created_at,
        )
        mock_create_appointment.return_value = mock_appointment_model_return
        mock_get_doctor.return_value = MagicMock(spec=Doctor, name="Dr. Test", specialty="General") # Doctor found
        mock_get_patient.return_value = None # Simulate patient not found
        
        response = client.post(
            "/api/v1/patient/appointments",
            json={
                "doctor_id": str(mock_doctor_id),
                "date": "2023-01-01",
                "time_period": "morning",
            }
        )
        assert response.status_code == 500
        assert "Could not retrieve doctor or patient details" in response.json()["detail"]
        mock_create_appointment.assert_called_once()
        mock_get_doctor.assert_called_once()
        mock_get_patient.assert_called_once()
        del app.dependency_overrides[get_current_patient]

    # Test POST /appointments/{appointment_id}/check-in

    @patch("app.services.checkin_service.get_patient") # Patch inside CheckinService module
    @patch("app.services.checkin_service.appointment_crud.get") # Patch inside CheckinService module
    @patch("app.api.routers.patient_appointments.CheckinService") # Patch the class itself to control instantiation
    def test_patient_check_in_generic_exception(self, MockCheckinService, mock_get_appointment, mock_get_patient, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_checkin_instance = MagicMock()
        MockCheckinService.return_value = mock_checkin_instance
        mock_checkin_instance.create_checkin.side_effect = Exception("Check-in process failed unexpectedly")
        
        mock_get_patient.return_value = MagicMock(spec=Patient, patient_id=mock_patient_id, name="Patient Test", suspended_until=None)
        mock_get_appointment.return_value = MagicMock(spec=AppointmentModel, appointment_id=mock_appointment_id, patient_id=mock_patient_id, doctor_id=mock_doctor_id, status="scheduled", date=date(2025,12,3), time_period="morning", schedule_id=mock_schedule_id)
        
        with patch.object(db_session, 'refresh', return_value=None):
            response = client.post(
                f"/api/v1/patient/appointments/{mock_appointment_id}/check-in",
                json={"checkin_method": "online"}
            )
            assert response.status_code == 500
            assert "報到失敗" in response.json()["detail"]
            MockCheckinService.assert_called_once_with(db_session)
            mock_checkin_instance.create_checkin.assert_called_once_with(
                db_session,
                patient_id=mock_patient_user["patient_id"], appointment_id=mock_appointment_id, checkin_method="online"
            )
        del app.dependency_overrides[get_current_patient]

    @patch("app.services.checkin_service.get_patient") # Patch inside CheckinService module
    @patch("app.services.checkin_service.appointment_crud.get") # Patch inside CheckinService module
    @patch("app.api.routers.patient_appointments.CheckinService") # Patch the class itself to control instantiation
    def test_patient_check_in_success(self, MockCheckinService, mock_get_appointment, mock_get_patient, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_checkin_instance = MagicMock()
        MockCheckinService.return_value = mock_checkin_instance
        mock_checkin_instance.create_checkin.return_value = {"message": "報到成功", "ticket_number": 1, "status": "checked_in"}
        
        # Mock dependencies that CheckinService's internal methods might call
        # These are now patched within the CheckinService module, not router
        mock_get_patient.return_value = MagicMock(spec=Patient, patient_id=mock_patient_id, name="Patient Test", suspended_until=None) # Set suspended_until
        mock_get_appointment.return_value = MagicMock(spec=AppointmentModel, appointment_id=mock_appointment_id, patient_id=mock_patient_id, doctor_id=mock_doctor_id, status="scheduled", date=date(2025,12,3), time_period="morning", schedule_id=mock_schedule_id) # Set date to current date

        with patch.object(db_session, 'refresh', return_value=None): # Patch db_session.refresh
            response = client.post(
                f"/api/v1/patient/appointments/{mock_appointment_id}/check-in",
                json={"checkin_method": "online"}
            )
            assert response.status_code == 200
            assert response.json()["message"] == "報到成功"
            MockCheckinService.assert_called_once_with(db_session) # Check if the class was instantiated with db_session
            mock_checkin_instance.create_checkin.assert_called_once_with(
                db_session, # The db parameter is now expected in create_checkin
                patient_id=mock_patient_user["patient_id"], appointment_id=mock_appointment_id, checkin_method="online"
            )
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.dependencies.get_current_patient") # Patch the dependency directly
    @patch("app.api.routers.patient_appointments.CheckinService")
    def test_patient_check_in_unauthorized(self, MockCheckinService, mock_get_current_patient, client):
        mock_get_current_patient.side_effect = HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authenticated")
        response = client.post(
            f"/api/v1/patient/appointments/{mock_appointment_id}/check-in",
            json={"checkin_method": "online"}
        )
        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]
        MockCheckinService.assert_not_called()

    @patch("app.services.checkin_service.get_patient")
    @patch("app.services.checkin_service.appointment_crud.get")
    @patch("app.api.routers.patient_appointments.CheckinService")
    def test_patient_check_in_service_exception(self, MockCheckinService, mock_get_appointment, mock_get_patient, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_checkin_instance = MagicMock()
        MockCheckinService.return_value = mock_checkin_instance
        mock_checkin_instance.create_checkin.side_effect = HTTPException(status_code=404, detail="Appointment not found")
        
        # Mock dependencies of CheckinService
        mock_get_patient.return_value = MagicMock(spec=Patient, patient_id=mock_patient_id, name="Patient Test", suspended_until=None)
        mock_get_appointment.return_value = MagicMock(spec=AppointmentModel, appointment_id=mock_appointment_id, patient_id=mock_patient_id, doctor_id=mock_doctor_id, status="scheduled", date=date(2025,12,3), time_period="morning", schedule_id=mock_schedule_id)
        
        with patch.object(db_session, 'refresh', return_value=None):
            response = client.post(
                f"/api/v1/patient/appointments/{mock_appointment_id}/check-in",
                json={"checkin_method": "online"}
            )
            assert response.status_code == 404
            assert "Appointment not found" in response.json()["detail"]
            MockCheckinService.assert_called_once_with(db_session)
            mock_checkin_instance.create_checkin.assert_called_once_with(
                db_session,
                patient_id=mock_patient_user["patient_id"], appointment_id=mock_appointment_id, checkin_method="online"
            )
        del app.dependency_overrides[get_current_patient]

    # Test GET /appointments
    @patch.object(AppointmentService, "get_patient_appointments_with_details")
    def test_list_patient_appointments_success(self, mock_get_patient_appointments_with_details, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        # Ensure mock_appointment_public_data is a dictionary for the return value
        mock_get_patient_appointments_with_details.return_value = [mock_appointment_public_data]
        
        response = client.get("/api/v1/patient/appointments")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["appointment_id"] == str(mock_appointment_id)
        mock_get_patient_appointments_with_details.assert_called_once_with(
            db_session,
            patient_id=mock_patient_user["patient_id"],
            start_date=None,
            end_date=None,
            statuses=None
        )
        del app.dependency_overrides[get_current_patient]

    @patch.object(AppointmentService, "get_patient_appointments_with_details")
    def test_list_patient_appointments_with_filters(self, mock_get_patient_appointments_with_details, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        # Ensure mock_appointment_public_data is a dictionary for the return value
        mock_get_patient_appointments_with_details.return_value = [mock_appointment_public_data]
        
        response = client.get("/api/v1/patient/appointments?start_date=2023-01-01&end_date=2023-01-31&statuses=scheduled")
        assert response.status_code == 200
        mock_get_patient_appointments_with_details.assert_called_once_with(
            db_session,
            patient_id=mock_patient_user["patient_id"],
            start_date="2023-01-01",
            end_date="2023-01-31",
            statuses=["scheduled"]
        )
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.dependencies.get_current_patient") # Patch the dependency directly
    @patch.object(AppointmentService, "get_patient_appointments_with_details")
    def test_list_patient_appointments_unauthorized(self, mock_get_patient_appointments_with_details, mock_get_current_patient, client):
        mock_get_current_patient.side_effect = HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authenticated")
        response = client.get("/api/v1/patient/appointments")
        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]
        mock_get_patient_appointments_with_details.assert_not_called()

    # Test DELETE /appointments/{appointment_id}
    @patch.object(AppointmentService, "cancel_appointment")
    def test_cancel_patient_appointment_success(self, mock_cancel_appointment, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_cancel_appointment.return_value = None # Assuming cancel_appointment doesn't return anything specific
        
        response = client.delete(f"/api/v1/patient/appointments/{mock_appointment_id}")
        assert response.status_code == 200
        assert response.json()["message"] == "預約已成功取消。"
        mock_cancel_appointment.assert_called_once_with(
            db_session,
            appointment_id=mock_appointment_id,
            patient_id=mock_patient_user["patient_id"]
        )
        del app.dependency_overrides[get_current_patient]

    @patch("app.api.dependencies.get_current_patient") # Patch the dependency directly
    @patch.object(AppointmentService, "cancel_appointment")
    def test_cancel_patient_appointment_unauthorized(self, mock_cancel_appointment, mock_get_current_patient, client):
        mock_get_current_patient.side_effect = HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authenticated")
        response = client.delete(f"/api/v1/patient/appointments/{mock_appointment_id}")
        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]
        mock_cancel_appointment.assert_not_called()

    @patch.object(AppointmentService, "cancel_appointment")
    def test_cancel_patient_appointment_service_exception(self, mock_cancel_appointment, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        mock_cancel_appointment.side_effect = HTTPException(status_code=404, detail="Appointment not found or not owned by patient")
        
        response = client.delete(f"/api/v1/patient/appointments/{mock_appointment_id}")
        assert response.status_code == 404
        assert "Appointment not found or not owned by patient" in response.json()["detail"]
        mock_cancel_appointment.assert_called_once_with(
            db_session,
            appointment_id=mock_appointment_id,
            patient_id=mock_patient_user["patient_id"]
        )
        del app.dependency_overrides[get_current_patient]

    # Test GET /schedules
    @patch("app.crud.crud_schedule.list_public_schedules")
    def test_list_schedules_for_patient_success(self, mock_list_public_schedules, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user # Patient can view public schedules
        
        mock_schedule_data_dict = {
            "schedule_id": str(mock_schedule_id),
            "doctor_id": str(mock_doctor_id),
            "doctor_name": "Dr. Test",
            "specialty": "General",
            "date": date(2023, 1, 1),
            "time_period": "morning",
            "status": "available",
            "max_patients": 10,
            "booked_patients": 0,
            "created_at": datetime.now().isoformat()
        }
        mock_list_public_schedules.return_value = [mock_schedule_data_dict]
        
        response = client.get("/api/v1/patient/schedules")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["schedule_id"] == str(mock_schedule_id)
        mock_list_public_schedules.assert_called_once_with(
            db_session,
            specialty=None,
            doctor_id=None,
            month=None,
            year=None,
            time_period=None
        )
        del app.dependency_overrides[get_current_patient]

    @patch("app.crud.crud_schedule.list_public_schedules")
    def test_list_schedules_for_patient_with_filters(self, mock_list_public_schedules, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_schedule_data_dict = {
            "schedule_id": str(mock_schedule_id),
            "doctor_id": str(mock_doctor_id),
            "doctor_name": "Dr. Test",
            "specialty": "General",
            "date": date(2023, 1, 1),
            "time_period": "morning",
            "status": "available",
            "max_patients": 10,
            "booked_patients": 0,
            "created_at": datetime.now().isoformat(),
        }
        mock_list_public_schedules.return_value = [mock_schedule_data_dict]
        
        response = client.get(f"/api/v1/patient/schedules?specialty=General&doctor_id={mock_doctor_id}&month=1&year=2023&time_period=morning")
        assert response.status_code == 200
        mock_list_public_schedules.assert_called_once_with(
            db_session,
            specialty="General",
            doctor_id=mock_doctor_id,
            month=1,
            year=2023,
            time_period="morning"
        )
        del app.dependency_overrides[get_current_patient]

    # Test GET /doctors
    @patch("app.crud.crud_doctor.list_doctors")
    def test_list_doctors_for_patient_success(self, mock_list_doctors, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user # Patient can view public doctor list
        
        mock_doctor_public_data_obj = DoctorPublic(
            doctor_id=mock_doctor_id,
            doctor_login_id = "doc_test",
            name="Dr. Test",
            specialty="General",
            email="dr.test@example.com",
            created_at=datetime.now()
        )
        mock_list_doctors.return_value = [mock_doctor_public_data_obj]
        
        response = client.get("/api/v1/patient/doctors")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["doctor_id"] == str(mock_doctor_id)
        mock_list_doctors.assert_called_once_with(
            db_session,
            specialty=None
        )
        del app.dependency_overrides[get_current_patient]

    @patch("app.crud.crud_doctor.list_doctors")
    def test_list_doctors_for_patient_with_specialty(self, mock_list_doctors, client, mock_patient_user, db_session):
        app.dependency_overrides[get_current_patient] = lambda: mock_patient_user
        
        mock_doctor_public_data_obj = DoctorPublic(
            doctor_id=mock_doctor_id,
            doctor_login_id = "doc_test",
            name="Dr. Test",
            specialty="General",
            email="dr.test@example.com",
            created_at=datetime.now()
        )
        mock_list_doctors.return_value = [mock_doctor_public_data_obj]
        
        response = client.get("/api/v1/patient/doctors?specialty=General")
        assert response.status_code == 200
        mock_list_doctors.assert_called_once_with(
            db_session,
            specialty="General"
        )
        del app.dependency_overrides[get_current_patient]
