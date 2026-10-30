import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta, date as real_date
import calendar
from typing import Optional
from unittest.mock import patch

from app.crud import crud_schedule, crud_doctor, crud_leave_request
from app.schemas.schedule import (
    ScheduleCreate,
    ScheduleUpdate,
    ScheduleRecurringCreate,
    ScheduleRecurringUpdate,
    DoctorLeaveRequestInput,
)
from app.schemas.doctor import DoctorCreate
from app.models.schedule import Schedule
from app.models.doctor import Doctor
from app.models.leave_request import LeaveRequest
from fastapi import HTTPException, status
from app.services.schedule_service import ScheduleService

# --- Test Data Generation Helpers ---
def create_test_doctor(db: Session, specialty: str = "General") -> Doctor:
    doctor_in = DoctorCreate(
        name=f"Dr. {uuid.uuid4().hex[:4]}",
        email=f"doctor_{uuid.uuid4().hex[:8]}@example.com",
        specialty=specialty,
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

def generate_schedule_create_data(
    doctor_id: uuid.UUID,
    date_val: date = date.today(),
    time_period_val: str = "morning",
    status_val: str = "available",
    max_patients_val: int = 10,
    recurring_group_id: Optional[uuid.UUID] = None
) -> ScheduleCreate:
    return ScheduleCreate(
        doctor_id=doctor_id,
        date=date_val,
        time_period=time_period_val,
        max_patients=max_patients_val,
        status=status_val,
        recurring_group_id=recurring_group_id
    )

def generate_recurring_create_data(
    doctor_id: uuid.UUID,
    start_date_val: date = date.today(),
    months_to_create_val: int = 1,
    day_of_week_val: int = 0, # Monday
    time_period_val: str = "morning",
    max_patients_val: int = 10
) -> ScheduleRecurringCreate:
    return ScheduleRecurringCreate(
        doctor_id=doctor_id,
        start_date=start_date_val,
        months_to_create=months_to_create_val,
        day_of_week=day_of_week_val,
        time_period=time_period_val,
        max_patients=max_patients_val
    )

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_schedule_prerequisites(db_session: Session):
    doctor = create_test_doctor(db_session)
    return doctor

# --- Tests for crud_schedule ---

def test_create_schedule(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    schedule = crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    assert schedule.schedule_id is not None
    assert schedule.doctor_id == doctor.doctor_id
    assert schedule.date == schedule_in.date
    assert schedule.time_period == schedule_in.time_period
    assert schedule.status == "available"
    assert schedule.max_patients == schedule_in.max_patients
    assert schedule.booked_patients == 0
    assert isinstance(schedule.created_at, datetime)

    # Verify it can be retrieved
    retrieved_schedule = db_session.query(Schedule).filter(Schedule.schedule_id == schedule.schedule_id).first()
    assert retrieved_schedule is not None
    assert retrieved_schedule.doctor_id == doctor.doctor_id

def test_create_schedule_conflict(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.create_schedule(db_session, schedule_in=schedule_in)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "該醫師在指定日期和時段已有班表" in excinfo.value.detail

def test_get_schedule(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    created_schedule = crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    fetched_schedule = crud_schedule.get_schedule(db_session, schedule_id=created_schedule.schedule_id)
    assert fetched_schedule is not None
    assert fetched_schedule.schedule_id == created_schedule.schedule_id

    # Test with non-existent ID
    non_existent_schedule = crud_schedule.get_schedule(db_session, schedule_id=uuid.uuid4())
    assert non_existent_schedule is None

def test_update_schedule(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    created_schedule = crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    update_data = ScheduleUpdate(max_patients=15, status="cancelled")
    updated_schedule = crud_schedule.update_schedule(db_session, schedule_id=created_schedule.schedule_id, schedule_in=update_data)

    assert updated_schedule is not None
    assert updated_schedule.schedule_id == created_schedule.schedule_id
    assert updated_schedule.max_patients == update_data.max_patients
    assert updated_schedule.status == update_data.status

    # Verify persistence
    retrieved_schedule = crud_schedule.get_schedule(db_session, schedule_id=created_schedule.schedule_id)
    assert retrieved_schedule.max_patients == update_data.max_patients
    assert retrieved_schedule.status == update_data.status

    # Test updating non-existent schedule
    non_existent_update = crud_schedule.update_schedule(db_session, schedule_id=uuid.uuid4(), schedule_in=update_data)
    assert non_existent_update is None

def test_update_schedule_conflict(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule1_in = generate_schedule_create_data(doctor.doctor_id, date_val=date(2023,1,1), time_period_val="morning")
    schedule1 = crud_schedule.create_schedule(db_session, schedule_in=schedule1_in)

    schedule2_in = generate_schedule_create_data(doctor.doctor_id, date_val=date(2023,1,2), time_period_val="morning")
    schedule2 = crud_schedule.create_schedule(db_session, schedule_in=schedule2_in)

    # Try to update schedule2 to conflict with schedule1
    update_data = ScheduleUpdate(date=date(2023,1,1), time_period="morning")
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.update_schedule(db_session, schedule_id=schedule2.schedule_id, schedule_in=update_data)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "該醫師在指定日期和時段已有班表" in excinfo.value.detail

def test_delete_schedule(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    created_schedule = crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    deleted_schedule = crud_schedule.delete_schedule(db_session, schedule_id=created_schedule.schedule_id)
    assert deleted_schedule is not None
    assert deleted_schedule.schedule_id == created_schedule.schedule_id

    # Verify it's actually deleted
    retrieved_schedule = crud_schedule.get_schedule(db_session, schedule_id=created_schedule.schedule_id)
    assert retrieved_schedule is None

    # Test deleting non-existent schedule
    non_existent_delete = crud_schedule.delete_schedule(db_session, schedule_id=uuid.uuid4())
    assert non_existent_delete is None

def test_list_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    doctor2 = create_test_doctor(db_session, specialty="Pediatrics")

    schedule1 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=date(2023,1,1), time_period_val="morning"))
    schedule2 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=date(2023,1,2), time_period_val="afternoon"))
    schedule3 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor2.doctor_id, date_val=date(2023,1,1), time_period_val="morning"))

    # Test listing all
    all_schedules = crud_schedule.list_schedules(db_session)
    assert len(all_schedules) == 3

    # Test filter by doctor_ids
    schedules_by_doctor = crud_schedule.list_schedules(db_session, doctor_ids=[doctor.doctor_id])
    assert len(schedules_by_doctor) == 2
    assert all(s.doctor_id == doctor.doctor_id for s in schedules_by_doctor)

    # Test filter by date_str
    schedules_by_date = crud_schedule.list_schedules(db_session, date_str="2023-01-01")
    assert len(schedules_by_date) == 2
    assert all(s.date == date(2023,1,1) for s in schedules_by_date)

    # Test filter by month and year
    schedules_by_month_year = crud_schedule.list_schedules(db_session, month=1, year=2023)
    assert len(schedules_by_month_year) == 3

    # Test skip and limit
    limited_schedules = crud_schedule.list_schedules(db_session, skip=1, limit=1)
    assert len(limited_schedules) == 1

    # Test invalid date_str format
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.list_schedules(db_session, date_str="invalid-date")
    assert excinfo.value.status_code == status.HTTP_400_BAD_REQUEST
    assert "Invalid date format" in excinfo.value.detail

    # Test combined filters (specialty and date_str)
    combined_schedules = crud_schedule.list_schedules(db_session, specialty="General", date_str="2023-01-01")
    assert len(combined_schedules) == 1
    assert combined_schedules[0].doctor_id == doctor.doctor_id
    assert combined_schedules[0].date == date(2023,1,1)

    # Test skip and limit
    limited_schedules = crud_schedule.list_schedules(db_session, skip=1, limit=1)
    assert len(limited_schedules) == 1

    # Test invalid date_str format
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.list_schedules(db_session, date_str="invalid-date")
    assert excinfo.value.status_code == status.HTTP_400_BAD_REQUEST
    assert "Invalid date format" in excinfo.value.detail

    # Test combined filters (specialty and date_str)
    combined_schedules = crud_schedule.list_schedules(db_session, specialty="General", date_str="2023-01-01")
    assert len(combined_schedules) == 1
    assert combined_schedules[0].doctor_id == doctor.doctor_id
    assert combined_schedules[0].date == date(2023,1,1)

def test_list_schedules_filter_month_december(db_session: Session):
    with patch('app.crud.crud_schedule.date') as mock_date:
        mock_date.today.return_value = real_date(2024, 12, 10) # Mock date to a December date
        mock_date.side_effect = real_date # Allow normal date creation
        
        doctor = create_test_doctor(db_session, specialty="General")
        # Use mocked year for testing the 'elif month:' block behavior
        fixed_dec_date = mock_date.today().replace(day=10) 
        dec_schedule = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=fixed_dec_date, time_period_val="morning"))
        
        schedules = crud_schedule.list_schedules(db_session, month=12) # Only pass month
        assert any(s.schedule_id == dec_schedule.schedule_id for s in schedules)
        db_session.delete(dec_schedule)
        db_session.delete(doctor)
        db_session.commit()

