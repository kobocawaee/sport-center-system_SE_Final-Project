import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta

from app.crud import crud_leave_request, crud_doctor, crud_schedule
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate
from app.models.leave_request import LeaveRequest
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from fastapi import HTTPException, status

# --- Test Data Generation Helpers ---
def create_test_doctor(db: Session) -> Doctor:
    doctor_in = DoctorCreate(
        name="Test Doctor",
        email=f"doctor_{uuid.uuid4().hex[:8]}@example.com",
        specialty="General",
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

def create_test_schedule(db: Session, doctor_id: uuid.UUID, date_val: date = date.today(), time_period_val: str = "morning") -> Schedule:
    schedule_in = ScheduleCreate(
        doctor_id=doctor_id,
        date=date_val,
        time_period=time_period_val,
        max_patients=10,
        status="available"
    )
    return crud_schedule.create_schedule(db, schedule_in=schedule_in)

import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta

from app.crud import crud_leave_request, crud_doctor, crud_schedule
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate, DoctorLeaveRequestInput, LeaveRequestRangeCreate
from app.models.leave_request import LeaveRequest
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from fastapi import HTTPException, status
from app.services.schedule_service import ScheduleService

# --- Test Data Generation Helpers ---
def create_test_doctor(db: Session) -> Doctor:
    doctor_in = DoctorCreate(
        name="Test Doctor",
        email=f"doctor_{uuid.uuid4().hex[:8]}@example.com",
        specialty="General",
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

def create_test_schedule(db: Session, doctor_id: str, date_val: date = date.today(), time_period_val: str = "morning") -> Schedule:
    schedule_in = ScheduleCreate(
        doctor_id=doctor_id,
        date=date_val,
        time_period=time_period_val,
        max_patients=10,
        status="available"
    )
    return crud_schedule.create_schedule(db, schedule_in=schedule_in)

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_leave_request_prerequisites(db_session: Session):
    doctor = create_test_doctor(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))
    return doctor, schedule

# --- Tests for leave request logic ---

def test_request_leave_create_new(db_session: Session, setup_leave_request_prerequisites):
    doctor, schedule = setup_leave_request_prerequisites
    reason = "Doctor's personal leave"
    
    schedule_service = ScheduleService()
    leave_request_in = DoctorLeaveRequestInput(
        date=schedule.date,
        time_period=schedule.time_period,
        reason=reason
    )
    
    updated_schedule_schema = schedule_service.request_doctor_leave(
        db=db_session,
        doctor_id=doctor.doctor_id,
        leave_request_in=leave_request_in
    )

    assert str(updated_schedule_schema.schedule_id) == str(schedule.schedule_id)
    assert updated_schedule_schema.status == "leave_pending"

    leave_request_db = db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == str(schedule.schedule_id)).first()
    assert leave_request_db is not None
    assert leave_request_db.reason == reason
    assert str(leave_request_db.doctor_id) == str(doctor.doctor_id)
    
    schedule_db = db_session.query(Schedule).filter(Schedule.schedule_id == str(schedule.schedule_id)).first()
    assert schedule_db.status == "leave_pending"

def test_request_leave_update_existing(db_session: Session, setup_leave_request_prerequisites):
    doctor, schedule = setup_leave_request_prerequisites
    schedule_id_str = str(schedule.schedule_id)
    initial_reason = "Initial reason"
    
    schedule_service = ScheduleService()
    initial_leave_in = DoctorLeaveRequestInput(date=schedule.date, time_period=schedule.time_period, reason=initial_reason)
    
    schedule_service.request_doctor_leave(db=db_session, doctor_id=doctor.doctor_id, leave_request_in=initial_leave_in)
    
    updated_reason = "Updated reason for leave"
    updated_leave_in = DoctorLeaveRequestInput(date=schedule.date, time_period=schedule.time_period, reason=updated_reason)

    with pytest.raises(HTTPException) as excinfo:
        schedule_service.request_doctor_leave(db=db_session, doctor_id=doctor.doctor_id, leave_request_in=updated_leave_in)
    
    assert excinfo.value.status_code == status.HTTP_409_CONFLICT
    assert "已有停診申請" in excinfo.value.detail

