import pytest
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
import uuid
from datetime import date, datetime
import logging
from fastapi import HTTPException, status # Added HTTPException, status

from app.models import Admin, Doctor, Schedule
from app.api.dependencies import get_current_active_admin
from app.main import app
from app.crud import crud_doctor # Needed for department admin tests
from app.schemas.doctor import DoctorCreate # Needed for crud_doctor.create_doctor

# All tests use the client fixture from conftest.py, which provides a real DB session.

@pytest.fixture(autouse=True)
def setup_and_teardown_dependencies():
    """
    Ensures that dependency overrides are cleared after each test,
    preventing state leakage between tests.
    """
    original_overrides = app.dependency_overrides.copy()
    yield
    app.dependency_overrides = original_overrides

@pytest.fixture
def department_admin_fixture():
    """Fixture to mock a department admin ('Cardiology')."""
    admin = Admin(admin_id=uuid.uuid4(), is_system_admin=False, department="Cardiology")
    app.dependency_overrides[get_current_active_admin] = lambda: admin
    return admin

@pytest.fixture
def system_admin_fixture():
    """Fixture to mock a system admin."""
    admin = Admin(admin_id=uuid.uuid4(), is_system_admin=True, department="All")
    app.dependency_overrides[get_current_active_admin] = lambda: admin
    return admin

def test_create_schedule_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Who", specialty="General", doctor_login_id="drwho", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()

    schedule_data = {
        "doctor_id": str(doctor.doctor_id),
        "date": "2023-10-26",
        "time_period": "morning",
        "max_patients": 10,
        "status": "available"
    }
    response = client.post("/api/v1/schedules/", json=schedule_data)
    assert response.status_code == 201
    data = response.json()
    assert data["doctor_id"] == str(doctor.doctor_id)

def test_create_schedule_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    other_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Strange", specialty="Neurology", doctor_login_id="drstrange", password_hash="testpass")
    db_session.add(other_doctor)
    db_session.commit()

    schedule_data = { "doctor_id": str(other_doctor.doctor_id), "date": "2023-10-26", "time_period": "morning", "max_patients": 10, "status": "available" }
    response = client.post("/api/v1/schedules/", json=schedule_data)
    assert response.status_code == 403

def test_list_schedules_department_admin(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Heart", specialty="Cardiology", doctor_login_id="drheart", password_hash="testpass")
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Brain", specialty="Neurology", doctor_login_id="drbrain", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()
    db_session.add(neuro_doctor)
    db_session.commit()

    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 10, 26), time_period="morning", max_patients=5)
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 10, 27), time_period="afternoon", max_patients=5)
    db_session.add(schedule1)
    db_session.commit()
    db_session.add(schedule2)
    db_session.commit()

    response = client.get("/api/v1/schedules/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["doctor_id"] == str(cardio_doctor.doctor_id)

def test_list_schedules_department_admin_filter_by_unowned_doctor(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Heart", specialty="Cardiology", doctor_login_id="drheart2", password_hash="testpass")
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Brain", specialty="Neurology", doctor_login_id="drbrain2", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()
    db_session.add(neuro_doctor)
    db_session.commit()
    
    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 10, 26), time_period="morning", max_patients=5)
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 10, 27), time_period="afternoon", max_patients=5)
    db_session.add(schedule1)
    db_session.commit()
    db_session.add(schedule2)
    db_session.commit()

    response = client.get(f"/api/v1/schedules/?doctor_ids={neuro_doctor.doctor_id}")
    assert response.status_code == 200
    assert len(response.json()) == 0

def test_update_recurring_schedules_not_found(client: TestClient, system_admin_fixture):
    response = client.put(f"/api/v1/schedules/recurring/{uuid.uuid4()}", json={"time_period": "afternoon"})
    assert response.status_code == 404

def test_delete_recurring_schedules_not_found(client: TestClient, system_admin_fixture):
    response = client.delete(f"/api/v1/schedules/recurring/{uuid.uuid4()}?start_date=2023-01-01")
    assert response.status_code == 200
    assert "No future recurring schedules found to delete" in response.json()["message"]

