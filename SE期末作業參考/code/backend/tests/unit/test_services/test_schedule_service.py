import pytest
from unittest.mock import MagicMock, call, patch, ANY
from uuid import uuid4
from datetime import date, datetime

from app.services.schedule_service import ScheduleService
from app.schemas.schedule import DoctorLeaveRequestInput, LeaveRequestRangeCreate, SchedulePublic
from app.models.schedule import Schedule
from app.models.leave_request import LeaveRequest
from fastapi import HTTPException

@pytest.fixture
def mock_db_session():
    """Fixture for a mock database session."""
    return MagicMock()

@pytest.fixture
def schedule_service():
    """Fixture to instantiate the ScheduleService."""
    return ScheduleService()

# A helper to create a complete mock schedule object for validation
def create_full_mock_schedule(**kwargs):
    defaults = {
        "schedule_id": str(uuid4()), # Ensure schedule_id is string
        "doctor_id": str(uuid4()), # Ensure doctor_id is string
        "date": date.today(),
        "time_period": "morning",
        "status": "available",
        "max_patients": 20,
        "booked_patients": 0,
        "created_at": datetime.now(),
        "recurring_group_id": None, # Explicitly set to None
    }
    defaults.update(kwargs)
    
    mock_obj = MagicMock(spec=Schedule)
    for key, value in defaults.items():
        setattr(mock_obj, key, value)
    return mock_obj


