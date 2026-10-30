import pytest
from unittest.mock import MagicMock, patch, ANY
from fastapi import HTTPException
import uuid
from datetime import date, datetime, timedelta

# Adjust the Python path if necessary
from app.services.checkin_service import CheckinService
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.room_day import RoomDay
from app.models.checkin import Checkin
from app.schemas.checkin import CheckinCreate
from app.schemas.room_day import RoomDayCreate


@pytest.fixture
def mock_db_session():
    """A fixture for a mock database session with transaction methods."""
    db_session = MagicMock()
    # Mock nested transactions
    nested_transaction = MagicMock()
    db_session.begin_nested.return_value = nested_transaction
    return db_session

@pytest.fixture
def checkin_service(mock_db_session):
    """Fixture to instantiate the service. Although the service takes db in init,
    the create_checkin method also takes it. We can test it as a static-like method."""
    # The service __init__ might not be used if create_checkin is called directly as a method
    # For this test, we will create an instance and call the method on it.
    return CheckinService(db=mock_db_session)


class TestCheckinService:
    """Test suite for the CheckinService."""

    # --- Test Data ---
    PATIENT_ID = uuid.uuid4()
    APPOINTMENT_ID = uuid.uuid4()
    SCHEDULE_ID = uuid.uuid4()
    DOCTOR_ID = uuid.uuid4()
    TODAY = date(2025, 12, 1)

    @pytest.fixture(autouse=True)
    def patch_datetime_now(self, mocker):
        """Patch datetime.now to control the current date in tests."""
        mock_date = datetime(2025, 12, 1, 10, 0, 0)
        # Patching inside the service's module to ensure it's the one being used
        mocker.patch('app.services.checkin_service.datetime', MagicMock(now=MagicMock(return_value=mock_date)))

    # --- Happy Path ---
    def test_create_checkin_happy_path_existing_roomday(self, checkin_service, mock_db_session):
        """Test successful check-in when RoomDay already exists."""
        
        # --- Arrange ---
        # Mock models
        mock_patient = Patient(patient_id=self.PATIENT_ID, suspended_until=None)
        mock_appointment = Appointment(
            appointment_id=self.APPOINTMENT_ID,
            patient_id=self.PATIENT_ID,
            schedule_id=self.SCHEDULE_ID,
            date=self.TODAY,
            status="confirmed"
        )
        mock_room_day = RoomDay(schedule_id=self.SCHEDULE_ID, next_sequence=5)
        
        def update_status_side_effect(db, appointment_id, new_status):
            mock_appointment.status = new_status

        # Mock CRUD calls
        with patch('app.services.checkin_service.get_patient', return_value=mock_patient) as mock_get_patient, \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment) as mock_apt_get, \
             patch.object(checkin_service.crud_room_day, 'get_by_schedule_id', return_value=mock_room_day) as mock_rd_get, \
             patch.object(checkin_service.crud_room_day, 'get_room_day_for_update', return_value=mock_room_day) as mock_rd_get_lock, \
             patch.object(checkin_service.appointment_crud, 'update_status') as mock_apt_update, \
             patch.object(checkin_service.crud_checkin, 'create') as mock_checkin_create:
            
            mock_apt_update.side_effect = update_status_side_effect
            mock_checkin_create.return_value = Checkin(checkin_id=uuid.uuid4())

            # --- Act ---
            result = checkin_service.create_checkin(
                db=mock_db_session,
                patient_id=self.PATIENT_ID,
                appointment_id=self.APPOINTMENT_ID,
                checkin_method="online"
            )

            # --- Assert ---
            mock_get_patient.assert_called_once_with(mock_db_session, patient_id=self.PATIENT_ID)
            mock_apt_get.assert_called_once_with(mock_db_session, appointment_id=self.APPOINTMENT_ID)
            mock_rd_get_lock.assert_called_once_with(mock_db_session, schedule_id=self.SCHEDULE_ID)
            
            assert mock_room_day.next_sequence == 6 # Check sequence increment
            mock_db_session.add.assert_called_with(mock_room_day)
            
            mock_apt_update.assert_called_once_with(mock_db_session, appointment_id=self.APPOINTMENT_ID, new_status="checked_in")
            
            mock_checkin_create.assert_called_once()
            # Check that the main transaction is committed
            assert mock_db_session.commit.call_count == 2 # Nested and main transaction
            
            assert result["ticket_number"] == "A005"
            assert result["status"] == "checked_in"

    def test_create_checkin_happy_path_new_roomday(self, checkin_service, mock_db_session):
        """Test successful check-in when RoomDay needs to be created."""
        
        # --- Arrange ---
        mock_patient = Patient(patient_id=self.PATIENT_ID, suspended_until=None)
        mock_appointment = Appointment(
            appointment_id=self.APPOINTMENT_ID,
            patient_id=self.PATIENT_ID,
            schedule_id=self.SCHEDULE_ID,
            date=self.TODAY,
            status="scheduled"
        )
        # RoomDay does not exist initially
        mock_new_room_day = RoomDay(schedule_id=self.SCHEDULE_ID, next_sequence=1)

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment), \
             patch.object(checkin_service.crud_room_day, 'get_by_schedule_id', return_value=None) as mock_rd_get, \
             patch.object(checkin_service.crud_room_day, 'create', return_value=mock_new_room_day) as mock_rd_create, \
             patch.object(checkin_service.crud_room_day, 'get_room_day_for_update', return_value=mock_new_room_day) as mock_rd_get_lock, \
             patch.object(checkin_service.appointment_crud, 'update_status'), \
             patch.object(checkin_service.crud_checkin, 'create') as mock_checkin_create:
            
            mock_checkin_create.return_value = Checkin(checkin_id=uuid.uuid4())

            # --- Act ---
            result = checkin_service.create_checkin(
                db=mock_db_session,
                patient_id=self.PATIENT_ID,
                appointment_id=self.APPOINTMENT_ID,
                checkin_method="kiosk"
            )

            # --- Assert ---
            mock_rd_get.assert_called_once()
            mock_rd_create.assert_called_once() # Ensure it's created
            mock_rd_get_lock.assert_called_once()
            assert mock_new_room_day.next_sequence == 2
            assert result["ticket_number"] == "A001"

    # --- Exception Paths ---

    @pytest.mark.parametrize("patient_exists, appointment_exists", [
        (False, True),
        (True, False),
    ])
    def test_create_checkin_patient_or_appointment_not_found(self, checkin_service, mock_db_session, patient_exists, appointment_exists):
        """Test check-in fails if patient or appointment is not found."""
        mock_patient = Patient() if patient_exists else None
        mock_appointment = Appointment() if appointment_exists else None

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment):
            
            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(mock_db_session, patient_id=self.PATIENT_ID, appointment_id=self.APPOINTMENT_ID, checkin_method="online")
            
            assert excinfo.value.status_code == 404

    def test_create_checkin_appointment_no_show(self, checkin_service, mock_db_session):
        """Test check-in fails if appointment status is 'no_show'."""
        mock_patient = Patient(patient_id=self.PATIENT_ID)
        mock_appointment = Appointment(appointment_id=self.APPOINTMENT_ID, patient_id=self.PATIENT_ID, status="no_show")

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment):

            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(mock_db_session, patient_id=self.PATIENT_ID, appointment_id=self.APPOINTMENT_ID, checkin_method="online")
            
            assert excinfo.value.status_code == 400
            assert "您已被標記為未到診" in excinfo.value.detail

    def test_create_checkin_forbidden_wrong_patient(self, checkin_service, mock_db_session):
        """Test check-in fails if appointment belongs to another patient."""
        another_patient_id = uuid.uuid4()
        mock_patient = Patient(patient_id=self.PATIENT_ID)
        mock_appointment = Appointment(appointment_id=self.APPOINTMENT_ID, patient_id=another_patient_id)

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment):

            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(mock_db_session, patient_id=self.PATIENT_ID, appointment_id=self.APPOINTMENT_ID, checkin_method="online")
            
            assert excinfo.value.status_code == 403

    def test_create_checkin_patient_suspended(self, checkin_service, mock_db_session):
        """Test check-in fails if patient is suspended for online check-in."""
        suspension_date = self.TODAY + timedelta(days=5)
        mock_patient = Patient(patient_id=self.PATIENT_ID, suspended_until=suspension_date)
        mock_appointment = Appointment(appointment_id=self.APPOINTMENT_ID, patient_id=self.PATIENT_ID, status="confirmed", date=self.TODAY)

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment):

            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(mock_db_session, patient_id=self.PATIENT_ID, appointment_id=self.APPOINTMENT_ID, checkin_method="online")
            
            assert excinfo.value.status_code == 403
            assert "您已被限制線上報到" in excinfo.value.detail

    def test_create_checkin_invalid_appointment_status(self, checkin_service, mock_db_session):
        """Test check-in fails for invalid appointment status like 'completed' or 'cancelled'."""
        mock_patient = Patient(patient_id=self.PATIENT_ID)
        mock_appointment = Appointment(appointment_id=self.APPOINTMENT_ID, patient_id=self.PATIENT_ID, status="completed", date=self.TODAY)

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment):

            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(mock_db_session, patient_id=self.PATIENT_ID, appointment_id=self.APPOINTMENT_ID, checkin_method="online")
            
            assert excinfo.value.status_code == 400
            assert "預約狀態為 'completed'，無法報到" in excinfo.value.detail

    def test_create_checkin_wrong_date(self, checkin_service, mock_db_session):
        """Test check-in fails if appointment date is not today."""
        wrong_date = self.TODAY + timedelta(days=1)
        mock_patient = Patient(patient_id=self.PATIENT_ID)
        mock_appointment = Appointment(appointment_id=self.APPOINTMENT_ID, patient_id=self.PATIENT_ID, status="confirmed", date=wrong_date)

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment):

            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(mock_db_session, patient_id=self.PATIENT_ID, appointment_id=self.APPOINTMENT_ID, checkin_method="online")
            
            assert excinfo.value.status_code == 400
            assert "只能在預約當天報到" in excinfo.value.detail

    def test_create_checkin_room_day_lock_failure(self, checkin_service, mock_db_session):
        """Test check-in fails if acquiring RoomDay lock returns None."""
        # --- Arrange ---
        mock_patient = Patient(patient_id=self.PATIENT_ID, suspended_until=None)
        mock_appointment = Appointment(
            appointment_id=self.APPOINTMENT_ID,
            patient_id=self.PATIENT_ID,
            schedule_id=self.SCHEDULE_ID,
            date=self.TODAY,
            status="confirmed"
        )
        mock_room_day = RoomDay(schedule_id=self.SCHEDULE_ID, next_sequence=5) # Initial RoomDay

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment), \
             patch.object(checkin_service.crud_room_day, 'get_by_schedule_id', return_value=mock_room_day), \
             patch.object(checkin_service.crud_room_day, 'get_room_day_for_update', return_value=None) as mock_rd_get_lock: # Simulate lock failure
            
            # --- Act & Assert ---
            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(
                    db=mock_db_session,
                    patient_id=self.PATIENT_ID,
                    appointment_id=self.APPOINTMENT_ID,
                    checkin_method="online"
                )
            
            assert excinfo.value.status_code == 500
            assert "Failed to acquire room day lock." in excinfo.value.detail
            mock_rd_get_lock.assert_called_once_with(mock_db_session, schedule_id=self.SCHEDULE_ID)
            mock_db_session.rollback.assert_called_once() # The nested transaction should rollback

    def test_create_checkin_room_day_nested_transaction_exception(self, checkin_service, mock_db_session):
        """Test check-in handles a generic exception during RoomDay operations."""
        # --- Arrange ---
        mock_patient = Patient(patient_id=self.PATIENT_ID, suspended_until=None)
        mock_appointment = Appointment(
            appointment_id=self.APPOINTMENT_ID,
            patient_id=self.PATIENT_ID,
            schedule_id=self.SCHEDULE_ID,
            date=self.TODAY,
            status="confirmed"
        )
        mock_room_day = RoomDay(schedule_id=self.SCHEDULE_ID, next_sequence=5)

        with patch('app.services.checkin_service.get_patient', return_value=mock_patient), \
             patch.object(checkin_service.appointment_crud, 'get', return_value=mock_appointment), \
             patch.object(checkin_service.crud_room_day, 'get_by_schedule_id', return_value=mock_room_day), \
             patch.object(checkin_service.crud_room_day, 'get_room_day_for_update', side_effect=Exception("DB connection lost")) as mock_rd_get_lock: # Simulate a generic exception
            
            # --- Act & Assert ---
            with pytest.raises(HTTPException) as excinfo:
                checkin_service.create_checkin(
                    db=mock_db_session,
                    patient_id=self.PATIENT_ID,
                    appointment_id=self.APPOINTMENT_ID,
                    checkin_method="online"
                )
            
            assert excinfo.value.status_code == 500
            assert "DB connection lost" in excinfo.value.detail
            mock_rd_get_lock.assert_called_once_with(mock_db_session, schedule_id=self.SCHEDULE_ID)
            mock_db_session.rollback.assert_called_once() # The nested transaction should rollback