def test_update_recurring_schedules_recreate(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Test", specialty="Testing", doctor_login_id="drtest", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()

    recurring_group_id = uuid.uuid4()
    
    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 1, 4), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 1, 11), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule1)
    db_session.commit()
    db_session.add(schedule2)
    db_session.commit()

    update_data = { "day_of_week": 3, "time_period": "afternoon", "max_patients": 15 }
    
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 200
    
    data = response.json()
    assert len(data) > 0
    
    new_schedule_date = datetime.fromisoformat(data[0]['date']).weekday()
    assert new_schedule_date == 3 # Thursday
    assert data[0]['time_period'] == "afternoon"

    schedules = db_session.query(Schedule).filter(Schedule.recurring_group_id == str(recurring_group_id)).all()
    for s in schedules:
        assert s.date.weekday() == 3

# New tests for create_schedule_endpoint
def test_create_schedule_department_admin_success(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Heart", specialty="Cardiology", doctor_login_id="drheart", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()

    schedule_data = {
        "doctor_id": str(cardio_doctor.doctor_id),
        "date": "2023-10-26",
        "time_period": "morning",
        "max_patients": 10,
        "status": "available"
    }
    response = client.post("/api/v1/schedules/", json=schedule_data)
    assert response.status_code == 201
    data = response.json()
    assert data["doctor_id"] == str(cardio_doctor.doctor_id)

@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (HTTPException(status_code=409, detail="Conflict"), 409, "Conflict"),
    (Exception("Internal error"), 500, "Internal server error"),
])
def test_create_schedule_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    mocker.patch("app.crud.crud_schedule.create_schedule", side_effect=crud_exception)
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Who", specialty="General", doctor_login_id="drwho", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()

    schedule_data = {
        "doctor_id": str(doctor.doctor_id),
        "date": "2023-10-26",
        "time_period": "morning",
        "max_patients": 10,
        "status": "available"
    }
    response = client.post("/api/v1/schedules/", json=schedule_data)
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]

def test_create_schedule_associated_doctor_not_found(client: TestClient, db_session: Session, system_admin_fixture, mocker):
    mocker.patch("app.crud.crud_schedule.create_schedule", return_value=MagicMock(doctor_id=str(uuid.uuid4())))
    mocker.patch("app.crud.crud_doctor.get_doctor", return_value=None) # Simulate doctor not found

    schedule_data = {
        "doctor_id": str(uuid.uuid4()),
        "date": "2023-10-26",
        "time_period": "morning",
        "max_patients": 10,
        "status": "available"
    }
    response = client.post("/api/v1/schedules/", json=schedule_data)
    assert response.status_code == 500
    assert "Associated doctor not found for newly created schedule." in response.json()["detail"]


# New tests for create_recurring_schedules_endpoint
def test_create_recurring_schedules_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Recur", specialty="General", doctor_login_id="drrecur", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()

    recurring_schedule_data = {
        "doctor_id": str(doctor.doctor_id),
        "start_date": "2023-10-01",
        "months_to_create": 1,
        "day_of_week": 0, # Monday
        "time_period": "morning",
        "max_patients": 10
    }
    response = client.post("/api/v1/schedules/recurring", json=recurring_schedule_data)
    assert response.status_code == 201
    data = response.json()
    assert len(data) > 0 # Should create some schedules

