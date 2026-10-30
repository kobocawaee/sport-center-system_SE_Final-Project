import pytest
from unittest.mock import MagicMock, patch, ANY
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
import uuid

from app.services.dashboard_service import get_admin_dashboard_stats
from app.models.appointment import Appointment
from app.models.checkin import Checkin
from app.models.schedule import Schedule
from app.models.doctor import Doctor
from app.schemas.dashboard import DashboardStats, ClinicLoad

@pytest.fixture
def mock_db_session():
    return MagicMock(spec=Session)

@pytest.fixture
def mock_doctor_obj():
    return Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Smith", specialty="Cardiology", email="smith@example.com", doctor_login_id="drsmith")

@pytest.fixture
def mock_appointment_obj(mock_doctor_obj):
    return Appointment(
        appointment_id=str(uuid.uuid4()),
        doctor_id=mock_doctor_obj.doctor_id,
        patient_id=str(uuid.uuid4()),
        date=date.today(),
        time_period="morning",
        status="scheduled"
    )

@pytest.fixture
def mock_checkin_obj(mock_appointment_obj):
    return Checkin(
        checkin_id=str(uuid.uuid4()),
        appointment_id=mock_appointment_obj.appointment_id,
        checkin_time=datetime.now(),
        status="checked_in",
        ticket_number="A001",
        ticket_sequence=1
    )

@pytest.fixture
def mock_schedule_obj(mock_doctor_obj):
    return Schedule(
        schedule_id=str(uuid.uuid4()),
        doctor_id=mock_doctor_obj.doctor_id,
        date=date.today(),
        time_period="morning",
        status="available",
        max_patients=10,
        booked_patients=5,
        created_at=datetime.now()
    )


def test_get_admin_dashboard_stats_no_department(mock_db_session, mock_doctor_obj, mock_appointment_obj, mock_checkin_obj, mock_schedule_obj):
    # --- Arrange ---
    today = date.today()

    # Mock Appointment query
    mock_appointment_query_chain = MagicMock()
    mock_appointment_query_chain.join.return_value = mock_appointment_query_chain
    mock_appointment_query_chain.filter.return_value = mock_appointment_query_chain
    mock_appointment_query_chain.count.side_effect = [
        10,  # total_appointments_today
        5,   # waiting_count (scheduled + checked_in)
        2,   # waiting_patients (in clinic_load loop)
    ]

    # Mock Checkin query
    mock_checkin_query_chain = MagicMock()
    mock_checkin_query_chain.join.return_value = mock_checkin_query_chain
    mock_checkin_query_chain.filter.return_value = mock_checkin_query_chain
    mock_checkin_query_chain.count.side_effect = [
        3,  # checked_in_count
        2,  # completed_count
        1,  # current_patients (in clinic_load loop)
    ]

    # Mock Doctor query
    mock_doctor_query_chain = MagicMock()
    mock_doctor_query_chain.all.return_value = [mock_doctor_obj] # A single doctor

    # Mock Schedule query
    mock_schedule_query_chain = MagicMock()
    mock_schedule_query_chain.filter.return_value = mock_schedule_query_chain
    mock_schedule_obj.appointments = [mock_appointment_obj] # Assign mock appointment
    mock_schedule_query_chain.all.return_value = [mock_schedule_obj] # One schedule for the doctor

    # Configure mock_db_session.query side_effect based on the model being queried
    def mock_db_query_side_effect(model):
        if model == Appointment:
            return mock_appointment_query_chain
        elif model == Checkin:
            return mock_checkin_query_chain
        elif model == Doctor:
            return mock_doctor_query_chain
        elif model == Schedule:
            return mock_schedule_query_chain
        return MagicMock() # Fallback

    mock_db_session.query.side_effect = mock_db_query_side_effect

    # Mock func.date and Appointment.status.in_
    # This might need patching at the module level
    with patch('app.services.dashboard_service.func.date', side_effect=lambda x: MagicMock()) as mock_func_date:
        # --- Act ---
        stats = get_admin_dashboard_stats(mock_db_session)

        # --- Assert ---
        assert stats.total_appointments_today == 10
        assert stats.checked_in_count == 3
        assert stats.waiting_count == 5
        assert stats.completed_count == 2
        assert len(stats.clinic_load) == 1
        assert stats.clinic_load[0].clinic_name == f"{mock_doctor_obj.name} 診間"
        assert stats.clinic_load[0].current_patients == 1
        assert stats.clinic_load[0].waiting_count == 2
        
        # Verify join calls for department == None path
        mock_appointment_query_chain.join.assert_any_call(Doctor, ANY) # Use ANY for the expression
        mock_checkin_query_chain.join.assert_any_call(Appointment, ANY) # Use ANY for the expression
        mock_checkin_query_chain.join.assert_any_call(Doctor, ANY) # Specific join conditions might vary
        
        # Verify func.date was called
        assert mock_func_date.called