class TestRequestDoctorLeave:
    """Tests for the request_doctor_leave method."""

    def test_leave_with_existing_schedule_no_bookings(self, schedule_service, mock_db_session):
        # --- Arrange ---
        doctor_id = uuid4()
        leave_request_in = DoctorLeaveRequestInput(
            date=date(2025, 12, 10),
            time_period="morning",
            reason="Conference"
        )
        
        # Use the helper to create a complete mock object with "available" status
        mock_schedule = create_full_mock_schedule(
            doctor_id=str(doctor_id), # Ensure doctor_id is string
            date=leave_request_in.date,
            time_period=leave_request_in.time_period,
            status="available" # Explicitly set status to available
        )

        # Mock the query result for finding the schedule
        mock_schedule_query_chain = MagicMock()
        mock_schedule_query_chain.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule

        # Mock the query result for checking existing LeaveRequest
        mock_leave_request_query_chain = MagicMock()
        mock_leave_request_query_chain.filter.return_value.first.return_value = None # No existing leave request

        # Configure mock_db_session.query to return different mocks based on the model being queried
        def query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_chain
            elif model == LeaveRequest:
                return mock_leave_request_query_chain
            return MagicMock() # Fallback for any other unexpected queries

        mock_db_session.query.side_effect = query_side_effect

        # --- Act ---
        result = schedule_service.request_doctor_leave(db=mock_db_session, doctor_id=doctor_id, leave_request_in=leave_request_in)

        # --- Assert ---
        assert result.status == 'leave_pending'
        assert mock_schedule.status == 'leave_pending'
        assert mock_schedule.max_patients == 0
        
        assert mock_db_session.add.call_count == 1
        mock_db_session.commit.assert_called_once()
        mock_db_session.refresh.assert_called_once_with(mock_schedule)
        assert isinstance(mock_schedule.leave_request, LeaveRequest)
        assert mock_schedule.leave_request.reason == leave_request_in.reason

    def test_leave_with_no_existing_schedule_raises_404(self, schedule_service, mock_db_session):
        # --- Arrange ---
        doctor_id = uuid4()
        leave_request_in = DoctorLeaveRequestInput(date=date(2025, 12, 10), time_period="afternoon", reason="Personal")
        
        # Configure mock_db_session.query for the Schedule lookup
        mock_schedule_query_chain = MagicMock()
        mock_schedule_query_chain.filter.return_value.with_for_update.return_value.first.return_value = None # No schedule found
        
        # Configure mock_db_session.query for the LeaveRequest lookup (no existing leave request)
        mock_leave_request_query_chain = MagicMock()
        mock_leave_request_query_chain.filter.return_value.first.return_value = None

        def query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_chain
            elif model == LeaveRequest:
                return mock_leave_request_query_chain
            return MagicMock()

        mock_db_session.query.side_effect = query_side_effect

        # --- Act & Assert ---
        with pytest.raises(HTTPException) as excinfo:
            schedule_service.request_doctor_leave(db=mock_db_session, doctor_id=doctor_id, leave_request_in=leave_request_in)
        
        assert excinfo.value.status_code == 404
        assert "Schedule not found" in excinfo.value.detail

    def test_leave_with_booked_patients_raises_conflict(self, schedule_service, mock_db_session):
        # --- Arrange ---
        mock_schedule = create_full_mock_schedule(booked_patients=5)
        mock_db_session.query.return_value.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule

        # --- Act & Assert ---
        with pytest.raises(HTTPException) as excinfo:
            schedule_service.request_doctor_leave(db=mock_db_session, doctor_id=uuid4(), leave_request_in=DoctorLeaveRequestInput(date=date.today(), time_period="morning", reason="Test"))
        assert excinfo.value.status_code == 409

    def test_leave_with_existing_leave_request_raises_conflict(self, schedule_service, mock_db_session):
        # --- Arrange ---
        doctor_id = uuid4()
        leave_request_in = DoctorLeaveRequestInput(date=date(2025, 12, 10), time_period="morning", reason="Test")
        
        mock_schedule = create_full_mock_schedule(doctor_id=str(doctor_id), date=leave_request_in.date, time_period=leave_request_in.time_period)
        mock_existing_leave_request = LeaveRequest(schedule_id=str(mock_schedule.schedule_id), doctor_id=str(doctor_id), reason="Already on leave")

        def query_side_effect(model):
            if model == Schedule:
                mock_query_chain = MagicMock()
                mock_query_chain.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule
                return mock_query_chain
            elif model == LeaveRequest:
                mock_query_chain = MagicMock()
                mock_query_chain.filter.return_value.first.return_value = mock_existing_leave_request # Existing leave request found
                return mock_query_chain
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        # --- Act & Assert ---
        with pytest.raises(HTTPException) as excinfo:
            schedule_service.request_doctor_leave(db=mock_db_session, doctor_id=doctor_id, leave_request_in=leave_request_in)
        
        assert excinfo.value.status_code == 409
        assert "此班表已有停診申請，請勿重複申請。" in excinfo.value.detail

    def test_leave_with_exception_rolls_back_and_raises(self, schedule_service, mock_db_session):
        # --- Arrange ---
        doctor_id = uuid4()
        leave_request_in = DoctorLeaveRequestInput(date=date(2025, 12, 10), time_period="morning", reason="Test")
        mock_schedule = create_full_mock_schedule(doctor_id=str(doctor_id), date=leave_request_in.date, time_period=leave_request_in.time_period)

        def query_side_effect(model):
            if model == Schedule:
                mock_query_chain = MagicMock()
                mock_query_chain.filter.return_value.with_for_update.return_value.first.return_value = mock_schedule
                return mock_query_chain
            elif model == LeaveRequest:
                mock_query_chain = MagicMock()
                mock_query_chain.filter.return_value.first.return_value = None
                return mock_query_chain
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect
        mock_db_session.commit.side_effect = Exception("Database commit error") # Simulate an exception

        # --- Act & Assert ---
        with pytest.raises(Exception, match="Database commit error"):
            schedule_service.request_doctor_leave(db=mock_db_session, doctor_id=doctor_id, leave_request_in=leave_request_in)
        
        mock_db_session.rollback.assert_called_once()


