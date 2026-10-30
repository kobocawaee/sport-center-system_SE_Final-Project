import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date, time, timedelta
import pytz
from typing import Optional
from unittest.mock import patch

from app.crud.infraction_crud import InfractionCRUD
from app.schemas.infraction import InfractionCreate
from app.models.infraction import Infraction
from app.models.patient import Patient
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.appointment import Appointment
from app.schemas.patient import PatientCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate
from app.schemas.appointment import AppointmentCreate
from app.crud import crud_patient, crud_doctor, crud_schedule, crud_appointment

# --- Test Data Generation Helpers ---
def create_test_patient(db: Session) -> Patient:
    patient_in = PatientCreate(
        name="Test Patient",
        phone="0912345678",
        email=f"patient_{uuid.uuid4().hex[:8]}@example.com",
        dob="1990-01-01",
        password="testpassword",
        card_number=f"CARD{uuid.uuid4().hex[:8]}"
    )
    return crud_patient.create_patient(db, patient_in=patient_in)

def create_test_doctor(db: Session) -> Doctor:
    doctor_in = DoctorCreate(
        name="Test Doctor",
        email=f"doctor_{uuid.uuid4().hex[:8]}@example.com",
        specialty="General",
        doctor_login_id=f"doc_user_{uuid.uuid4().hex[:8]}",
        password="testpassword"
    )
    return crud_doctor.create_doctor(db, doctor_in=doctor_in)

def create_test_schedule(db: Session, doctor_id: str) -> Schedule:
    schedule_in = ScheduleCreate(
        doctor_id=doctor_id,
        date=date.today(),
        time_period="morning",
        max_patients=10,
        status="available"
    )
    return crud_schedule.create_schedule(db, schedule_in=schedule_in)

def create_test_appointment(db: Session, patient_id: str, doctor_id: str, schedule_id: str) -> Appointment:
    appointment_in = AppointmentCreate(
        doctor_id=doctor_id,
        date=date.today(),
        time_period="morning"
    )
    return crud_appointment.appointment_crud.create(
        db,
        obj_in=appointment_in,
        patient_id=patient_id,
        schedule_id=schedule_id
    )

def generate_infraction_create_data(
    patient_id: str,
    appointment_id: Optional[str] = None,
    infraction_type: str = "no_show",
    notes: Optional[str] = "Test infraction"
) -> InfractionCreate:
    return InfractionCreate(
        patient_id=patient_id,
        appointment_id=appointment_id,
        infraction_type=infraction_type,
        notes=notes
    )

# --- Fixture for InfractionCRUD instance ---
@pytest.fixture
def infraction_crud_instance(db_session: Session):
    return InfractionCRUD(db_session)

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_infraction_prerequisites(db_session: Session):
    patient = create_test_patient(db_session)
    doctor = create_test_doctor(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))
    appointment = create_test_appointment(db_session, str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id))
    return patient, doctor, schedule, appointment

# --- Tests for InfractionCRUD ---

def test_create_infraction(infraction_crud_instance: InfractionCRUD, setup_infraction_prerequisites):
    patient, _, _, appointment = setup_infraction_prerequisites
    infraction_in = generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id))
    infraction = infraction_crud_instance.create(obj_in=infraction_in)

    assert infraction.infraction_id is not None
    assert str(infraction.patient_id) == str(patient.patient_id)
    assert str(infraction.appointment_id) == str(appointment.appointment_id)
    assert infraction.infraction_type == infraction_in.infraction_type
    assert infraction.penalty_applied is False
    assert infraction.penalty_until is None
    assert infraction.notes == infraction_in.notes
    assert isinstance(infraction.occurred_at, datetime)

    retrieved_infraction = infraction_crud_instance.db.query(Infraction).filter(Infraction.infraction_id == str(infraction.infraction_id)).first()
    assert retrieved_infraction is not None
    assert str(retrieved_infraction.patient_id) == str(patient.patient_id)

def test_get_infraction(infraction_crud_instance: InfractionCRUD, setup_infraction_prerequisites):
    patient, _, _, appointment = setup_infraction_prerequisites
    infraction_in = generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id))
    created_infraction = infraction_crud_instance.create(obj_in=infraction_in)

    fetched_infraction = infraction_crud_instance.get(infraction_id=created_infraction.infraction_id)
    assert fetched_infraction is not None
    assert str(fetched_infraction.infraction_id) == str(created_infraction.infraction_id)

    non_existent_infraction = infraction_crud_instance.get(infraction_id=str(uuid.uuid4()))
    assert non_existent_infraction is None

