import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.crud import crud_appointment
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate
from app.models.appointment import Appointment
from app.models.patient import Patient
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.schemas.patient import PatientCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate
from app.crud import crud_patient, crud_doctor, crud_schedule # Import other CRUDs for prerequisites

# --- Test Data Generation ---
def create_test_patient(db: Session) -> Patient:
    patient_in = PatientCreate(
        name="Test Patient",
        phone="0912345678",
        email=f"patient_{uuid.uuid4().hex[:8]}@example.com",
        dob="1990-01-01",
        password="testpassword",
        card_number=f"CARD{uuid.uuid4().hex[:8]}"
    )
    # create_patient should handle string conversion internally if needed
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

def generate_appointment_create_data(
    patient_id: str,
    doctor_id: str,
    schedule_id: str,
    date_val: date = date.today(),
    time_period_val: str = "morning"
) -> AppointmentCreate:
    return AppointmentCreate(
        doctor_id=doctor_id, # Keep as is, schema expects UUID, but it's fine with string
        date=date_val,
        time_period=time_period_val
    )

@pytest.fixture
def setup_prerequisites(db_session: Session):
    patient = create_test_patient(db_session)
    doctor = create_test_doctor(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))
    return patient, doctor, schedule

def test_create_appointment(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    appointment_in = generate_appointment_create_data(
        str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)
    )
    appointment = crud_appointment.appointment_crud.create(
        db_session,
        obj_in=appointment_in,
        patient_id=patient.patient_id, # CRUD should handle str()
        schedule_id=schedule.schedule_id
    )

    assert appointment.appointment_id is not None
    assert str(appointment.patient_id) == str(patient.patient_id)
    assert str(appointment.doctor_id) == str(doctor.doctor_id)
    assert str(appointment.schedule_id) == str(schedule.schedule_id)
    assert appointment.date == appointment_in.date
    assert appointment.time_period == appointment_in.time_period
    assert appointment.status == "scheduled"
    assert isinstance(appointment.created_at, datetime)

    retrieved_appointment = db_session.query(Appointment).filter(Appointment.appointment_id == str(appointment.appointment_id)).first()
    assert retrieved_appointment is not None
    assert str(retrieved_appointment.patient_id) == str(patient.patient_id)