class TestRequestDoctorLeaveRange:
    """Tests for the request_doctor_leave_range method."""

    def test_leave_range_no_conflicts(self, schedule_service, mock_db_session):
        # --- Arrange ---
        doctor_id_uuid = uuid4()
        doctor_id_str = str(doctor_id_uuid)
        leave_request_in = LeaveRequestRangeCreate(
            start_date=date(2025, 12, 15),
            end_date=date(2025, 12, 16),
            time_periods=["morning", "afternoon"],
            reason="Vacation"
        )
        
        mock_schedule_1 = create_full_mock_schedule(doctor_id=doctor_id_str, date=date(2025, 12, 15), time_period="morning", status="available")
        mock_schedule_2 = create_full_mock_schedule(doctor_id=doctor_id_str, date=date(2025, 12, 16), time_period="afternoon", status="available")

        # Mock db.add, db.commit, db.refresh to prevent side effects
        mock_db_session.add.side_effect = lambda obj: None
        mock_db_session.commit.side_effect = lambda: None
        mock_db_session.refresh.side_effect = lambda obj: None

        # Create the mock for Schedule queries
        mock_schedule_query_obj = MagicMock()
        mock_schedule_filter_obj = MagicMock()

        # Sequence of .first() calls when filtering with booked_patients > 0 (conflict check)
        mock_schedule_filter_obj.first.side_effect = [None, None, None, None] 

        # Sequence of .first() calls when filtering and using with_for_update (schedule retrieval)
        mock_schedule_filter_obj.with_for_update.return_value.first.side_effect = [
            mock_schedule_1, # 2025-12-15 morning
            None,            # 2025-12-15 afternoon
            None,            # 2025-12-16 morning
            mock_schedule_2, # 2025-12-16 afternoon
        ]
        
        # When filter() is called, it returns this mock_schedule_filter_obj
        mock_schedule_query_obj.filter.return_value = mock_schedule_filter_obj

        # Create the mock for LeaveRequest queries
        mock_leave_request_query_obj = MagicMock()
        mock_leave_request_query_obj.filter.return_value.first.return_value = None # Always returns None

        # Configure db.query() mock to return different mock_query_obj based on the model
        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_obj
            elif model == LeaveRequest:
                return mock_leave_request_query_obj
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect
        
        # --- Act ---
        results = schedule_service.request_doctor_leave_range(db=mock_db_session, doctor_id=doctor_id_uuid, leave_request_in=leave_request_in)

        # --- Assert ---
        assert len(results) == 2
        assert results[0].status == 'leave_pending'
        assert results[1].status == 'leave_pending'
        assert mock_db_session.add.call_count == 2 # 2 schedules + 2 leave requests
        mock_db_session.commit.assert_called_once()
        assert mock_db_session.refresh.call_count == 2
        assert mock_schedule_1.status == 'leave_pending'

    def test_leave_range_schedule_does_not_exist_in_second_loop_skip(self, schedule_service, mock_db_session):
        doctor_id_uuid = uuid4()
        doctor_id_str = str(doctor_id_uuid)
        leave_request_in = LeaveRequestRangeCreate(
            start_date=date(2025, 12, 15),
            end_date=date(2025, 12, 16),
            time_periods=["morning", "afternoon"],
            reason="Vacation"
        )
        
        # Mocking the queries to simulate some schedules existing and some not
        mock_schedule_query_obj = MagicMock()
        mock_schedule_filter_obj = MagicMock()

        # Initial conflict check (no booked patients)
        mock_schedule_filter_obj.first.side_effect = [None, None, None, None]

        # Second loop (schedule retrieval for update)
        mock_schedule_filter_obj.with_for_update.return_value.first.side_effect = [
            create_full_mock_schedule(doctor_id=doctor_id_str, date=date(2025, 12, 15), time_period="morning"), # Exists
            None, # 2025-12-15 afternoon - does not exist
            create_full_mock_schedule(doctor_id=doctor_id_str, date=date(2025, 12, 16), time_period="morning"), # Exists
            None, # 2025-12-16 afternoon - does not exist
        ]
        mock_schedule_query_obj.filter.return_value = mock_schedule_filter_obj

        mock_leave_request_query_obj = MagicMock()
        mock_leave_request_query_obj.filter.return_value.first.return_value = None # No existing leave requests

        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_obj
            elif model == LeaveRequest:
                return mock_leave_request_query_obj
            return MagicMock()
        mock_db_session.query.side_effect = db_query_side_effect

        mock_db_session.add.side_effect = lambda obj: None
        mock_db_session.commit.side_effect = lambda: None
        mock_db_session.refresh.side_effect = lambda obj: None

        results = schedule_service.request_doctor_leave_range(db=mock_db_session, doctor_id=doctor_id_uuid, leave_request_in=leave_request_in)

        assert len(results) == 2 # Only the two existing schedules should be updated
        assert all(s.status == 'leave_pending' for s in results)
        assert mock_db_session.add.call_count == 2 # Two schedules updated, two new leave requests
        mock_db_session.commit.assert_called_once()
        assert mock_db_session.refresh.call_count == 2

    def test_leave_range_existing_leave_request_in_second_loop_skip(self, schedule_service, mock_db_session):
        doctor_id_uuid = uuid4()
        doctor_id_str = str(doctor_id_uuid)
        leave_request_in = LeaveRequestRangeCreate(
            start_date=date(2025, 12, 15),
            end_date=date(2025, 12, 15),
            time_periods=["morning", "afternoon"],
            reason="Vacation"
        )
        
        mock_schedule_morning = create_full_mock_schedule(doctor_id=doctor_id_str, date=date(2025, 12, 15), time_period="morning")
        mock_schedule_afternoon = create_full_mock_schedule(doctor_id=doctor_id_str, date=date(2025, 12, 15), time_period="afternoon")
        
        mock_existing_leave_request_afternoon = LeaveRequest(schedule_id=str(mock_schedule_afternoon.schedule_id), doctor_id=doctor_id_str, reason="Existing Afternoon")

        mock_schedule_query_obj = MagicMock()
        mock_schedule_filter_obj = MagicMock()

        # Initial conflict check (no booked patients)
        mock_schedule_filter_obj.first.side_effect = [None, None]

        # Second loop (schedule retrieval for update)
        mock_schedule_filter_obj.with_for_update.return_value.first.side_effect = [
            mock_schedule_morning,
            mock_schedule_afternoon,
        ]
        mock_schedule_query_obj.filter.return_value = mock_schedule_filter_obj

        mock_leave_request_query_obj = MagicMock()
        # First call to LeaveRequest filter.first() returns None, second returns existing
        mock_leave_request_query_obj.filter.return_value.first.side_effect = [
            None, # For morning schedule
            mock_existing_leave_request_afternoon, # For afternoon schedule
        ]
        
        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_obj
            elif model == LeaveRequest:
                return mock_leave_request_query_obj
            return MagicMock()
        mock_db_session.query.side_effect = db_query_side_effect

        mock_db_session.add.side_effect = lambda obj: None
        mock_db_session.commit.side_effect = lambda: None
        mock_db_session.refresh.side_effect = lambda obj: None

        results = schedule_service.request_doctor_leave_range(db=mock_db_session, doctor_id=doctor_id_uuid, leave_request_in=leave_request_in)

        assert len(results) == 1 # Only the morning schedule should be updated
        assert results[0].status == 'leave_pending'
        assert results[0].time_period == "morning"
        assert mock_db_session.add.call_count == 1 # Only one schedule updated, one new leave request
        mock_db_session.commit.assert_called_once()
        assert mock_db_session.refresh.call_count == 1

    def test_leave_range_with_exception_rolls_back_and_raises(self, schedule_service, mock_db_session):
        doctor_id_uuid = uuid4()
        leave_request_in = LeaveRequestRangeCreate(
            start_date=date(2025, 12, 15),
            end_date=date(2025, 12, 15),
            time_periods=["morning"],
            reason="Vacation"
        )
        
        mock_schedule_query_obj = MagicMock()
        mock_schedule_filter_obj = MagicMock()
        mock_schedule_filter_obj.first.side_effect = [
            None, # Conflict check, no conflict
        ]
        mock_schedule_filter_obj.with_for_update.return_value.first.return_value = create_full_mock_schedule() # Return a schedule to update
        mock_schedule_query_obj.filter.return_value = mock_schedule_filter_obj

        mock_leave_request_query_obj = MagicMock()
        mock_leave_request_query_obj.filter.return_value.first.return_value = None
        
        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_obj
            elif model == LeaveRequest:
                return mock_leave_request_query_obj
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect

        mock_db_session.commit.side_effect = Exception("Database commit error")

        with pytest.raises(Exception, match="Database commit error"):
            schedule_service.request_doctor_leave_range(db=mock_db_session, doctor_id=doctor_id_uuid, leave_request_in=leave_request_in)
        
        mock_db_session.rollback.assert_called_once()

    def test_leave_range_with_conflict_raises_error(self, schedule_service, mock_db_session):
        # --- Arrange ---
        mock_conflict_schedule = create_full_mock_schedule(booked_patients=1)
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_conflict_schedule

        # --- Act & Assert ---
        with pytest.raises(HTTPException) as excinfo:
            schedule_service.request_doctor_leave_range(db=mock_db_session, doctor_id=uuid4(), leave_request_in=LeaveRequestRangeCreate(start_date=date.today(), end_date=date.today(), time_periods=["morning"], reason="Test"))

        assert excinfo.value.status_code == 409

    def test_leave_range_with_multiple_time_periods_and_dates(self, schedule_service, mock_db_session):
        # --- Arrange ---
        doctor_id_uuid = uuid4()
        doctor_id_str = str(doctor_id_uuid)
        leave_request_in = LeaveRequestRangeCreate(
            start_date=date(2025, 12, 15), # Monday
            end_date=date(2025, 12, 16),   # Tuesday
            time_periods=["morning", "afternoon"],
            reason="Extended leave"
        )
        
        # Define schedules that will be returned by the mocks
        # Monday Morning
        mock_mon_morning_schedule = create_full_mock_schedule(
            schedule_id=str(uuid4()), doctor_id=doctor_id_str, date=date(2025, 12, 15), time_period="morning", status="available", booked_patients=0
        )
        # Monday Afternoon - non-existent
        # Tuesday Morning
        mock_tue_morning_schedule = create_full_mock_schedule(
            schedule_id=str(uuid4()), doctor_id=doctor_id_str, date=date(2025, 12, 16), time_period="morning", status="available", booked_patients=0
        )
        # Tuesday Afternoon - has existing leave request
        mock_tue_afternoon_schedule = create_full_mock_schedule(
            schedule_id=str(uuid4()), doctor_id=doctor_id_str, date=date(2025, 12, 16), time_period="afternoon", status="available", booked_patients=0
        )
        mock_existing_tue_afternoon_leave_request = LeaveRequest(
            schedule_id=str(mock_tue_afternoon_schedule.schedule_id), doctor_id=doctor_id_str, reason="Existing"
        )

        # Mock db.add, db.commit, db.refresh
        mock_db_session.add.side_effect = lambda obj: None
        mock_db_session.commit.side_effect = lambda: None
        mock_db_session.refresh.side_effect = lambda obj: None

        # Create the mock for Schedule queries
        mock_schedule_query_obj = MagicMock()
        mock_schedule_filter_obj = MagicMock()

        # Sequence of .first() calls when filtering with booked_patients > 0 (conflict check - all None)
        mock_schedule_filter_obj.first.side_effect = [None, None, None, None] 

        # Sequence of .first() calls when filtering and using with_for_update (schedule retrieval)
        mock_schedule_filter_obj.with_for_update.return_value.first.side_effect = [
            mock_mon_morning_schedule,  # Mon Morning - exists
            None,                       # Mon Afternoon - does not exist
            mock_tue_morning_schedule,  # Tue Morning - exists
            mock_tue_afternoon_schedule,# Tue Afternoon - exists
        ]
        mock_schedule_query_obj.filter.return_value = mock_schedule_filter_obj

        # Create the mock for LeaveRequest queries
        mock_leave_request_query_obj = MagicMock()
        mock_leave_request_query_obj.filter.return_value.first.side_effect = [
            None, # Mon Morning - no existing leave
            None, # Tue Morning - no existing leave
            mock_existing_tue_afternoon_leave_request, # Tue Afternoon - has existing leave
        ]
        
        def db_query_side_effect(model):
            if model == Schedule:
                return mock_schedule_query_obj
            elif model == LeaveRequest:
                return mock_leave_request_query_obj
            return MagicMock()

        mock_db_session.query.side_effect = db_query_side_effect
        
        # --- Act ---
        results = schedule_service.request_doctor_leave_range(db=mock_db_session, doctor_id=doctor_id_uuid, leave_request_in=leave_request_in)

        # --- Assert ---
        # Only Mon Morning and Tue Morning schedules should be updated
        assert len(results) == 2
        assert results[0].status == 'leave_pending'
        assert results[0].date == date(2025, 12, 15)
        assert results[0].time_period == "morning"
        assert results[1].status == 'leave_pending'
        assert results[1].date == date(2025, 12, 16)
        assert results[1].time_period == "morning"

        # 2 schedules were added/updated, 2 leave requests were created (Mon Morning, Tue Morning)
        assert mock_db_session.add.call_count == 2
        mock_db_session.commit.assert_called_once()
        assert mock_db_session.refresh.call_count == 2

        assert mock_mon_morning_schedule.status == 'leave_pending'
        assert mock_tue_morning_schedule.status == 'leave_pending'
        assert mock_tue_afternoon_schedule.status == 'available' # Should not have been changed