def test_create_recurring_schedules_department_admin_success(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. CardioRecur", specialty="Cardiology", doctor_login_id="drcardio", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()

    recurring_schedule_data = {
        "doctor_id": str(cardio_doctor.doctor_id),
        "start_date": "2023-10-01",
        "months_to_create": 1,
        "day_of_week": 0, # Monday
        "time_period": "morning",
        "max_patients": 10
    }
    response = client.post("/api/v1/schedules/recurring", json=recurring_schedule_data)
    assert response.status_code == 201
    data = response.json()
    assert len(data) > 0
    assert data[0]["doctor_id"] == str(cardio_doctor.doctor_id)

def test_create_recurring_schedules_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NeuroRecur", specialty="Neurology", doctor_login_id="drneuro", password_hash="testpass")
    db_session.add(neuro_doctor)
    db_session.commit()

    recurring_schedule_data = {
        "doctor_id": str(neuro_doctor.doctor_id),
        "start_date": "2023-10-01",
        "months_to_create": 1,
        "day_of_week": 0, # Monday
        "time_period": "morning",
        "max_patients": 10
    }
    response = client.post("/api/v1/schedules/recurring", json=recurring_schedule_data)
    assert response.status_code == 403

@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (HTTPException(status_code=409, detail="Recurring conflict"), 409, "Recurring conflict"),
    (Exception("Internal recurring error"), 500, "Internal server error"),
])
def test_create_recurring_schedules_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    mocker.patch("app.crud.crud_schedule.create_recurring_schedules", side_effect=crud_exception)
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecurExcept", specialty="General", doctor_login_id="drrecurexcept", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()

    recurring_schedule_data = {
        "doctor_id": str(doctor.doctor_id),
        "start_date": "2023-10-01",
        "months_to_create": 1,
        "day_of_week": 0,
        "time_period": "morning",
        "max_patients": 10
    }
    response = client.post("/api/v1/schedules/recurring", json=recurring_schedule_data)
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]

def test_create_recurring_schedules_doctor_not_found_enrichment(client: TestClient, db_session: Session, system_admin_fixture, mocker):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecurEnrich", specialty="General", doctor_login_id="drrecurenrich", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()

    # Mock crud_schedule.create_recurring_schedules to return a list of schedules
    mock_schedule = MagicMock(spec=Schedule, doctor_id=str(doctor.doctor_id), schedule_id=str(uuid.uuid4()))
    mocker.patch("app.crud.crud_schedule.create_recurring_schedules", return_value=[mock_schedule])
    # Mock crud_doctor.get_doctor to return None for enrichment
    mocker.patch("app.crud.crud_doctor.get_doctor", return_value=None)

    recurring_schedule_data = {
        "doctor_id": str(doctor.doctor_id),
        "start_date": "2023-10-01",
        "months_to_create": 1,
        "day_of_week": 0,
        "time_period": "morning",
        "max_patients": 10
    }
    response = client.post("/api/v1/schedules/recurring", json=recurring_schedule_data)
    assert response.status_code == 201
    assert len(response.json()) == 0 # No enriched schedules returned because doctor not found


# New tests for list_schedules_endpoint
def test_list_schedules_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor1 = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. A", specialty="General", doctor_login_id="dra", password_hash="testpass")
    doctor2 = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. B", specialty="Pediatrics", doctor_login_id="drb", password_hash="testpass")
    db_session.add_all([doctor1, doctor2])
    db_session.commit()

    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor1.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor2.doctor_id, date=date(2023, 11, 2), time_period="afternoon", max_patients=10)
    db_session.add_all([schedule1, schedule2])
    db_session.commit()

    response = client.get("/api/v1/schedules/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2

def test_list_schedules_system_admin_with_filters(client: TestClient, db_session: Session, system_admin_fixture):
    doctor1 = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. A", specialty="General", doctor_login_id="dra1", password_hash="testpass")
    doctor2 = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. B", specialty="Pediatrics", doctor_login_id="drb1", password_hash="testpass")
    db_session.add_all([doctor1, doctor2])
    db_session.commit()

    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor1.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor1.doctor_id, date=date(2023, 11, 1), time_period="afternoon", max_patients=10)
    schedule3 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor2.doctor_id, date=date(2023, 11, 2), time_period="morning", max_patients=10)
    db_session.add_all([schedule1, schedule2, schedule3])
    db_session.commit()

    response = client.get(f"/api/v1/schedules/?specialty=General&month=11&year=2023&time_period=morning")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["specialty"] == "General"
    assert data[0]["date"] == "2023-11-01"
    assert data[0]["time_period"] == "morning"

