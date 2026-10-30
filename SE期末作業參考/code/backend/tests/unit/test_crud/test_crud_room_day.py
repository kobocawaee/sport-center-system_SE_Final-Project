import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import date, datetime

from app.crud import crud_room_day, crud_doctor, crud_schedule
from app.schemas.room_day import RoomDayCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate
from app.models.room_day import RoomDay
from app.models.doctor import Doctor
from app.models.schedule import Schedule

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

def generate_room_day_create_data(
    schedule_id: str,
    next_sequence: int = 1,
    current_called_sequence: int = None
) -> RoomDayCreate:
    return RoomDayCreate(
        schedule_id=schedule_id,
        next_sequence=next_sequence,
        current_called_sequence=current_called_sequence
    )

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_room_day_prerequisites(db_session: Session):
    doctor = create_test_doctor(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))
    return doctor, schedule

# --- Tests for crud_room_day ---

def test_create_room_day(db_session: Session, setup_room_day_prerequisites):
    doctor, schedule = setup_room_day_prerequisites
    room_day_in = generate_room_day_create_data(str(schedule.schedule_id))
    room_day = crud_room_day.room_day.create(db_session, obj_in=room_day_in)

    assert room_day.room_day_id is not None
    assert str(room_day.schedule_id) == str(schedule.schedule_id)
    assert room_day.next_sequence == 1
    assert room_day.current_called_sequence is None

    retrieved_room_day = db_session.query(RoomDay).filter(RoomDay.room_day_id == str(room_day.room_day_id)).first()
    assert retrieved_room_day is not None
    assert str(retrieved_room_day.schedule_id) == str(schedule.schedule_id)

def test_get_by_schedule_id(db_session: Session, setup_room_day_prerequisites):
    doctor, schedule = setup_room_day_prerequisites
    room_day_in = generate_room_day_create_data(str(schedule.schedule_id))
    created_room_day = crud_room_day.room_day.create(db_session, obj_in=room_day_in)

    fetched_room_day = crud_room_day.room_day.get_by_schedule_id(db_session, schedule_id=schedule.schedule_id)
    assert fetched_room_day is not None
    assert str(fetched_room_day.room_day_id) == str(created_room_day.room_day_id)
    assert str(fetched_room_day.schedule_id) == str(schedule.schedule_id)

    non_existent_room_day = crud_room_day.room_day.get_by_schedule_id(db_session, schedule_id=str(uuid.uuid4()))
    assert non_existent_room_day is None

def test_update_next_sequence(db_session: Session, setup_room_day_prerequisites):
    doctor, schedule = setup_room_day_prerequisites
    room_day_in = generate_room_day_create_data(str(schedule.schedule_id), next_sequence=5)
    created_room_day = crud_room_day.room_day.create(db_session, obj_in=room_day_in)

    updated_room_day = crud_room_day.room_day.update_next_sequence(db_session, db_obj=created_room_day)
    assert updated_room_day is not None
    assert updated_room_day.next_sequence == 6

    retrieved_room_day = db_session.query(RoomDay).filter(RoomDay.room_day_id == str(created_room_day.room_day_id)).first()
    assert retrieved_room_day.next_sequence == 6

def test_get_room_day_for_update(db_session: Session, setup_room_day_prerequisites):
    doctor, schedule = setup_room_day_prerequisites
    room_day_in = generate_room_day_create_data(str(schedule.schedule_id))
    created_room_day = crud_room_day.room_day.create(db_session, obj_in=room_day_in)

    fetched_room_day = crud_room_day.room_day.get_room_day_for_update(db_session, schedule_id=schedule.schedule_id)
    assert fetched_room_day is not None
    assert str(fetched_room_day.room_day_id) == str(created_room_day.room_day_id)

    non_existent_room_day = crud_room_day.room_day.get_room_day_for_update(db_session, schedule_id=str(uuid.uuid4()))
    assert non_existent_room_day is None