def test_list_schedules_filter_month_non_december(db_session: Session):
    with patch('app.crud.crud_schedule.date') as mock_date:
        mock_date.today.return_value = real_date(2024, 11, 10) # Mock date to a non-December date
        mock_date.side_effect = real_date # Allow normal date creation

        doctor = create_test_doctor(db_session, specialty="General")
        # Use mocked year for testing the 'elif month:' block behavior
        fixed_nov_date = mock_date.today().replace(day=10) 
        nov_schedule = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=fixed_nov_date, time_period_val="morning"))
        
        schedules = crud_schedule.list_schedules(db_session, month=11) # Only pass month
        assert any(s.schedule_id == nov_schedule.schedule_id for s in schedules)
        db_session.delete(nov_schedule)
        db_session.delete(doctor)
        db_session.commit()

def test_list_schedules_filter_year_only(db_session: Session):
    doctor = create_test_doctor(db_session, specialty="General")
    fixed_year_date_2025 = date(2025, 6, 15)
    year_schedule = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=fixed_year_date_2025, time_period_val="morning"))

    schedules = crud_schedule.list_schedules(db_session, year=2025)
    assert any(s.schedule_id == year_schedule.schedule_id for s in schedules)
    db_session.delete(year_schedule)
    db_session.delete(doctor)
    db_session.commit()


