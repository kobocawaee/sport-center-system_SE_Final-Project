import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.models import Doctor, Schedule
from app.crud import crud_doctor, crud_schedule
from app.schemas.doctor import DoctorCreate
from app.schemas.schedule import ScheduleCreate, LeaveRequestRangeCreate
from app.api.dependencies import get_current_user
from app.main import app
from datetime import date, timedelta
import uuid

def test_admin_can_create_schedule(db_session: Session, authenticated_client_admin):
    client = authenticated_client_admin
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. Schedulable", email=f"dr.sched.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Scheduling", doctor_login_id=f"dr_sched_{uuid.uuid4().hex[:4]}"
    ))
    db_session.commit()

    schedule_payload = {
        "doctor_id": str(doctor.doctor_id),
        "date": (date.today() + timedelta(days=5)).isoformat(),
        "time_period": "morning",
        "max_patients": 15
    }

    response = client.post("/api/v1/schedules/", json=schedule_payload)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["doctor_id"] == str(doctor.doctor_id)
    assert data["max_patients"] == 15

def test_create_conflicting_schedule_fails(db_session: Session, authenticated_client_admin):
    client = authenticated_client_admin
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. Conflict", email=f"dr.conflict.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Conflicts", doctor_login_id=f"dr_conflict_{uuid.uuid4().hex[:4]}"
    ))
    db_session.commit()

    schedule_payload = {
        "doctor_id": str(doctor.doctor_id),
        "date": (date.today() + timedelta(days=6)).isoformat(),
        "time_period": "afternoon",
        "max_patients": 10
    }
    
    response1 = client.post("/api/v1/schedules/", json=schedule_payload)
    assert response1.status_code == 201

    response2 = client.post("/api/v1/schedules/", json=schedule_payload)
    assert response2.status_code == 409
    assert "已有班表" in response2.json()["detail"]


def test_get_public_schedules(db_session: Session, authenticated_client_admin: TestClient):
    client = authenticated_client_admin
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. Public", email=f"dr.public.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Public Relations", doctor_login_id=f"dr_public_{uuid.uuid4().hex[:4]}"
    ))
    schedule_date = date.today() + timedelta(days=20)
    schedule_in = ScheduleCreate(
        doctor_id=doctor.doctor_id, date=schedule_date, time_period="morning", max_patients=1
    )
    crud_schedule.create_schedule(db_session, schedule_in=schedule_in)
    db_session.commit()

    response = client.get(f"/api/v1/schedules/?specialty=Public%20Relations&date_str={schedule_date.isoformat()}")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["doctor_name"] == "Dr. Public"

def test_create_recurring_schedules(db_session: Session, authenticated_client_admin: TestClient):
    client = authenticated_client_admin
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. Recurring", email=f"dr.recur.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Repetition", doctor_login_id=f"dr_recur_{uuid.uuid4().hex[:4]}"
    ))
    db_session.commit()

    recurring_payload = {
        "doctor_id": str(doctor.doctor_id),
        "time_period": "night",
        "start_date": (date.today() + timedelta(days=1)).isoformat(),
        "day_of_week": 0,
        "months_to_create": 1,
        "max_patients": 5
    }

    response = client.post("/api/v1/schedules/recurring", json=recurring_payload)
    assert response.status_code == 201, response.text
    data = response.json()
    assert len(data) > 0
    for schedule in data:
        assert schedule["doctor_id"] == str(doctor.doctor_id)
        assert schedule["time_period"] == "night"
        assert date.fromisoformat(schedule["date"]).weekday() == 0

def test_admin_can_delete_schedule(db_session: Session, authenticated_client_admin: TestClient):
    client = authenticated_client_admin
    doctor = crud_doctor.create_doctor(db_session, doctor_in=DoctorCreate(
        name="Dr. Deletable", email=f"dr.del.{uuid.uuid4().hex[:6]}@example.com",
        password="password", specialty="Deletion", doctor_login_id=f"dr_del_{uuid.uuid4().hex[:4]}"
    ))
    schedule = crud_schedule.create_schedule(db_session, schedule_in=ScheduleCreate(
        doctor_id=doctor.doctor_id, date=date.today() + timedelta(days=30), time_period="morning", max_patients=10
    ))
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 204

    deleted_schedule = crud_schedule.get_schedule(db_session, schedule.schedule_id)
    assert deleted_schedule is None