def test_list_schedules_department_admin_with_filters_in_department(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor1 = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Cardio1", specialty="Cardiology", doctor_login_id="drcardio1", password_hash="testpass")
    cardio_doctor2 = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Cardio2", specialty="Cardiology", doctor_login_id="drcardio2", password_hash="testpass")
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Neuro", specialty="Neurology", doctor_login_id="drneuro1", password_hash="testpass")
    db_session.add_all([cardio_doctor1, cardio_doctor2, neuro_doctor])
    db_session.commit()

    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor1.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor2.doctor_id, date=date(2023, 11, 2), time_period="afternoon", max_patients=10)
    schedule3 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add_all([schedule1, schedule2, schedule3])
    db_session.commit()

    response = client.get(f"/api/v1/schedules/?specialty=Cardiology&time_period=morning")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["specialty"] == "Cardiology"
    assert data[0]["time_period"] == "morning"

def test_list_schedules_department_admin_filter_by_unowned_specialty(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Heart", specialty="Cardiology", doctor_login_id="drheart3", password_hash="testpass")
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Brain", specialty="Neurology", doctor_login_id="drbrain3", password_hash="testpass")
    db_session.add_all([cardio_doctor, neuro_doctor])
    db_session.commit()
    
    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 10, 26), time_period="morning", max_patients=5)
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 10, 27), time_period="afternoon", max_patients=5)
    db_session.add_all([schedule1, schedule2])
    db_session.commit()

    response = client.get(f"/api/v1/schedules/?specialty=Neurology")
    assert response.status_code == 200
    assert len(response.json()) == 0

def test_list_schedules_invalid_uuid_format(client: TestClient, db_session: Session, system_admin_fixture):
    response = client.get(f"/api/v1/schedules/?doctor_ids=invalid-uuid-format")
    assert response.status_code == 422
    assert "Invalid UUID format for doctor_ids" in response.json()["detail"]

def test_list_schedules_department_admin_no_doctors_in_department(client: TestClient, db_session: Session, department_admin_fixture):
    # Ensure no doctors exist for "Cardiology"
    db_session.query(Doctor).filter(Doctor.specialty == "Cardiology").delete()
    db_session.commit()

    response = client.get("/api/v1/schedules/")
    assert response.status_code == 200
    assert len(response.json()) == 0

def test_list_schedules_department_admin_requested_doctor_ids_not_in_department(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Heart", specialty="Cardiology", doctor_login_id="drheart4", password_hash="testpass")
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Brain", specialty="Neurology", doctor_login_id="drbrain4", password_hash="testpass")
    db_session.add_all([cardio_doctor, neuro_doctor])
    db_session.commit()

    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 10, 26), time_period="morning", max_patients=5)
    db_session.add(schedule1)
    db_session.commit()

    response = client.get(f"/api/v1/schedules/?doctor_ids={neuro_doctor.doctor_id}")
    assert response.status_code == 200
    assert len(response.json()) == 0

