import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.crud import crud_checkin, crud_appointment, crud_patient, crud_doctor, crud_schedule
from app.schemas.checkin import CheckinCreate
from app.schemas.appointment import AppointmentCreate
from app.schemas.patient import PatientCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate
from app.models.checkin import Checkin
from app.models.patient import Patient
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.appointment import Appointment

# --- Test Data Generation Helpers (reusing from crud_appointment tests) ---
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

def generate_checkin_create_data(
    appointment_id: str,
    patient_id: str,
    ticket_sequence: int = 1,
    ticket_number: str = "A001",
    checkin_method: str = "online",
    status: str = "checked_in"
) -> CheckinCreate:
    return CheckinCreate(
        appointment_id=appointment_id,
        patient_id=patient_id,
        checkin_time=datetime.now(),
        checkin_method=checkin_method,
        ticket_sequence=ticket_sequence,
        ticket_number=ticket_number,
        status=status
    )

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_checkin_prerequisites(db_session: Session):
    patient = create_test_patient(db_session)
    doctor = create_test_doctor(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))
    appointment = create_test_appointment(db_session, str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id))
    return patient, doctor, schedule, appointment

# --- Tests for crud_checkin ---

def test_create_checkin(db_session: Session, setup_checkin_prerequisites):
    patient, doctor, schedule, appointment = setup_checkin_prerequisites
    checkin_in = generate_checkin_create_data(str(appointment.appointment_id), str(patient.patient_id))
    checkin = crud_checkin.checkin.create(db_session, obj_in=checkin_in)

    assert checkin.checkin_id is not None
    assert str(checkin.appointment_id) == str(appointment.appointment_id)
    assert str(checkin.patient_id) == str(patient.patient_id)
    assert checkin.checkin_method == checkin_in.checkin_method
    assert checkin.ticket_sequence == checkin_in.ticket_sequence
    assert checkin.ticket_number == checkin_in.ticket_number
    assert checkin.status == checkin_in.status
    assert isinstance(checkin.checkin_time, datetime)

    retrieved_checkin = db_session.query(Checkin).filter(Checkin.checkin_id == str(checkin.checkin_id)).first()
    assert retrieved_checkin is not None
    assert str(retrieved_checkin.appointment_id) == str(appointment.appointment_id)

def test_get_by_appointment_id(db_session: Session, setup_checkin_prerequisites):
    patient, doctor, schedule, appointment = setup_checkin_prerequisites
    checkin_in = generate_checkin_create_data(str(appointment.appointment_id), str(patient.patient_id))
    created_checkin = crud_checkin.checkin.create(db_session, obj_in=checkin_in)

    fetched_checkin = crud_checkin.checkin.get_by_appointment_id(db_session, appointment_id=appointment.appointment_id)
    assert fetched_checkin is not None
    assert str(fetched_checkin.checkin_id) == str(created_checkin.checkin_id)
    assert str(fetched_checkin.appointment_id) == str(appointment.appointment_id)

    non_existent_checkin = crud_checkin.checkin.get_by_appointment_id(db_session, appointment_id=str(uuid.uuid4()))
    assert non_existent_checkin is None

def test_get_checked_in_patients_for_schedule(db_session: Session, setup_checkin_prerequisites):
    patient, doctor, schedule, appointment = setup_checkin_prerequisites
    
    patient2 = create_test_patient(db_session)
    appointment2 = create_test_appointment(db_session, str(patient2.patient_id), str(doctor.doctor_id), str(schedule.schedule_id))

    checkin1_in = generate_checkin_create_data(str(appointment.appointment_id), str(patient.patient_id), ticket_sequence=1, ticket_number="A001")
    checkin2_in = generate_checkin_create_data(str(appointment2.appointment_id), str(patient2.patient_id), ticket_sequence=2, ticket_number="A002")
    
    crud_checkin.checkin.create(db_session, obj_in=checkin1_in)
    crud_checkin.checkin.create(db_session, obj_in=checkin2_in)

    checked_in_patients = crud_checkin.checkin.get_checked_in_patients_for_schedule(db_session, schedule_id=schedule.schedule_id)
    assert len(checked_in_patients) == 2
    assert checked_in_patients[0].ticket_sequence == 1
    assert checked_in_patients[1].ticket_sequence == 2
    assert str(checked_in_patients[0].patient_id) == str(patient.patient_id)
    assert str(checked_in_patients[1].patient_id) == str(patient2.patient_id)

    non_existent_checkins = crud_checkin.checkin.get_checked_in_patients_for_schedule(db_session, schedule_id=str(uuid.uuid4()))
    assert len(non_existent_checkins) == 0

def test_get_checkin_by_schedule_id_and_sequence(db_session: Session, setup_checkin_prerequisites):
    patient, doctor, schedule, appointment = setup_checkin_prerequisites
    checkin_in = generate_checkin_create_data(str(appointment.appointment_id), str(patient.patient_id), ticket_sequence=5, ticket_number="B005")
    created_checkin = crud_checkin.checkin.create(db_session, obj_in=checkin_in)

    fetched_checkin = crud_checkin.checkin.get_checkin_by_schedule_id_and_sequence(
        db_session, schedule_id=schedule.schedule_id, ticket_sequence=5
    )
    assert fetched_checkin is not None
    assert str(fetched_checkin.checkin_id) == str(created_checkin.checkin_id)
    assert fetched_checkin.ticket_sequence == 5

    non_existent_checkin = crud_checkin.checkin.get_checkin_by_schedule_id_and_sequence(
        db_session, schedule_id=schedule.schedule_id, ticket_sequence=99
    )
    assert non_existent_checkin is None

    non_existent_checkin_schedule = crud_checkin.checkin.get_checkin_by_schedule_id_and_sequence(
        db_session, schedule_id=str(uuid.uuid4()), ticket_sequence=5
    )
    assert non_existent_checkin_schedule is None