def test_get_admin_dashboard_stats_with_department(mock_db_session, mock_doctor_obj, mock_appointment_obj, mock_checkin_obj, mock_schedule_obj):
    # --- Arrange ---
    department = "Cardiology"
    today = date.today()

    # Mock Appointment query
    mock_appointment_query_chain = MagicMock()
    mock_appointment_query_chain.join.return_value = mock_appointment_query_chain
    mock_appointment_query_chain.filter.return_value = mock_appointment_query_chain
    mock_appointment_query_chain.count.side_effect = [
        10,  # total_appointments_today
        5,   # waiting_count (scheduled + checked_in)
        2,   # waiting_patients (in clinic_load loop)
    ]

    # Mock Checkin query
    mock_checkin_query_chain = MagicMock()
    mock_checkin_query_chain.join.return_value = mock_checkin_query_chain
    mock_checkin_query_chain.filter.return_value = mock_checkin_query_chain
    mock_checkin_query_chain.count.side_effect = [
        3,  # checked_in_count
        2,  # completed_count
        1,  # current_patients (in clinic_load loop)
    ]

    # Mock Doctor query
    mock_doctor_query_chain = MagicMock()
    mock_doctor_query_chain.filter.return_value = mock_doctor_query_chain
    mock_doctor_query_chain.all.return_value = [mock_doctor_obj] # A single doctor

    # Mock Schedule query
    mock_schedule_query_chain = MagicMock()
    mock_schedule_query_chain.filter.return_value = mock_schedule_query_chain
    mock_schedule_obj.appointments = [mock_appointment_obj] # Assign mock appointment
    mock_schedule_query_chain.all.return_value = [mock_schedule_obj] # One schedule for the doctor

    # Configure mock_db_session.query side_effect based on the model being queried
    def mock_db_query_side_effect(model):
        if model == Appointment:
            return mock_appointment_query_chain
        elif model == Checkin:
            return mock_checkin_query_chain
        elif model == Doctor:
            return mock_doctor_query_chain
        elif model == Schedule:
            return mock_schedule_query_chain
        return MagicMock() # Fallback

    mock_db_session.query.side_effect = mock_db_query_side_effect

    with patch('app.services.dashboard_service.func.date', side_effect=lambda x: MagicMock()) as mock_func_date:
        # --- Act ---
        stats = get_admin_dashboard_stats(mock_db_session, department=department)

        # --- Assert ---
        assert stats.total_appointments_today == 10
        assert stats.checked_in_count == 3
        assert stats.waiting_count == 5
        assert stats.completed_count == 2
        assert len(stats.clinic_load) == 1
        assert stats.clinic_load[0].clinic_name == f"{mock_doctor_obj.name} 診間"
        assert stats.clinic_load[0].current_patients == 1
        assert stats.clinic_load[0].waiting_count == 2
        
        # Verify department filter calls
        mock_appointment_query_chain.filter.assert_any_call(ANY) # Use ANY for the expression
        mock_checkin_query_chain.filter.assert_any_call(ANY) # Use ANY for the expression
        mock_doctor_query_chain.filter.assert_any_call(ANY) # Use ANY for the expression

        # Verify func.date was called
        assert mock_func_date.called


def test_get_admin_dashboard_stats_no_doctors(mock_db_session):
    # --- Arrange ---
    department = "NonExistent"
    today = date.today()

    # Mock Appointment query
    mock_appointment_query_chain = MagicMock()
    mock_appointment_query_chain.join.return_value = mock_appointment_query_chain
    mock_appointment_query_chain.filter.return_value = mock_appointment_query_chain
    mock_appointment_query_chain.count.side_effect = [0, 0, 0] # No appointments

    # Mock Checkin query
    mock_checkin_query_chain = MagicMock()
    mock_checkin_query_chain.join.return_value = mock_checkin_query_chain
    mock_checkin_query_chain.filter.return_value = mock_checkin_query_chain
    mock_checkin_query_chain.count.side_effect = [0, 0, 0] # No checkins

    # Mock Doctor query to return no doctors
    mock_doctor_query_chain = MagicMock()
    mock_doctor_query_chain.filter.return_value = mock_doctor_query_chain
    mock_doctor_query_chain.all.return_value = [] # No doctors

    # Configure mock_db_session.query side_effect based on the model being queried
    def mock_db_query_side_effect(model):
        if model == Appointment:
            return mock_appointment_query_chain
        elif model == Checkin:
            return mock_checkin_query_chain
        elif model == Doctor:
            return mock_doctor_query_chain
        elif model == Schedule: # This branch is not hit in this specific test
            return MagicMock() # Will not be used
        return MagicMock() # Fallback

    mock_db_session.query.side_effect = mock_db_query_side_effect

    with patch('app.services.dashboard_service.func.date', side_effect=lambda x: MagicMock()) as mock_func_date:
        # --- Act ---
        stats = get_admin_dashboard_stats(mock_db_session, department=department)

        # --- Assert ---
        assert stats.total_appointments_today == 0
        assert stats.checked_in_count == 0
        assert stats.waiting_count == 0
        assert stats.completed_count == 0
        assert len(stats.clinic_load) == 0
        
        # Verify func.date was called
        assert mock_func_date.called
