import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.main import app
from app.db.session import get_db
from app.api.dependencies import get_current_user
from app.models import Doctor, Patient, Schedule, Appointment
from app.crud import crud_schedule, crud_doctor, crud_user, crud_appointment
from app.schemas.schedule import ScheduleCreate, DoctorLeaveRequestInput, LeaveRequestRangeCreate
from app.schemas.patient import PatientCreate
from app.schemas.doctor import DoctorCreate
from app.schemas.appointment import AppointmentCreate
from datetime import date, timedelta
import uuid

def test_doctor_can_open_and_close_clinic(db_session: Session):
    client = TestClient(app)
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. OpenClose", email=f"dr.oc.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Testing", doctor_login_id=f"dr_oc_{uuid.uuid4().hex[:4]}"
    ))
    schedule = crud_schedule.create_schedule(db_session, schedule_in=ScheduleCreate(
        doctor_id=doctor.doctor_id, date=date.today(), time_period="morning", max_patients=10
    ))
    db_session.commit()

    app.dependency_overrides[get_current_user] = lambda: {"role": "doctor", "user_obj": doctor}
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    open_res = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/open-clinic")
    assert open_res.status_code == 200, open_res.text
    db_session.refresh(schedule)
    assert schedule.status == "open"

    close_res = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/close-clinic")
    assert close_res.status_code == 200, close_res.text
    db_session.refresh(schedule)
    assert schedule.status == "closed"
    
    app.dependency_overrides = {}

def test_full_clinic_flow(db_session: Session):
    client = TestClient(app)
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. FullFlow", email=f"dr.ff.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Flow", doctor_login_id=f"dr_ff_{uuid.uuid4().hex[:4]}"
    ))
    patient = crud_user.create_patient(db_session, patient_in=PatientCreate(
        name="Flow Patient", email=f"flow.patient.{uuid.uuid4().hex[:6]}@example.com", password="password",
        dob="1999-01-01", phone="0911223344", card_number=f"CARD{uuid.uuid4().hex[:6]}"
    ))
    schedule = crud_schedule.create_schedule(db_session, schedule_in=ScheduleCreate(
        doctor_id=doctor.doctor_id, date=date.today(), time_period="morning", max_patients=10
    ))
    appointment = crud_appointment.appointment_crud.create(db_session, obj_in=AppointmentCreate(
        doctor_id=doctor.doctor_id, date=schedule.date, time_period=schedule.time_period
    ), patient_id=patient.patient_id, schedule_id=schedule.schedule_id)
    db_session.commit()

    app.dependency_overrides[get_current_user] = lambda: {"role": "doctor", "user_obj": doctor}
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    
    client = TestClient(app)

    open_res = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/open-clinic")
    assert open_res.status_code == 200, open_res.text

    checkin_res = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/appointments/{appointment.appointment_id}/check-in")
    assert checkin_res.status_code == 200, checkin_res.text
    
    call_res = client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/call-next-patient")
    assert call_res.status_code == 200, call_res.text
    assert "已叫號至 A001" in call_res.json()["message"]
    
    app.dependency_overrides = {}

def test_request_range_leave(db_session: Session):
    client = TestClient(app)
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. RangeLeave", email=f"dr.rl.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="TimeOff", doctor_login_id=f"dr_rl_{uuid.uuid4().hex[:4]}"
    ))
    start_date = date.today() + timedelta(days=10)
    for i in range(5):
        crud_schedule.create_schedule(db_session, schedule_in=ScheduleCreate(
            doctor_id=doctor.doctor_id, date=(start_date + timedelta(days=i)), time_period="morning", max_patients=10
        ))
    db_session.commit()

    app.dependency_overrides[get_current_user] = lambda: {"role": "doctor", "user_obj": doctor}
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    
    client = TestClient(app)

    leave_payload = LeaveRequestRangeCreate(
        start_date=start_date,
        end_date=start_date + timedelta(days=2),
        time_periods=["morning"],
        reason="Vacation"
    )
    
    response = client.post("/api/v1/doctor/me/leave-requests/range", json=leave_payload.model_dump(mode="json"))
    assert response.status_code == 201, response.text
    
    data = response.json()
    assert len(data) == 3
    assert data[0]["status"] == "leave_pending"

    app.dependency_overrides = {}

def test_get_waiting_patients(db_session: Session):
    client = TestClient(app)
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. Waitlist", email=f"dr.wl.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Queueing", doctor_login_id=f"dr_wl_{uuid.uuid4().hex[:4]}"
    ))
    schedule = crud_schedule.create_schedule(db_session, schedule_in=ScheduleCreate(
        doctor_id=doctor.doctor_id, date=date.today(), time_period="morning", max_patients=10
    ))
    
    for i in range(3):
        p = crud_user.create_patient(db_session, patient_in=PatientCreate(
            name=f"Wait Patient {i}", email=f"wp.{i}.{uuid.uuid4().hex[:4]}@example.com", password="password",
            dob="1998-01-01", phone=f"090000000{i}", card_number=f"WAIT{i}"
        ))
        crud_appointment.appointment_crud.create(db_session, obj_in=AppointmentCreate(
            doctor_id=doctor.doctor_id, date=schedule.date, time_period=schedule.time_period
        ), patient_id=p.patient_id, schedule_id=schedule.schedule_id)
        
    db_session.commit()

    app.dependency_overrides[get_current_user] = lambda: {"role": "doctor", "user_obj": doctor}
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    
    client = TestClient(app)

    client.post(f"/api/v1/doctor/schedules/{schedule.schedule_id}/open-clinic")

    response = client.get(f"/api/v1/doctor/schedules/{schedule.schedule_id}/waiting-patients")
    assert response.status_code == 200, response.text
    
    data = response.json()
    assert len(data) == 3
    assert data[0]["patient_name"] == "Wait Patient 0"

    app.dependency_overrides = {}