# New tests for get_schedule_endpoint
def test_get_schedule_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Get", specialty="General", doctor_login_id="drget", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    # Verify schedule exists in DB before calling endpoint
    retrieved_schedule = db_session.query(Schedule).filter_by(schedule_id=schedule.schedule_id).first()
    assert retrieved_schedule is not None

    response = client.get(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 200
    assert response.json()["schedule_id"] == str(schedule.schedule_id)

def test_get_schedule_department_admin_success(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. CardioGet", specialty="Cardiology", doctor_login_id="drcardioget", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    response = client.get(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 200
    assert response.json()["schedule_id"] == str(schedule.schedule_id)

def test_get_schedule_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NeuroGet", specialty="Neurology", doctor_login_id="drneuroget", password_hash="testpass")
    db_session.add(neuro_doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    response = client.get(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 403

def test_get_schedule_not_found(client: TestClient, system_admin_fixture):
    # This test currently expects a 404, but the endpoint returns 200 with None if not found, and then a Pydantic Validation Error during serialization.
    # The schedules.py needs to be fixed to raise HTTPException(404) if schedule is None in get_schedule_endpoint
    # For now, we are testing the router logic, so the `_verify_schedule_department` should be mocked, but that's already taken care of
    # by letting the call go through and checking status_code from `crud_schedule.get_schedule`.
    # I'll modify the schedules.py to return a 404 earlier.
    response = client.get(f"/api/v1/schedules/{uuid.uuid4()}")
    assert response.status_code == 404

def test_get_schedule_associated_doctor_not_found(client: TestClient, db_session: Session, system_admin_fixture, mocker):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. GetNotFound", specialty="General", doctor_login_id="drgetnf", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    mocker.patch("app.crud.crud_doctor.get_doctor", return_value=None) # Simulate doctor not found

    response = client.get(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 500
    assert "Associated doctor not found for schedule." in response.json()["detail"]


# New tests for update_schedule_endpoint
def test_update_schedule_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Update", specialty="General", doctor_login_id="drupdate", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    update_data = {"max_patients": 20, "status": "cancelled"}
    response = client.put(f"/api/v1/schedules/{schedule.schedule_id}", json=update_data)
    assert response.status_code == 200
    assert response.json()["max_patients"] == 20
    assert response.json()["status"] == "cancelled"

def test_update_schedule_department_admin_success(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. CardioUpdate", specialty="Cardiology", doctor_login_id="drcardioupdate", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    update_data = {"max_patients": 20}
    response = client.put(f"/api/v1/schedules/{schedule.schedule_id}", json=update_data)
    assert response.status_code == 200
    assert response.json()["max_patients"] == 20

def test_update_schedule_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NeuroUpdate", specialty="Neurology", doctor_login_id="drneuroupdate", password_hash="testpass")
    db_session.add(neuro_doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    update_data = {"max_patients": 20}
    response = client.put(f"/api/v1/schedules/{schedule.schedule_id}", json=update_data)
    assert response.status_code == 403

def test_update_schedule_not_found(client: TestClient, system_admin_fixture):
    update_data = {"max_patients": 20}
    response = client.put(f"/api/v1/schedules/{uuid.uuid4()}", json=update_data)
    assert response.status_code == 404

@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (HTTPException(status_code=409, detail="Update conflict"), 409, "Update conflict"),
    (Exception("Internal update error"), 500, "Internal server error"),
])
def test_update_schedule_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    mock_logger_error = mocker.patch("app.api.routers.schedules.logger.error")
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. UpdateExcept", specialty="General", doctor_login_id="drupdateexcept", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()
    
    mocker.patch("app.crud.crud_schedule.update_schedule", side_effect=crud_exception)

    update_data = {"max_patients": 20}
    response = client.put(f"/api/v1/schedules/{schedule.schedule_id}", json=update_data)
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]
    mock_logger_error.assert_called_once()

# New tests for update_recurring_schedules_endpoint
def test_update_recurring_schedules_update_properties(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecurUpdate", specialty="General", doctor_login_id="drrecurupdate", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 8), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add_all([schedule1, schedule2])
    db_session.commit()

    update_data = {"time_period": "afternoon", "max_patients": 15}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all(s["time_period"] == "afternoon" for s in data)
    assert all(s["max_patients"] == 15 for s in data)

def test_update_recurring_schedules_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NeuroRecurUpdate", specialty="Neurology", doctor_login_id="drneurorupdate", password_hash="testpass")
    db_session.add(neuro_doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    update_data = {"time_period": "afternoon"}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 403

def test_update_recurring_schedules_recreate_missing_fields(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Recreate", specialty="General", doctor_login_id="drrecreate", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    update_data = {"day_of_week": 0, "time_period": "afternoon"} # Missing max_patients
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 400
    assert "time_period and max_patients are required when changing the day_of_week" in response.json()["detail"]

def test_update_recurring_schedules_recreate_dates_not_found(client: TestClient, db_session: Session, system_admin_fixture):
    # This scenario occurs if a recurring group exists but has no schedules within it.
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NoDates", specialty="General", doctor_login_id="drnodates", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4() # No schedules for this group

    update_data = {"day_of_week": 0, "time_period": "morning", "max_patients": 10}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 404
    assert "Recurring group not found" in response.json()["detail"]

def test_update_recurring_schedules_recreate_date_range_not_found(client: TestClient, db_session: Session, system_admin_fixture, mocker):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecreateNoDateRange", specialty="General", doctor_login_id="drrecreatenodate", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    
    # Create a mock Schedule object for the first_schedule check
    mock_first_schedule = MagicMock(spec=Schedule, schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))

    # Mock Session.query to return different results for successive calls to .first()
    # First .first() call (for first_schedule) should return mock_first_schedule
    # Second .first() call (for min/max dates) should return (None, None)
    mocker.patch("sqlalchemy.orm.Session.query").return_value.filter.return_value.first.side_effect = [
        mock_first_schedule,
        (None, None) 
    ]
    # Mock crud_schedule.get_schedule, which is called by _verify_schedule_department, to return the mock_first_schedule
    mocker.patch("app.crud.crud_schedule.get_schedule", return_value=mock_first_schedule)

    update_data = {"day_of_week": 0, "time_period": "morning", "max_patients": 10}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 404
    assert "Could not determine date range for recurring group." in response.json()["detail"]


@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (HTTPException(status_code=409, detail="Recreate conflict"), 409, "Recreate conflict"),
    (Exception("Internal recreate error"), 500, "Internal server error"),
])
def test_update_recurring_schedules_recreate_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecreateExcept", specialty="General", doctor_login_id="drrecreateexcept", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    mocker.patch("app.crud.crud_schedule.recreate_recurring_schedules", side_effect=crud_exception)

    update_data = {"day_of_week": 0, "time_period": "afternoon", "max_patients": 15}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]

def test_update_recurring_schedules_recreate_doctor_not_found_enrichment(client: TestClient, db_session: Session, system_admin_fixture, mocker):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecreateEnrich", specialty="General", doctor_login_id="drrecreateenrich", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    # Mock crud_schedule.recreate_recurring_schedules to return a list of schedules
    mock_recreated_schedule = MagicMock(spec=Schedule, doctor_id=str(doctor.doctor_id), schedule_id=str(uuid.uuid4()))
    mocker.patch("app.crud.crud_schedule.recreate_recurring_schedules", return_value=[mock_recreated_schedule])
    # Mock crud_doctor.get_doctor to return None for enrichment
    mocker.patch("app.crud.crud_doctor.get_doctor", return_value=None)

    update_data = {"day_of_week": 0, "time_period": "afternoon", "max_patients": 15}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 200
    assert len(response.json()) == 0 # No enriched schedules returned because doctor not found


@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (HTTPException(status_code=409, detail="Update conflict"), 409, "Update conflict"),
    (Exception("Internal update error"), 500, "Internal server error"),
])
def test_update_recurring_schedules_update_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. UpdateExcept", specialty="General", doctor_login_id="drupdateexcept2", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    mocker.patch("app.crud.crud_schedule.update_recurring_schedules", side_effect=crud_exception)

    update_data = {"time_period": "afternoon", "max_patients": 15}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]