def test_get_doctor_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule1 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=date(2023,1,1), time_period_val="morning"))
    schedule2 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=date(2023,1,1), time_period_val="afternoon"))

    doctor_schedules = crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, date_str="2023-01-01")
    assert len(doctor_schedules) == 2
    assert doctor_schedules[0]["doctor_name"] == doctor.name
    assert doctor_schedules[0]["specialty"] == doctor.specialty
    assert doctor_schedules[0]["time_period"] == "morning" # Verify order
    assert doctor_schedules[1]["time_period"] == "afternoon"

    # Test invalid date_str format
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, date_str="invalid-date")
    assert excinfo.value.status_code == status.HTTP_400_BAD_REQUEST
    assert "Invalid date format" in excinfo.value.detail

    # Test combined filters
    combined_schedules = crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, date_str="2023-01-01", time_period="morning")
    assert len(combined_schedules) == 1
    assert combined_schedules[0]["time_period"] == "morning"

    # Test combined filters
    combined_schedules = crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, date_str="2023-01-01", time_period="morning")
    assert len(combined_schedules) == 1
    assert combined_schedules[0]["time_period"] == "morning"

def test_get_doctor_schedules_filter_month_december(db_session: Session):
    with patch('app.crud.crud_schedule.date') as mock_date:
        mock_date.today.return_value = real_date(2024, 12, 10) # Mock date to a December date
        mock_date.side_effect = real_date # Allow normal date creation
        
        doctor = create_test_doctor(db_session, specialty="General")
        # Use mocked year for testing the 'elif month:' block behavior
        fixed_dec_date = mock_date.today().replace(day=10) 
        dec_schedule = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=fixed_dec_date, time_period_val="morning"))
        
        schedules = crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, month=12) # Only pass month
        assert any(s["schedule_id"] == str(dec_schedule.schedule_id) for s in schedules)
        db_session.delete(dec_schedule)
        db_session.delete(doctor)
        db_session.commit()

