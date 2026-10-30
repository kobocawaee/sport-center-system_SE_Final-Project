import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta
import pytz
from unittest.mock import patch

from app.crud.visit_call_crud import VisitCallCRUD
from app.schemas.patient import PatientCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate
from app.schemas.appointment import AppointmentCreate
from app.schemas.admin import AdminCreate
from app.crud import crud_patient, crud_doctor, crud_schedule, crud_appointment, crud_admin
from app.models.visit_call import VisitCall
from app.models.patient import Patient
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.appointment import Appointment
from app.models.admin import Admin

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

def create_test_admin(db: Session) -> Admin:
    admin_in = AdminCreate(
        name="Test Admin",
        email=f"admin_{uuid.uuid4().hex[:8]}@example.com",
        account_username=f"admin_user_{uuid.uuid4().hex[:8]}",
        password="testpassword",
        department="General"
    )
    return crud_admin.create_admin(db, admin_in=admin_in)

# --- Fixture for VisitCallCRUD instance ---
@pytest.fixture
def visit_call_crud_instance(db_session: Session):
    return VisitCallCRUD(db_session)

# --- Fixture for prerequisites ---
@pytest.fixture
def setup_visit_call_prerequisites(db_session: Session):
    patient = create_test_patient(db_session)
    doctor = create_test_doctor(db_session)
    schedule = create_test_schedule(db_session, str(doctor.doctor_id))
    appointment = create_test_appointment(db_session, str(patient.patient_id), str(doctor.doctor_id), str(schedule.schedule_id))
    admin = create_test_admin(db_session)
    return patient, doctor, schedule, appointment, admin

# --- Tests for VisitCallCRUD ---

def test_create_visit_call(visit_call_crud_instance: VisitCallCRUD, setup_visit_call_prerequisites):
    patient, doctor, schedule, appointment, admin = setup_visit_call_prerequisites
    
    visit_call = visit_call_crud_instance.create_visit_call(
        db=visit_call_crud_instance.db,
        appointment_id=str(appointment.appointment_id),
        ticket_sequence=1,
        ticket_number="A001",
        called_by=str(admin.admin_id),
        call_type="call",
        call_status="active"
    )

    assert visit_call.call_id is not None
    assert str(visit_call.appointment_id) == str(appointment.appointment_id)
    assert visit_call.ticket_sequence == 1
    assert visit_call.ticket_number == "A001"
    assert str(visit_call.called_by) == str(admin.admin_id)
    assert visit_call.call_type == "call"
    assert visit_call.call_status == "active"
    assert isinstance(visit_call.called_at, datetime)

    retrieved_visit_call = visit_call_crud_instance.db.query(VisitCall).filter(VisitCall.call_id == str(visit_call.call_id)).first()
    assert retrieved_visit_call is not None
    assert str(retrieved_visit_call.appointment_id) == str(appointment.appointment_id)

def test_get_potential_no_shows(visit_call_crud_instance: VisitCallCRUD, setup_visit_call_prerequisites):
    patient, doctor, schedule, appointment, admin = setup_visit_call_prerequisites
    
    potential_no_show_call = visit_call_crud_instance.create_visit_call(
        db=visit_call_crud_instance.db,
        appointment_id=str(appointment.appointment_id),
        ticket_sequence=1,
        ticket_number="A001",
        called_by=str(admin.admin_id),
        call_type="call",
        call_status="active"
    )
    
    appointment.status = "checked_in"
    visit_call_crud_instance.db.add(appointment)
    visit_call_crud_instance.db.commit()
    visit_call_crud_instance.db.refresh(appointment)

    from datetime import timedelta
    taiwan_tz = pytz.timezone('Asia/Taipei')
    now_taiwan = datetime.now(taiwan_tz)
    no_show_threshold = now_taiwan + timedelta(days=1)
    
    potential_no_shows = visit_call_crud_instance.get_potential_no_shows(no_show_threshold)
    assert len(potential_no_shows) >= 1
    assert potential_no_shows[0].call_id == potential_no_show_call.call_id