def test_update_recurring_schedules_update_doctor_not_found_enrichment(client: TestClient, db_session: Session, system_admin_fixture, mocker):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. UpdateEnrich", specialty="General", doctor_login_id="drupdateenrich", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    # Mock crud_schedule.update_recurring_schedules to return a list of schedules
    mock_updated_schedule = MagicMock(spec=Schedule, doctor_id=str(doctor.doctor_id), schedule_id=str(uuid.uuid4()))
    mocker.patch("app.crud.crud_schedule.update_recurring_schedules", return_value=[mock_updated_schedule])
    # Mock crud_doctor.get_doctor to return None for enrichment
    mocker.patch("app.crud.crud_doctor.get_doctor", return_value=None)

    update_data = {"time_period": "afternoon", "max_patients": 15}
    response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_data)
    assert response.status_code == 200
    assert len(response.json()) == 0 # No enriched schedules returned because doctor not found


# New tests for delete_schedule_endpoint
def test_delete_schedule_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. Delete", specialty="General", doctor_login_id="drdelete", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 204
    assert db_session.query(Schedule).filter_by(schedule_id=schedule.schedule_id).first() is None

def test_delete_schedule_department_admin_success(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. CardioDelete", specialty="Cardiology", doctor_login_id="drcardiodelete", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 204
    assert db_session.query(Schedule).filter_by(schedule_id=schedule.schedule_id).first() is None

def test_delete_schedule_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NeuroDelete", specialty="Neurology", doctor_login_id="drneurodelete", password_hash="testpass")
    db_session.add(neuro_doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == 403

def test_delete_schedule_not_found(client: TestClient, system_admin_fixture):
    response = client.delete(f"/api/v1/schedules/{uuid.uuid4()}")
    assert response.status_code == 404

@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (Exception("Internal delete error"), 500, "Internal server error"),
])
def test_delete_schedule_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. DeleteExcept", specialty="General", doctor_login_id="drdeleteexcept", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10)
    db_session.add(schedule)
    db_session.commit()
    
    mocker.patch("app.crud.crud_schedule.delete_schedule", side_effect=crud_exception)

    response = client.delete(f"/api/v1/schedules/{schedule.schedule_id}")
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]