def test_get_appointment(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    appointment_in = generate_appointment_create_data(
        str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)
    )
    created_appointment = crud_appointment.appointment_crud.create(
        db_session,
        obj_in=appointment_in,
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    fetched_appointment = crud_appointment.appointment_crud.get(db_session, appointment_id=created_appointment.appointment_id)
    assert fetched_appointment is not None
    assert str(fetched_appointment.appointment_id) == str(created_appointment.appointment_id)

    non_existent_appointment = crud_appointment.appointment_crud.get(db_session, appointment_id=str(uuid.uuid4()))
    assert non_existent_appointment is None

def test_get_multi_by_patient(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    
    crud_appointment.appointment_crud.create(
        db_session,
        obj_in=generate_appointment_create_data(str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)),
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )
    crud_appointment.appointment_crud.create(
        db_session,
        obj_in=generate_appointment_create_data(str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)),
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    appointments = crud_appointment.appointment_crud.get_multi_by_patient(db_session, patient_id=patient.patient_id)
    assert len(appointments) >= 2 # Using >= because other tests might create appointments
    assert all(str(app.patient_id) == str(patient.patient_id) for app in appointments)

    non_existent_appointments = crud_appointment.appointment_crud.get_multi_by_patient(db_session, patient_id=str(uuid.uuid4()))
    assert len(non_existent_appointments) == 0

def test_get_multi_by_doctor(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    
    crud_appointment.appointment_crud.create(
        db_session,
        obj_in=generate_appointment_create_data(str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)),
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )
    crud_appointment.appointment_crud.create(
        db_session,
        obj_in=generate_appointment_create_data(str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)),
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    appointments = crud_appointment.appointment_crud.get_multi_by_doctor(db_session, doctor_id=doctor.doctor_id)
    assert len(appointments) >= 2
    assert all(str(app.doctor_id) == str(doctor.doctor_id) for app in appointments)

    non_existent_appointments = crud_appointment.appointment_crud.get_multi_by_doctor(db_session, doctor_id=str(uuid.uuid4()))
    assert len(non_existent_appointments) == 0

def test_get_multi_by_schedule_id(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    
    crud_appointment.appointment_crud.create(
        db_session,
        obj_in=generate_appointment_create_data(str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)),
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )
    crud_appointment.appointment_crud.create(
        db_session,
        obj_in=generate_appointment_create_data(str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)),
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    appointments = crud_appointment.appointment_crud.get_multi_by_schedule_id(db_session, schedule_id=schedule.schedule_id)
    assert len(appointments) >= 2
    assert all(str(app.schedule_id) == str(schedule.schedule_id) for app in appointments)

    non_existent_appointments = crud_appointment.appointment_crud.get_multi_by_schedule_id(db_session, schedule_id=str(uuid.uuid4()))
    assert len(non_existent_appointments) == 0

def test_update_appointment(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    appointment_in = generate_appointment_create_data(
        str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)
    )
    created_appointment = crud_appointment.appointment_crud.create(
        db_session,
        obj_in=appointment_in,
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    update_data = AppointmentUpdate(status="cancelled", time_period="afternoon")
    updated_appointment = crud_appointment.appointment_crud.update(
        db_session,
        db_obj=created_appointment,
        obj_in=update_data
    )

    assert updated_appointment is not None
    assert str(updated_appointment.appointment_id) == str(created_appointment.appointment_id)
    assert updated_appointment.status == "cancelled"
    assert updated_appointment.time_period == "afternoon"

    retrieved_appointment = crud_appointment.appointment_crud.get(db_session, appointment_id=created_appointment.appointment_id)
    assert retrieved_appointment.status == "cancelled"
    assert retrieved_appointment.time_period == "afternoon"

def test_update_status(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    appointment_in = generate_appointment_create_data(
        str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)
    )
    created_appointment = crud_appointment.appointment_crud.create(
        db_session,
        obj_in=appointment_in,
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    updated_appointment = crud_appointment.appointment_crud.update_status(
        db_session,
        appointment_id=created_appointment.appointment_id,
        new_status="checked_in"
    )

    assert updated_appointment is not None
    assert str(updated_appointment.appointment_id) == str(created_appointment.appointment_id)
    assert updated_appointment.status == "checked_in"

    retrieved_appointment = crud_appointment.appointment_crud.get(db_session, appointment_id=created_appointment.appointment_id)
    assert retrieved_appointment.status == "checked_in"

    non_existent_update = crud_appointment.appointment_crud.update_status(db_session, appointment_id=str(uuid.uuid4()), new_status="completed")
    assert non_existent_update is None

def test_remove_appointment(db_session: Session, setup_prerequisites):
    patient, doctor, schedule = setup_prerequisites
    appointment_in = generate_appointment_create_data(
        str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id)
    )
    created_appointment = crud_appointment.appointment_crud.create(
        db_session,
        obj_in=appointment_in,
        patient_id=patient.patient_id,
        schedule_id=schedule.schedule_id
    )

    removed_appointment = crud_appointment.appointment_crud.remove(db_session, appointment_id=created_appointment.appointment_id)
    assert removed_appointment is not None
    assert str(removed_appointment.appointment_id) == str(created_appointment.appointment_id)

    retrieved_appointment = crud_appointment.appointment_crud.get(db_session, appointment_id=created_appointment.appointment_id)
    assert retrieved_appointment is None

    non_existent_remove = crud_appointment.appointment_crud.remove(db_session, appointment_id=str(uuid.uuid4()))
    assert non_existent_remove is None