def test_get_doctor_schedules_filter_month_non_december(db_session: Session):
    with patch('app.crud.crud_schedule.date') as mock_date:
        mock_date.today.return_value = real_date(2024, 11, 10) # Mock date to a non-December date
        mock_date.side_effect = real_date # Allow normal date creation

        doctor = create_test_doctor(db_session, specialty="General")
        # Use mocked year for testing the 'elif month:' block behavior
        fixed_nov_date = mock_date.today().replace(day=10) 
        nov_schedule = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=fixed_nov_date, time_period_val="morning"))
        
        schedules = crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, month=11) # Only pass month
        assert any(s["schedule_id"] == str(nov_schedule.schedule_id) for s in schedules)
        db_session.delete(nov_schedule)
        db_session.delete(doctor)
        db_session.commit()

def test_get_doctor_schedules_filter_year_only(db_session: Session):
    doctor = create_test_doctor(db_session, specialty="General")
    fixed_year_date_2025 = date(2025, 6, 15)
    year_schedule = crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=fixed_year_date_2025, time_period_val="morning"))

    schedules = crud_schedule.get_doctor_schedules(db_session, doctor_id=doctor.doctor_id, year=2025)
    assert any(s["schedule_id"] == str(year_schedule.schedule_id) for s in schedules)
    db_session.delete(year_schedule)
    db_session.delete(doctor)
    db_session.commit()