def test_count_infractions_by_patient_and_type(infraction_crud_instance: InfractionCRUD, setup_infraction_prerequisites):
    patient, _, _, appointment = setup_infraction_prerequisites
    
    infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))
    infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))
    infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="late_cancel"))

    count = infraction_crud_instance.count_infractions_by_patient_and_type(str(patient.patient_id), "no_show")
    assert count == 2

    infraction_with_penalty = infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))
    infraction_crud_instance.update_penalty_status(infraction_with_penalty.infraction_id, True, date.today() + timedelta(days=30))
    count_after_penalty = infraction_crud_instance.count_infractions_by_patient_and_type(str(patient.patient_id), "no_show")
    assert count_after_penalty == 2

    count_non_existent = infraction_crud_instance.count_infractions_by_patient_and_type(str(uuid.uuid4()), "no_show")
    assert count_non_existent == 0

def test_update_penalty_status(infraction_crud_instance: InfractionCRUD, setup_infraction_prerequisites):
    patient, _, _, appointment = setup_infraction_prerequisites
    infraction_in = generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id))
    created_infraction = infraction_crud_instance.create(obj_in=infraction_in)

    penalty_date = date.today() + timedelta(days=30)
    updated_infraction = infraction_crud_instance.update_penalty_status(
        created_infraction.infraction_id, True, penalty_date
    )

    assert updated_infraction is not None
    assert str(updated_infraction.infraction_id) == str(created_infraction.infraction_id)
    assert updated_infraction.penalty_applied is True
    assert updated_infraction.penalty_until == penalty_date

    retrieved_infraction = infraction_crud_instance.get(infraction_id=created_infraction.infraction_id)
    assert retrieved_infraction.penalty_applied is True
    assert retrieved_infraction.penalty_until == penalty_date

    non_existent_update = infraction_crud_instance.update_penalty_status(str(uuid.uuid4()), True, penalty_date)
    assert non_existent_update is None

def test_get_all_by_patient(infraction_crud_instance: InfractionCRUD, setup_infraction_prerequisites):
    patient, _, _, appointment = setup_infraction_prerequisites
    
    infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))
    infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="late_cancel"))

    all_infractions = infraction_crud_instance.get_all_by_patient(str(patient.patient_id))
    assert len(all_infractions) == 2
    assert all(str(inf.patient_id) == str(patient.patient_id) for inf in all_infractions)

    all_infractions_non_existent = infraction_crud_instance.get_all_by_patient(str(uuid.uuid4()))
    assert len(all_infractions_non_existent) == 0

def test_count_infractions_in_period(infraction_crud_instance: InfractionCRUD, setup_infraction_prerequisites):
    patient, _, _, appointment = setup_infraction_prerequisites
    
    taiwan_tz = pytz.timezone('Asia/Taipei')
    
    with patch('app.crud.infraction_crud.datetime') as mock_datetime:
        mock_datetime.now.return_value = taiwan_tz.localize(datetime(2023, 1, 1, 10, 0, 0))
        mock_datetime.combine.side_effect = datetime.combine
        mock_datetime.time.side_effect = time
        mock_datetime.timedelta = timedelta
        mock_datetime.date = date
        infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))
        
        mock_datetime.now.return_value = taiwan_tz.localize(datetime(2023, 1, 5, 10, 0, 0))
        infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))
        
        mock_datetime.now.return_value = taiwan_tz.localize(datetime(2023, 1, 10, 10, 0, 0))
        infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="late_cancel"))
        
        mock_datetime.now.return_value = taiwan_tz.localize(datetime(2023, 1, 15, 10, 0, 0))
        infraction_crud_instance.create(generate_infraction_create_data(str(patient.patient_id), str(appointment.appointment_id), infraction_type="no_show"))

    count = infraction_crud_instance.count_infractions_in_period(
        str(patient.patient_id), "no_show", date(2023, 1, 1), date(2023, 1, 10)
    )
    assert count == 2

    count_all_types = infraction_crud_instance.count_infractions_in_period(
        str(patient.patient_id), "no_show", date(2023, 1, 1), date(2023, 1, 31)
    )
    assert count_all_types == 3

    count_late_cancel = infraction_crud_instance.count_infractions_in_period(
        str(patient.patient_id), "late_cancel", date(2023, 1, 1), date(2023, 1, 31)
    )
    assert count_late_cancel == 1

    count_non_existent = infraction_crud_instance.count_infractions_in_period(
        str(uuid.uuid4()), "no_show", date(2023, 1, 1), date(2023, 1, 31)
    )
    assert count_non_existent == 0
