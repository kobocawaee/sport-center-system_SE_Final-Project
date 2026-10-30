import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException, BackgroundTasks
import uuid
from datetime import date, datetime

# Assuming your project structure allows this import
# You might need to adjust the Python path for this to work
# (e.g., by running pytest from the root of your project)
from app.services.appointment_service import AppointmentService
from app.schemas.appointment import AppointmentCreate, AppointmentPublic
from app.models.schedule import Schedule
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.patient import Patient

# A fixture to instantiate the service for each test
@pytest.fixture
def appointment_service():
    return AppointmentService()

# A fixture for a mock database session
@pytest.fixture
def mock_db_session():
    return MagicMock()

# A fixture for a mock background tasks
@pytest.fixture
def mock_background_tasks():
    return MagicMock()


class TestAppointmentService:
    """Test suite for the AppointmentService."""

    # A helper to create mock Patient and Doctor objects for get_patient_appointments_with_details tests
    @pytest.fixture
    def setup_mock_query_results(self):
        patient_id = uuid.uuid4()
        doctor_id_1 = uuid.uuid4()
        doctor_id_2 = uuid.uuid4()

        mock_patient = Patient(patient_id=patient_id, name="Test Patient")
        mock_doctor_1 = Doctor(doctor_id=doctor_id_1, name="Dr. Alpha", specialty="General")
        mock_doctor_2 = Doctor(doctor_id=doctor_id_2, name="Dr. Beta", specialty="Pediatrics")

        mock_appointment_1 = Appointment(
            appointment_id=uuid.uuid4(), patient_id=patient_id, doctor_id=doctor_id_1,
            date=date(2025, 1, 10), time_period="morning", status="scheduled",
            created_at=datetime.now()
        )
        mock_appointment_2 = Appointment(
            appointment_id=uuid.uuid4(), patient_id=patient_id, doctor_id=doctor_id_2,
            date=date(2025, 1, 15), time_period="afternoon", status="confirmed",
            created_at=datetime.now()
        )
        mock_appointment_3 = Appointment(
            appointment_id=uuid.uuid4(), patient_id=patient_id, doctor_id=doctor_id_1,
            date=date(2025, 1, 5), time_period="night", status="completed",
            created_at=datetime.now()
        )
        mock_appointment_4 = Appointment(
            appointment_id=uuid.uuid4(), patient_id=patient_id, doctor_id=doctor_id_2,
            date=date(2025, 1, 20), time_period="morning", status="cancelled",
            created_at=datetime.now()
        )

        # Return tuples as if from a joined query
        return [
            (mock_appointment_1, mock_doctor_1, mock_patient),
            (mock_appointment_2, mock_doctor_2, mock_patient),
            (mock_appointment_3, mock_doctor_1, mock_patient),
            (mock_appointment_4, mock_doctor_2, mock_patient),
        ]


    # --- Tests for create_appointment ---

    def test_create_appointment_happy_path(self, appointment_service, mock_db_session, mock_background_tasks):
        """Test successful creation of an appointment."""
        patient_id = uuid.uuid4()
        doctor_id = uuid.uuid4()
        appointment_in = AppointmentCreate(
            doctor_id=doctor_id,
            date=date(2025, 12, 25),
            time_period="morning"
        )
        
        # Mock schedule
        mock_schedule = Schedule(
            schedule_id=uuid.uuid4(),
            doctor_id=doctor_id,
            date=appointment_in.date,
            time_period=appointment_in.time_period,
            max_patients=10,
            booked_patients=5
        )
        
        # Mock patient and doctor for email
        mock_patient = Patient(patient_id=patient_id, name="John Doe", email="john.doe@example.com")
        mock_doctor = Doctor(doctor_id=doctor_id, name="Dr. Smith", specialty="Cardiology")

        # Mock patient and doctor for email
        mock_patient = Patient(patient_id=patient_id, name="John Doe", email="john.doe@example.com")
        mock_doctor = Doctor(doctor_id=doctor_id, name="Dr. Smith", specialty="Cardiology")

        # Mock the Schedule query
        mock_schedule_query = MagicMock()
        mock_schedule_query.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule

        # Mock the Existing Appointment query (should return None)
        mock_existing_appointment_query = MagicMock()
        mock_existing_appointment_query.filter.return_value.first.return_value = None

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query
            elif model == Appointment:
                return mock_existing_appointment_query
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        # Patch the CRUD functions and email sender
        with patch('app.services.appointment_service.appointment_crud.create') as mock_crud_create, \
             patch('app.services.appointment_service.get_patient', return_value=mock_patient) as mock_get_patient, \
             patch('app.services.appointment_service.get_doctor', return_value=mock_doctor) as mock_get_doctor, \
             patch('app.services.appointment_service.email_sender.send_appointment_confirmation') as mock_send_email:

            mock_crud_create.return_value = Appointment(**appointment_in.model_dump(), patient_id=patient_id, schedule_id=mock_schedule.schedule_id)
            mock_crud_create.return_value.created_at = datetime.now() # Add created_at to mock appointment

            # Call the service method
            appointment_service.create_appointment(mock_db_session, patient_id=patient_id, appointment_in=appointment_in, background_tasks=mock_background_tasks)

            # Assertions
            assert mock_schedule.booked_patients == 6
            mock_db_session.add.assert_called_with(mock_schedule)
            mock_crud_create.assert_called_once()
            mock_db_session.commit.assert_called_once()
            mock_get_patient.assert_called_once_with(mock_db_session, patient_id=patient_id)
            mock_get_doctor.assert_called_once_with(mock_db_session, doctor_id=doctor_id)
            mock_background_tasks.add_task.assert_called_once()


    def test_create_appointment_schedule_not_found(self, appointment_service, mock_db_session, mock_background_tasks):
        """Test case where the requested schedule does not exist."""
        appointment_in = AppointmentCreate(doctor_id=uuid.uuid4(), date=date(2025, 12, 25), time_period="morning")

        # Mock the Schedule query to return None
        mock_schedule_query = MagicMock()
        mock_schedule_query.filter.return_value.with_for_update.return_value.first.return_value = None
        
        # Mock the Existing Appointment query (should not be called if schedule not found)
        mock_existing_appointment_query = MagicMock()
        mock_existing_appointment_query.filter.return_value.first.return_value = None

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query
            elif model == Appointment:
                return mock_existing_appointment_query
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        with pytest.raises(HTTPException) as excinfo:
            appointment_service.create_appointment(mock_db_session, patient_id=uuid.uuid4(), appointment_in=appointment_in, background_tasks=mock_background_tasks)
        
        assert excinfo.value.status_code == 404
        assert "Schedule not found" in excinfo.value.detail

    def test_create_appointment_slot_full(self, appointment_service, mock_db_session, mock_background_tasks):
        """Test case where the schedule is already full."""
        appointment_in = AppointmentCreate(doctor_id=uuid.uuid4(), date=date(2025, 12, 25), time_period="morning")
        
        mock_schedule = Schedule(max_patients=10, booked_patients=10)

        # Mock the Schedule query
        mock_schedule_query = MagicMock()
        mock_schedule_query.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule
        
        # Mock the Existing Appointment query (should return None)
        mock_existing_appointment_query = MagicMock()
        mock_existing_appointment_query.filter.return_value.first.return_value = None

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query
            elif model == Appointment:
                return mock_existing_appointment_query
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        with pytest.raises(HTTPException) as excinfo:
            appointment_service.create_appointment(mock_db_session, patient_id=uuid.uuid4(), appointment_in=appointment_in, background_tasks=mock_background_tasks)
        
        assert excinfo.value.status_code == 409
        assert "該時段已滿" in excinfo.value.detail

    def test_create_appointment_duplicate_booking(self, appointment_service, mock_db_session, mock_background_tasks):
        """Test case where the patient tries to book the same slot twice."""
        patient_id = uuid.uuid4()
        doctor_id = uuid.uuid4()
        appointment_in = AppointmentCreate(doctor_id=doctor_id, date=date(2025, 12, 25), time_period="morning")

        mock_schedule = Schedule(
            schedule_id=uuid.uuid4(),
            doctor_id=doctor_id,
            date=appointment_in.date,
            time_period=appointment_in.time_period,
            max_patients=10,
            booked_patients=5
        )

        # Mock the Schedule query
        mock_schedule_query = MagicMock()
        mock_schedule_query.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule

        # Mock finding an existing appointment for the same patient
        mock_existing_appointment_query = MagicMock()
        mock_existing_appointment_query.filter.return_value.first.return_value = Appointment()

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query
            elif model == Appointment:
                return mock_existing_appointment_query
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        with pytest.raises(HTTPException) as excinfo:
            appointment_service.create_appointment(mock_db_session, patient_id=patient_id, appointment_in=appointment_in, background_tasks=mock_background_tasks)

        assert excinfo.value.status_code == 409
        assert "您已預約此時段，請勿重複預約" in excinfo.value.detail

    def test_create_appointment_patient_not_found_for_email(self, appointment_service, mock_db_session, mock_background_tasks):
        patient_id = uuid.uuid4()
        doctor_id = uuid.uuid4()
        appointment_in = AppointmentCreate(doctor_id=doctor_id, date=date(2025, 12, 25), time_period="morning")
        mock_schedule = Schedule(schedule_id=uuid.uuid4(), doctor_id=doctor_id, date=appointment_in.date, time_period=appointment_in.time_period, max_patients=10, booked_patients=5)
        
        # Mock the Schedule query
        mock_schedule_query = MagicMock()
        mock_schedule_query.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule
        
        # Mock for existing appointment check (return None)
        mock_existing_appointment_query = MagicMock()
        mock_existing_appointment_query.filter.return_value.first.return_value = None

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query
            elif model == Appointment:
                return mock_existing_appointment_query
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        with patch('app.services.appointment_service.appointment_crud.create') as mock_crud_create, \
             patch('app.services.appointment_service.get_patient', return_value=None) as mock_get_patient, \
             patch('app.services.appointment_service.get_doctor', return_value=MagicMock()) as mock_get_doctor, \
             patch('app.services.appointment_service.email_sender.send_appointment_confirmation') as mock_send_email:

            mock_crud_create.return_value = Appointment(**appointment_in.model_dump(), patient_id=patient_id, schedule_id=mock_schedule.schedule_id)
            mock_crud_create.return_value.created_at = datetime.now() # Add created_at to mock appointment
            appointment_service.create_appointment(mock_db_session, patient_id=patient_id, appointment_in=appointment_in, background_tasks=mock_background_tasks)

            mock_background_tasks.add_task.assert_not_called() # Email should not be sent

    def test_create_appointment_doctor_not_found_for_email(self, appointment_service, mock_db_session, mock_background_tasks):
        patient_id = uuid.uuid4()
        doctor_id = uuid.uuid4()
        appointment_in = AppointmentCreate(doctor_id=doctor_id, date=date(2025, 12, 25), time_period="morning")
        mock_schedule = Schedule(schedule_id=uuid.uuid4(), doctor_id=doctor_id, date=appointment_in.date, time_period=appointment_in.time_period, max_patients=10, booked_patients=5)
        
        # Mock the Schedule query
        mock_schedule_query = MagicMock()
        mock_schedule_query.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule
        
        # Mock for existing appointment check (return None)
        mock_existing_appointment_query = MagicMock()
        mock_existing_appointment_query.filter.return_value.first.return_value = None

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query
            elif model == Appointment:
                return mock_existing_appointment_query
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        with patch('app.services.appointment_service.appointment_crud.create') as mock_crud_create, \
             patch('app.services.appointment_service.get_patient', return_value=MagicMock()) as mock_get_patient, \
             patch('app.services.appointment_service.get_doctor', return_value=None) as mock_get_doctor, \
             patch('app.services.appointment_service.email_sender.send_appointment_confirmation') as mock_send_email:

            mock_crud_create.return_value = Appointment(**appointment_in.model_dump(), patient_id=patient_id, schedule_id=mock_schedule.schedule_id)
            mock_crud_create.return_value.created_at = datetime.now() # Add created_at to mock appointment
            appointment_service.create_appointment(mock_db_session, patient_id=patient_id, appointment_in=appointment_in, background_tasks=mock_background_tasks)

            mock_background_tasks.add_task.assert_not_called() # Email should not be sent

    # --- Tests for get_patient_appointments_with_details ---

    def test_get_patient_appointments_no_filters(self, appointment_service, mock_db_session, setup_mock_query_results):
        patient_id = uuid.uuid4()
        
        # Configure the mock query to return filtered results
        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.join.return_value.filter.return_value = mock_query_chain # Chained joins and filter
        mock_query_chain.order_by.return_value.all.return_value = setup_mock_query_results

        mock_db_session.query.return_value = mock_query_chain

        results = appointment_service.get_patient_appointments_with_details(mock_db_session, patient_id=patient_id)

        assert len(results) == 4
        assert results[0].status == "scheduled" # Verify sorting
        assert results[1].status == "confirmed"
        assert results[2].status == "completed"
        assert results[3].status == "cancelled"

    def test_get_patient_appointments_with_date_filters(self, appointment_service, mock_db_session, setup_mock_query_results):
        patient_id = uuid.uuid4()
        start_date = "2025-01-08"
        end_date = "2025-01-15"

        mock_filtered_results = [
            setup_mock_query_results[0], # appointment_1 (Jan 10)
            setup_mock_query_results[1], # appointment_2 (Jan 15)
        ]

        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.join.return_value.filter.return_value = mock_query_chain
        mock_query_chain.filter.return_value = mock_query_chain # For date filters
        mock_query_chain.order_by.return_value.all.return_value = mock_filtered_results

        mock_db_session.query.return_value = mock_query_chain

        results = appointment_service.get_patient_appointments_with_details(mock_db_session, patient_id=patient_id, start_date=start_date, end_date=end_date)

        assert len(results) == 2
        assert results[0].date == date(2025, 1, 10)
        assert results[1].date == date(2025, 1, 15)

    def test_get_patient_appointments_with_status_filter(self, appointment_service, mock_db_session, setup_mock_query_results):
        patient_id = uuid.uuid4()
        statuses = ["scheduled", "completed"]

        mock_filtered_results = [
            setup_mock_query_results[0], # appointment_1 (scheduled)
            setup_mock_query_results[2], # appointment_3 (completed)
        ]

        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.join.return_value.filter.return_value = mock_query_chain
        mock_query_chain.filter.return_value = mock_query_chain # For status filter
        mock_query_chain.order_by.return_value.all.return_value = mock_filtered_results

        mock_db_session.query.return_value = mock_query_chain

        results = appointment_service.get_patient_appointments_with_details(mock_db_session, patient_id=patient_id, statuses=statuses)

        assert len(results) == 2
        assert results[0].status == "scheduled"
        assert results[1].status == "completed"

    def test_get_patient_appointments_empty_results(self, appointment_service, mock_db_session):
        patient_id = uuid.uuid4()
        
        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.join.return_value.filter.return_value = mock_query_chain
        mock_query_chain.order_by.return_value.all.return_value = [] # No results

        mock_db_session.query.return_value = mock_query_chain

        results = appointment_service.get_patient_appointments_with_details(mock_db_session, patient_id=patient_id)

        assert len(results) == 0

    def test_get_patient_appointments_all_filters(self, appointment_service, mock_db_session, setup_mock_query_results):
        patient_id = uuid.uuid4()
        start_date = "2025-01-01"
        end_date = "2025-01-10"
        statuses = ["scheduled"]

        mock_filtered_results = [
            setup_mock_query_results[0], # appointment_1 (Jan 10, scheduled)
        ]

        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.join.return_value.filter.return_value = mock_query_chain
        mock_query_chain.filter.return_value = mock_query_chain # For date filters and status filter
        mock_query_chain.order_by.return_value.all.return_value = mock_filtered_results

        mock_db_session.query.return_value = mock_query_chain

        results = appointment_service.get_patient_appointments_with_details(mock_db_session, patient_id=patient_id, start_date=start_date, end_date=end_date, statuses=statuses)

        assert len(results) == 1
        assert results[0].date == date(2025, 1, 10)
        assert results[0].status == "scheduled"
    
    # --- Tests for cancel_appointment ---

    def test_cancel_appointment_happy_path(self, appointment_service, mock_db_session):
        """Test successful cancellation of an appointment."""
        appointment_id = uuid.uuid4()
        patient_id = uuid.uuid4()
        
        mock_appointment = Appointment(
            appointment_id=appointment_id,
            patient_id=patient_id,
            doctor_id=uuid.uuid4(),
            date=date(2025, 12, 25),
            time_period="morning",
            status="scheduled"
        )
        mock_schedule = Schedule(booked_patients=5)

        # Mock DB queries
        mock_query = mock_db_session.query.return_value
        mock_filter = mock_query.filter.return_value
        mock_with_for_update = mock_filter.with_for_update.return_value
        # First call for appointment, second for schedule
        mock_with_for_update.first.side_effect = [mock_appointment, mock_schedule]

        # Call the service method
        result = appointment_service.cancel_appointment(mock_db_session, appointment_id=appointment_id, patient_id=patient_id)

        # Assertions
        assert result.status == "cancelled"
        assert mock_schedule.booked_patients == 4
        mock_db_session.add.assert_called()
        mock_db_session.commit.assert_called_once()
        mock_db_session.flush.assert_called_once()


    def test_cancel_appointment_not_found(self, appointment_service, mock_db_session):
        """Test cancelling an appointment that does not exist."""
        # Mock DB to find no appointment
        mock_query = mock_db_session.query.return_value
        mock_filter = mock_query.filter.return_value
        mock_with_for_update = mock_filter.with_for_update.return_value
        mock_with_for_update.first.return_value = None

        with pytest.raises(HTTPException) as excinfo:
            appointment_service.cancel_appointment(mock_db_session, appointment_id=uuid.uuid4(), patient_id=uuid.uuid4())

        assert excinfo.value.status_code == 404
        assert "預約不存在" in excinfo.value.detail

    def test_cancel_appointment_forbidden(self, appointment_service, mock_db_session):
        """Test cancelling an appointment that belongs to another patient."""
        appointment_id = uuid.uuid4()
        owner_patient_id = uuid.uuid4()
        attacker_patient_id = uuid.uuid4() # Different patient

        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=owner_patient_id, status="scheduled")
        
        # Mock DB to return the appointment
        mock_query = mock_db_session.query.return_value
        mock_filter = mock_query.filter.return_value
        mock_with_for_update = mock_filter.with_for_update.return_value
        mock_with_for_update.first.return_value = mock_appointment

        with pytest.raises(HTTPException) as excinfo:
            appointment_service.cancel_appointment(mock_db_session, appointment_id=appointment_id, patient_id=attacker_patient_id)
        
        assert excinfo.value.status_code == 403
        assert "您無權取消此預約" in excinfo.value.detail

    def test_cancel_appointment_invalid_status(self, appointment_service, mock_db_session):
        """Test cancelling an appointment with a non-cancellable status (e.g., 'completed')."""
        appointment_id = uuid.uuid4()
        patient_id = uuid.uuid4()
        
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id, status="completed")

        mock_query = mock_db_session.query.return_value
        mock_filter = mock_query.filter.return_value
        mock_with_for_update = mock_filter.with_for_update.return_value
        mock_with_for_update.first.return_value = mock_appointment
        
        with pytest.raises(HTTPException) as excinfo:
            appointment_service.cancel_appointment(mock_db_session, appointment_id=appointment_id, patient_id=patient_id)
            
        assert excinfo.value.status_code == 400
        assert "此預約狀態為 'completed'，無法取消" in excinfo.value.detail

    def test_cancel_appointment_booked_patients_zero_not_decremented(self, appointment_service, mock_db_session):
        appointment_id = uuid.uuid4()
        patient_id = uuid.uuid4()
        
        mock_appointment = Appointment(
            appointment_id=appointment_id,
            patient_id=patient_id,
            doctor_id=uuid.uuid4(),
            date=date(2025, 12, 25),
            time_period="morning",
            status="scheduled"
        )
        mock_schedule = Schedule(booked_patients=0) # Booked patients is 0

        # Mock DB queries
        mock_query = mock_db_session.query.return_value
        mock_filter = mock_query.filter.return_value
        mock_with_for_update = mock_filter.with_for_update.return_value
        # First call for appointment, second for schedule
        mock_with_for_update.first.side_effect = [mock_appointment, mock_schedule]

        # Call the service method
        result = appointment_service.cancel_appointment(mock_db_session, appointment_id=appointment_id, patient_id=patient_id)

        # Assertions
        assert result.status == "cancelled"
        assert mock_schedule.booked_patients == 0 # Should remain 0
        mock_db_session.add.assert_called_once_with(mock_appointment) # Only appointment should be added
        mock_db_session.commit.assert_called_once()
        mock_db_session.flush.assert_called_once()