def test_update_schedule_status_doctor_not_found_enrichment_none(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    created_schedule = crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    # Temporarily delete the doctor to simulate doctor_obj being None during enrichment
    db_session.delete(doctor)
    db_session.commit()

    updated_schedule_dict = crud_schedule.update_schedule_status(db_session, schedule_id=created_schedule.schedule_id, new_status="cancelled")
    assert updated_schedule_dict is None # Because if doctor_obj is None, it returns None

    # Re-add the doctor for subsequent tests (make it transient first)
    from sqlalchemy.orm import make_transient
    make_transient(doctor) # Detach the object from the session and make it transient
    db_session.add(doctor)
    db_session.commit()
    db_session.refresh(doctor)

    # Temporarily delete the doctor to simulate doctor_obj being None during enrichment
    db_session.delete(doctor)
    db_session.commit()

    updated_schedule_dict = crud_schedule.update_schedule_status(db_session, schedule_id=created_schedule.schedule_id, new_status="cancelled")
    assert updated_schedule_dict is None # Because if doctor_obj is None, it returns None

    # Re-add the doctor for subsequent tests (make it transient first)
    from sqlalchemy.orm import make_transient
    make_transient(doctor) # Detach the object from the session and make it transient
    db_session.add(doctor)
    db_session.commit()
    db_session.refresh(doctor)

def test_list_public_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    doctor2 = create_test_doctor(db_session, specialty="Pediatrics")
    
    # Use future dates for testing to align with function logic
    future_date_1 = date.today() + timedelta(days=1)
    future_date_2 = date.today() + timedelta(days=2)
    future_date_3 = date.today() + timedelta(days=3)

    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=future_date_1, status_val="available"))
    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=future_date_2, status_val="cancelled")) # Not public
    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor2.doctor_id, date_val=future_date_1, status_val="available"))

    public_schedules = crud_schedule.list_public_schedules(db_session)
    assert len(public_schedules) >= 2 # Check for at least 2, could be more from other tests
    assert all(s["status"] == "available" for s in public_schedules)
    assert all(s["date"] >= date.today() for s in public_schedules)

    public_schedules_filtered = crud_schedule.list_public_schedules(db_session, specialty="Pediatrics")
    assert len(public_schedules_filtered) >= 1
    # Find the specific schedule to check specialty
    pediatrics_schedule_found = any(s["specialty"] == "Pediatrics" and s["date"] == future_date_1 for s in public_schedules_filtered)
    assert pediatrics_schedule_found, "The specific Pediatrics schedule was not found in the filtered list."


    # Test filter by doctor_id
    public_schedules_by_doctor = crud_schedule.list_public_schedules(db_session, doctor_id=doctor.doctor_id)
    assert len(public_schedules_by_doctor) >= 1
    doctor_schedule_found = any(s["doctor_id"] == str(doctor.doctor_id) and s["date"] == future_date_1 for s in public_schedules_by_doctor)
    assert doctor_schedule_found, "The specific doctor's schedule was not found."


    # Test filter by month and year
    public_schedules_by_month_year = crud_schedule.list_public_schedules(db_session, month=future_date_1.month, year=future_date_1.year)
    assert len(public_schedules_by_month_year) >= 2

    # Test filter by only month (current year logic is in the function)
    # We will pass month and year to ensure the test is robust
    month_specific_date = date.today() + timedelta(days=45)
    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=month_specific_date, status_val="available"))
    public_schedules_by_only_month = crud_schedule.list_public_schedules(db_session, month=month_specific_date.month, year=month_specific_date.year)
    assert len(public_schedules_by_only_month) >= 1
    month_schedule_found = any(s["date"] == month_specific_date for s in public_schedules_by_only_month)
    assert month_schedule_found, "Month-specific schedule not found."

    # Test filter by only year
    year_specific_date = date(date.today().year + 1, 1, 1)
    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=year_specific_date, status_val="available"))
    public_schedules_by_only_year = crud_schedule.list_public_schedules(db_session, year=year_specific_date.year)
    assert len(public_schedules_by_only_year) >= 1
    year_schedule_found = any(s["date"] == year_specific_date for s in public_schedules_by_only_year)
    assert year_schedule_found, "Year-specific schedule not found."

    # Test filter by time_period
    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=future_date_3, time_period_val="night", status_val="available"))
    public_schedules_by_time_period = crud_schedule.list_public_schedules(db_session, time_period="night")
    assert len(public_schedules_by_time_period) >= 1
    time_period_schedule_found = any(s["time_period"] == "night" and s["date"] == future_date_3 for s in public_schedules_by_time_period)
    assert time_period_schedule_found, "Time-period-specific schedule not found."


    # Test combined filters (specialty and month/year)
    combined_public_schedules = crud_schedule.list_public_schedules(db_session, specialty="General", month=future_date_1.month, year=future_date_1.year)
    assert len(combined_public_schedules) >= 1
    combined_schedule_found = any(s["specialty"] == "General" and s["date"] == future_date_1 for s in combined_public_schedules)
    assert combined_schedule_found, "Combined filter schedule not found."

def test_create_recurring_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    # Ensure start_date is a Monday for day_of_week=0
    start_date = date(2023, 1, 2) # Monday
    recurring_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=start_date, months_to_create_val=1, day_of_week_val=0)
    
    schedules = crud_schedule.create_recurring_schedules(db_session, schedule_in=recurring_in)
    assert len(schedules) == 5 # Jan 2023 has 5 Mondays
    assert all(s.doctor_id == doctor.doctor_id for s in schedules)
    assert all(s.recurring_group_id is not None for s in schedules)
    assert schedules[0].date == date(2023, 1, 2)
    assert schedules[1].date == date(2023, 1, 9)

def test_create_recurring_schedules_conflict(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    start_date = date(2023, 1, 2) # Monday
    recurring_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=start_date, months_to_create_val=1, day_of_week_val=0)
    crud_schedule.create_recurring_schedules(db_session, schedule_in=recurring_in)

    # Try to create again, should conflict
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.create_recurring_schedules(db_session, schedule_in=recurring_in)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "該醫師在指定日期和時段已有班表" in excinfo.value.detail

