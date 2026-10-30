import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.crud import crud_doctor, crud_patient, crud_schedule, crud_appointment
from app.schemas.doctor import DoctorCreate, DoctorUpdate
from app.schemas.patient import PatientCreate
from app.schemas.schedule import ScheduleCreate
from app.schemas.appointment import AppointmentCreate
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.schedule import Schedule
from app.models.appointment import Appointment
from app.core import security # To hash passwords for comparison

# --- Test Data Generation ---
def generate_doctor_create_data(
    name_suffix: str = "",
    specialty: str = "General",
    email_suffix: str = "",
    username_suffix: str = ""
) -> DoctorCreate:
    unique_id = uuid.uuid4().hex[:8]
    return DoctorCreate(
        name=f"Dr. {name_suffix}{unique_id}",
        email=f"doctor.{email_suffix}{unique_id}@example.com",
        specialty=specialty,
        doctor_login_id=f"doc_user_{username_suffix}{unique_id}",
        password="testpassword"
    )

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

# --- Tests for crud_doctor ---

def test_create_doctor(db_session: Session):
    doctor_in = generate_doctor_create_data()
    doctor = crud_doctor.create_doctor(db_session, doctor_in=doctor_in)

    assert doctor.doctor_id is not None
    assert doctor.name == doctor_in.name
    assert doctor.email == doctor_in.email
    assert doctor.specialty == doctor_in.specialty
    assert doctor.doctor_login_id == doctor_in.doctor_login_id
    assert security.verify_password(doctor_in.password, doctor.password_hash)
    assert isinstance(doctor.created_at, datetime)

    retrieved_doctor = db_session.query(Doctor).filter(Doctor.doctor_id == str(doctor.doctor_id)).first()
    assert retrieved_doctor is not None
    assert retrieved_doctor.doctor_login_id == doctor_in.doctor_login_id

def test_get_doctor(db_session: Session):
    doctor_in = generate_doctor_create_data()
    created_doctor = crud_doctor.create_doctor(db_session, doctor_in=doctor_in)

    fetched_doctor = crud_doctor.get_doctor(db_session, doctor_id=created_doctor.doctor_id)
    assert fetched_doctor is not None
    assert str(fetched_doctor.doctor_id) == str(created_doctor.doctor_id)
    assert fetched_doctor.doctor_login_id == created_doctor.doctor_login_id

    non_existent_doctor = crud_doctor.get_doctor(db_session, doctor_id=str(uuid.uuid4()))
    assert non_existent_doctor is None

def test_list_doctors(db_session: Session):
    doctor1 = crud_doctor.create_doctor(db_session, doctor_in=generate_doctor_create_data(name_suffix="1", specialty="Cardiology"))
    doctor2 = crud_doctor.create_doctor(db_session, doctor_in=generate_doctor_create_data(name_suffix="2", specialty="Pediatrics"))
    doctor3 = crud_doctor.create_doctor(db_session, doctor_in=generate_doctor_create_data(name_suffix="3", specialty="Cardiology"))

    all_doctors = crud_doctor.list_doctors(db_session)
    assert len(all_doctors) >= 3

    cardiology_doctors = crud_doctor.list_doctors(db_session, specialty="Cardiology")
    assert len(cardiology_doctors) >= 2
    assert all(doc.specialty == "Cardiology" for doc in cardiology_doctors)

    limited_doctors = crud_doctor.list_doctors(db_session, skip=1, limit=1)
    assert len(limited_doctors) == 1

def test_get_patients_by_doctor_id(db_session: Session):
    doctor = crud_doctor.create_doctor(db_session, doctor_in=generate_doctor_create_data())
    patient1 = create_test_patient(db_session)
    patient2 = create_test_patient(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))

    create_test_appointment(db_session, str(patient1.patient_id), str(doctor.doctor_id), str(schedule.schedule_id))
    create_test_appointment(db_session, str(patient2.patient_id), str(doctor.doctor_id), str(schedule.schedule_id))

    patients = crud_doctor.get_patients_by_doctor_id(db_session, doctor_id=doctor.doctor_id)
    assert len(patients) == 2
    patient_ids = {str(p.patient_id) for p in patients}
    assert str(patient1.patient_id) in patient_ids
    assert str(patient2.patient_id) in patient_ids

    doctor_no_appointments = crud_doctor.create_doctor(db_session, doctor_in=generate_doctor_create_data(name_suffix="NoAppt"))
    patients_no_appointments = crud_doctor.get_patients_by_doctor_id(db_session, doctor_id=doctor_no_appointments.doctor_id)
    assert len(patients_no_appointments) == 0

def test_update_doctor(db_session: Session):
    doctor_in = generate_doctor_create_data()
    created_doctor = crud_doctor.create_doctor(db_session, doctor_in=doctor_in)

    update_data = DoctorUpdate(
        name="Updated Doctor Name",
        email="updated.doctor@example.com",
        specialty="Pediatrics",
        password="new_password"
    )
    updated_doctor = crud_doctor.update_doctor(db_session, doctor_id=created_doctor.doctor_id, doctor_in=update_data)

    assert updated_doctor is not None
    assert str(updated_doctor.doctor_id) == str(created_doctor.doctor_id)
    assert updated_doctor.name == update_data.name
    assert updated_doctor.email == update_data.email
    assert updated_doctor.specialty == update_data.specialty
    assert security.verify_password(update_data.password, updated_doctor.password_hash)

    retrieved_doctor = crud_doctor.get_doctor(db_session, doctor_id=created_doctor.doctor_id)
    assert retrieved_doctor.name == update_data.name
    assert retrieved_doctor.email == update_data.email
    assert retrieved_doctor.specialty == update_data.specialty
    assert security.verify_password(update_data.password, retrieved_doctor.password_hash)

    non_existent_update = crud_doctor.update_doctor(db_session, doctor_id=str(uuid.uuid4()), doctor_in=update_data)
    assert non_existent_update is None

def test_delete_doctor(db_session: Session):
    doctor_in = generate_doctor_create_data()
    created_doctor = crud_doctor.create_doctor(db_session, doctor_in=doctor_in)

    deleted_doctor = crud_doctor.delete_doctor(db_session, doctor_id=created_doctor.doctor_id)
    assert deleted_doctor is not None
    assert str(deleted_doctor.doctor_id) == str(created_doctor.doctor_id)

    retrieved_doctor = crud_doctor.get_doctor(db_session, doctor_id=created_doctor.doctor_id)
    assert retrieved_doctor is None

    non_existent_delete = crud_doctor.delete_doctor(db_session, doctor_id=str(uuid.uuid4()))
    assert non_existent_delete is None