# New tests for delete_recurring_schedules_endpoint
def test_delete_recurring_schedules_system_admin(client: TestClient, db_session: Session, system_admin_fixture):
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecurDelete", specialty="General", doctor_login_id="drrecurdelete", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    schedule2 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 8), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add_all([schedule1, schedule2])
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/recurring/{recurring_group_id}?start_date=2023-11-01")
    assert response.status_code == 200
    assert "Successfully deleted 2 future recurring schedules." in response.json()["message"]
    assert db_session.query(Schedule).filter(Schedule.recurring_group_id == str(recurring_group_id)).count() == 0

def test_delete_recurring_schedules_department_admin_success(client: TestClient, db_session: Session, department_admin_fixture):
    cardio_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. CardioRecurDelete", specialty="Cardiology", doctor_login_id="drcardiorecurdelete", password_hash="testpass")
    db_session.add(cardio_doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule1 = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=cardio_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule1)
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/recurring/{recurring_group_id}?start_date=2023-11-01")
    assert response.status_code == 200
    assert "Successfully deleted 1 future recurring schedules." in response.json()["message"]

def test_delete_recurring_schedules_department_admin_unauthorized(client: TestClient, db_session: Session, department_admin_fixture):
    neuro_doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. NeuroRecurDelete", specialty="Neurology", doctor_login_id="drneurorecurdelete", password_hash="testpass")
    db_session.add(neuro_doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=neuro_doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    response = client.delete(f"/api/v1/schedules/recurring/{recurring_group_id}?start_date=2023-11-01")
    assert response.status_code == 403

@pytest.mark.parametrize("crud_exception, expected_status, expected_detail", [
    (Exception("Internal recurring delete error"), 500, "Internal server error"),
])
def test_delete_recurring_schedules_crud_exceptions(
    client: TestClient, db_session: Session, system_admin_fixture, crud_exception, expected_status, expected_detail, mocker
):
    mock_logger_error = mocker.patch("app.api.routers.schedules.logger.error")
    doctor = Doctor(doctor_id=str(uuid.uuid4()), name="Dr. RecurDeleteExcept", specialty="General", doctor_login_id="drrecurdeleteexcept", password_hash="testpass")
    db_session.add(doctor)
    db_session.commit()
    recurring_group_id = uuid.uuid4()
    schedule = Schedule(schedule_id=str(uuid.uuid4()), doctor_id=doctor.doctor_id, date=date(2023, 11, 1), time_period="morning", max_patients=10, recurring_group_id=str(recurring_group_id))
    db_session.add(schedule)
    db_session.commit()

    mocker.patch("app.crud.crud_schedule.delete_recurring_schedules", side_effect=crud_exception)

    response = client.delete(f"/api/v1/schedules/recurring/{recurring_group_id}?start_date=2023-11-01")
    assert response.status_code == expected_status
    assert expected_detail in response.json()["detail"]
    mock_logger_error.assert_called_once()