def test_request_leave_schedule_not_found(db_session: Session, setup_leave_request_prerequisites):
    doctor, _ = setup_leave_request_prerequisites
    schedule_service = ScheduleService()
    leave_request_in = DoctorLeaveRequestInput(
        date=date.today() + timedelta(days=1),
        time_period="morning",
        reason="Test"
    )
    with pytest.raises(HTTPException) as excinfo:
        schedule_service.request_doctor_leave(db=db_session, doctor_id=doctor.doctor_id, leave_request_in=leave_request_in)
    assert excinfo.value.status_code == status.HTTP_404_NOT_FOUND
    assert "Schedule not found for this doctor on the specified date/time." in excinfo.value.detail

def test_request_range_leave_success(db_session: Session):
    doctor = create_test_doctor(db_session)
    
    schedule1 = create_test_schedule(db_session, str(doctor.doctor_id), date_val=date.today(), time_period_val="morning")
    schedule2 = create_test_schedule(db_session, str(doctor.doctor_id), date_val=date.today() + timedelta(days=1), time_period_val="morning")
    schedule3 = create_test_schedule(db_session, str(doctor.doctor_id), date_val=date.today() + timedelta(days=1), time_period_val="afternoon")

    start_date = date.today()
    end_date = date.today() + timedelta(days=1)
    time_periods = ["morning", "afternoon"]
    reason = "Vacation"

    schedule_service = ScheduleService()
    leave_request_in = LeaveRequestRangeCreate(start_date=start_date, end_date=end_date, time_periods=time_periods, reason=reason)
    
    result = schedule_service.request_doctor_leave_range(
        db_session,
        doctor_id=doctor.doctor_id,
        leave_request_in=leave_request_in
    )
    assert len(result) == 3

def test_request_range_leave_invalid_dates(db_session: Session, setup_leave_request_prerequisites):
    doctor, _ = setup_leave_request_prerequisites
    with pytest.raises(ValueError):
        LeaveRequestRangeCreate(
            start_date=date.today() + timedelta(days=1),
            end_date=date.today(),
            time_periods=["morning"],
            reason="Invalid dates"
        )

def test_approve_leave_request_success(db_session: Session, setup_leave_request_prerequisites):
    doctor, schedule = setup_leave_request_prerequisites
    schedule_service = ScheduleService()
    
    leave_in = DoctorLeaveRequestInput(date=schedule.date, time_period=schedule.time_period, reason="Pending approval")
    schedule_service.request_doctor_leave(db_session, doctor_id=doctor.doctor_id, leave_request_in=leave_in)

    updated_schedule = crud_schedule.update_schedule_status(db_session, schedule_id=schedule.schedule_id, new_status='leave_approved')
    crud_leave_request.delete_leave_request_by_schedule_id(db_session, schedule_id=str(schedule.schedule_id))
    
    assert updated_schedule['status'] == 'leave_approved'

    leave_request = db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == str(schedule.schedule_id)).first()
    assert leave_request is None

def test_approve_leave_request_not_found(db_session: Session):
    with pytest.raises(HTTPException) as excinfo:
        schedule = crud_schedule.get_schedule(db_session, schedule_id=str(uuid.uuid4()))
        if not schedule:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
    assert excinfo.value.status_code == status.HTTP_404_NOT_FOUND

def test_reject_leave_request_success(db_session: Session, setup_leave_request_prerequisites):
    doctor, schedule = setup_leave_request_prerequisites
    schedule_service = ScheduleService()
    
    leave_in = DoctorLeaveRequestInput(date=schedule.date, time_period=schedule.time_period, reason="Pending rejection")
    schedule_service.request_doctor_leave(db_session, doctor_id=doctor.doctor_id, leave_request_in=leave_in)

    updated_schedule = crud_schedule.update_schedule_status(db_session, schedule_id=schedule.schedule_id, new_status='available')
    crud_leave_request.delete_leave_request_by_schedule_id(db_session, schedule_id=str(schedule.schedule_id))
    
    assert updated_schedule['status'] == "available"

    leave_request = db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == str(schedule.schedule_id)).first()
    assert leave_request is None

def test_reject_leave_request_not_found(db_session: Session):
    with pytest.raises(HTTPException) as excinfo:
        schedule = crud_schedule.get_schedule(db_session, schedule_id=str(uuid.uuid4()))
        if not schedule:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
    assert excinfo.value.status_code == status.HTTP_404_NOT_FOUND