def test_update_schedule_status(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    schedule_in = generate_schedule_create_data(doctor.doctor_id)
    created_schedule = crud_schedule.create_schedule(db_session, schedule_in=schedule_in)

    updated_schedule_dict = crud_schedule.update_schedule_status(db_session, schedule_id=created_schedule.schedule_id, new_status="cancelled")
    assert updated_schedule_dict["status"] == "cancelled"
    assert updated_schedule_dict["schedule_id"] == created_schedule.schedule_id

    # Test status 'available' resets max_patients
    updated_schedule_dict_available = crud_schedule.update_schedule_status(db_session, schedule_id=created_schedule.schedule_id, new_status="available")
    assert updated_schedule_dict_available["status"] == "available"
    assert updated_schedule_dict_available["max_patients"] == 10

    # Test status 'leave_approved' sets max_patients to 0
    updated_schedule_dict_leave = crud_schedule.update_schedule_status(db_session, schedule_id=created_schedule.schedule_id, new_status="leave_approved")
    assert updated_schedule_dict_leave["status"] == "leave_approved"
    assert updated_schedule_dict_leave["max_patients"] == 0

    # Test non-existent schedule
    non_existent_update = crud_schedule.update_schedule_status(db_session, schedule_id=uuid.uuid4(), new_status="cancelled")
    assert non_existent_update is None

def test_update_recurring_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    start_date = date(2023, 1, 2) # Monday
    recurring_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=start_date, months_to_create_val=1, day_of_week_val=0)
    created_schedules = crud_schedule.create_recurring_schedules(db_session, schedule_in=recurring_in)
    recurring_group_id = created_schedules[0].recurring_group_id

    update_data = ScheduleRecurringUpdate(time_period="afternoon", max_patients=20)
    updated_schedules = crud_schedule.update_recurring_schedules(db_session, recurring_group_id=recurring_group_id, schedule_in=update_data)

    assert len(updated_schedules) == len(created_schedules)
    assert all(s.time_period == "afternoon" for s in updated_schedules)
    assert all(s.max_patients == 20 for s in updated_schedules)

    # Verify persistence
    retrieved_schedules = db_session.query(Schedule).filter(Schedule.recurring_group_id == recurring_group_id).all()
    assert all(s.time_period == "afternoon" for s in retrieved_schedules)
    assert all(s.max_patients == 20 for s in retrieved_schedules)

def test_recreate_recurring_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    start_date = date(2023, 1, 2) # Monday (Jan 2, 2023)
    recurring_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=start_date, months_to_create_val=1, day_of_week_val=1) # Tuesday from Jan 3
    created_schedules = crud_schedule.create_recurring_schedules(db_session, schedule_in=recurring_in)
    recurring_group_id = created_schedules[0].recurring_group_id

    # Change day of week to Monday (0) and time period
    recreate_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=start_date, months_to_create_val=1, day_of_week_val=0, time_period_val="night", max_patients_val=5)
    recreated_schedules = crud_schedule.recreate_recurring_schedules(db_session, recurring_group_id=recurring_group_id, schedule_in=recreate_in)

    assert len(recreated_schedules) == 5 # Jan 2023 has 5 Mondays
    assert all(s.time_period == "night" for s in recreated_schedules)
    assert all(s.max_patients == 5 for s in recreated_schedules)
    assert all(s.date.weekday() == 0 for s in recreated_schedules) # All Mondays

def test_delete_recurring_schedules(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    start_date = date(2023, 1, 2) # Monday
    recurring_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=start_date, months_to_create_val=2, day_of_week_val=0)
    created_schedules = crud_schedule.create_recurring_schedules(db_session, schedule_in=recurring_in)
    recurring_group_id = created_schedules[0].recurring_group_id

    # Delete schedules from a specific date onwards
    delete_from_date = date(2023, 1, 16) # Third Monday
    deleted_count = crud_schedule.delete_recurring_schedules(db_session, recurring_group_id=recurring_group_id, start_date=delete_from_date)
    
    # Original schedules: Jan 2, 9, 16, 23, 30, Feb 6, 13, 20, 27 (9 schedules)
    # Deleted from Jan 16: Jan 16, 23, 30, Feb 6, 13, 20, 27 (7 schedules)
    assert deleted_count == 7

    remaining_schedules = db_session.query(Schedule).filter(Schedule.recurring_group_id == recurring_group_id).all()
    assert len(remaining_schedules) == 2 # Jan 2, 9

def test_list_pending_leave_requests(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    doctor2 = create_test_doctor(db_session, specialty="Pediatrics")
    schedule_service = ScheduleService() # Instantiate service

    # Create a pending leave request
    schedule1 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(str(doctor.doctor_id), date_val=date(2023,1,1), status_val="available"))
    leave_in1 = DoctorLeaveRequestInput(date=schedule1.date, time_period=schedule1.time_period, reason="Doctor sick")
    schedule_service.request_doctor_leave(db_session, doctor_id=doctor.doctor_id, leave_request_in=leave_in1)

    # Create another pending leave request for a different doctor/department
    schedule2 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(str(doctor2.doctor_id), date_val=date(2023,1,2), time_period_val="afternoon", status_val="available"))
    leave_in2 = DoctorLeaveRequestInput(date=schedule2.date, time_period=schedule2.time_period, reason="Conference")
    schedule_service.request_doctor_leave(db_session, doctor_id=doctor2.doctor_id, leave_request_in=leave_in2)

    # Create an approved leave request (should not appear)
    schedule3 = crud_schedule.create_schedule(db_session, generate_schedule_create_data(str(doctor.doctor_id), date_val=date(2023,1,3), status_val="available"))
    leave_in3 = DoctorLeaveRequestInput(date=schedule3.date, time_period=schedule3.time_period, reason="Approved leave")
    schedule_service.request_doctor_leave(db_session, doctor_id=doctor.doctor_id, leave_request_in=leave_in3)
    crud_schedule.update_schedule_status(db_session, schedule_id=schedule3.schedule_id, new_status='leave_approved')
    crud_leave_request.delete_leave_request_by_schedule_id(db_session, schedule_id=str(schedule3.schedule_id)) # Delete the leave request

    pending_requests = crud_schedule.list_pending_leave_requests(db_session)
    assert len(pending_requests) == 2
    assert pending_requests[0]["schedule_id"] == str(schedule1.schedule_id)
    assert pending_requests[0]["leave_reason"] == "Doctor sick"
    assert pending_requests[1]["schedule_id"] == str(schedule2.schedule_id)
    assert pending_requests[1]["leave_reason"] == "Conference"

    # Filter by department
    pending_requests_cardiology = crud_schedule.list_pending_leave_requests(db_session, department="General")
    assert len(pending_requests_cardiology) == 1
    assert pending_requests_cardiology[0]["schedule_id"] == str(schedule1.schedule_id)



def test_recreate_recurring_schedules_conflict(db_session: Session, setup_schedule_prerequisites):
    doctor = setup_schedule_prerequisites
    
    # 1. Create a single schedule manually for a specific date and time
    conflict_date = date(2023, 1, 9) # A Monday
    crud_schedule.create_schedule(db_session, generate_schedule_create_data(doctor.doctor_id, date_val=conflict_date, time_period_val="morning"))

    # 2. Define a recurring schedule input that would conflict with the single schedule
    new_recurring_group_id = uuid.uuid4()
    recreate_in = generate_recurring_create_data(doctor.doctor_id, start_date_val=date(2023, 1, 2), months_to_create_val=1, day_of_week_val=0, time_period_val="morning") # This will attempt to create a schedule for 2023-01-09 morning

    # 3. Call recreate_recurring_schedules, which should first delete any schedules for new_recurring_group_id (none exist),
    #    and then attempt to create new ones, hitting the conflict.
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.recreate_recurring_schedules(db_session, recurring_group_id=new_recurring_group_id, schedule_in=recreate_in)
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "該醫師在指定日期和時段已有班表" in excinfo.value.detail

def test_update_recurring_schedules_non_existent_group(db_session: Session):
    update_data = ScheduleRecurringUpdate(time_period="afternoon", max_patients=20)
    with pytest.raises(HTTPException) as excinfo:
        crud_schedule.update_recurring_schedules(db_session, recurring_group_id=uuid.uuid4(), schedule_in=update_data)
    assert excinfo.value.status_code == status.HTTP_404_NOT_FOUND
    assert "No schedules found for this recurring group ID." in excinfo.value.detail
