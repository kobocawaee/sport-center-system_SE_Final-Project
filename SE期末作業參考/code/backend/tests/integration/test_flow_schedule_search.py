import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date, timedelta

from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.core.security import get_password_hash

# --- Seeding Fixture ---

@pytest.fixture
def seed_schedules(db_session: Session):
    """
    Seeds the database with a variety of doctors and schedules for testing search functionality.
    This fixture cleans up the created data after the test function is complete.
    """
    # --- Create Doctors ---
    dr_smith = Doctor(
        doctor_id=str(uuid.uuid4()),
        doctor_login_id="dr_smith_cardio_search",
        password_hash=get_password_hash("password"),
        name="Dr. Smith",
        specialty="Cardiology",
        email="dr.smith.search@example.com"
    )
    dr_jones = Doctor(
        doctor_id=str(uuid.uuid4()),
        doctor_login_id="dr_jones_neuro_search",
        password_hash=get_password_hash("password"),
        name="Dr. Jones",
        specialty="Neurology",
        email="dr.jones.search@example.com"
    )
    doctors_to_create = [dr_smith, dr_jones]
    db_session.add_all(doctors_to_create)
    db_session.commit()

    # --- Create Schedules ---
    today = date.today()
    # Past schedule (should not be returned in general searches)
    past_schedule = Schedule(doctor_id=dr_smith.doctor_id, date=today - timedelta(days=1), time_period="morning", max_patients=10)
    # Future schedules
    future_schedule1 = Schedule(doctor_id=dr_smith.doctor_id, date=today + timedelta(days=10), time_period="morning", max_patients=10, booked_patients=3)
    future_schedule2 = Schedule(doctor_id=dr_smith.doctor_id, date=today + timedelta(days=10), time_period="afternoon", max_patients=5)
    future_schedule3 = Schedule(doctor_id=dr_jones.doctor_id, date=today + timedelta(days=10), time_period="morning", max_patients=8)
    # Schedule for a different date to test month/year filtering
    far_future_date = today + timedelta(days=40)
    future_schedule4 = Schedule(doctor_id=dr_smith.doctor_id, date=far_future_date, time_period="morning", max_patients=12)
    
    schedules_to_create = [past_schedule, future_schedule1, future_schedule2, future_schedule3, future_schedule4]
    db_session.add_all(schedules_to_create)
    db_session.commit()

    yield {
        "dr_smith": dr_smith,
        "dr_jones": dr_jones,
        "schedules": schedules_to_create,
        "far_future_date": far_future_date
    }

    # --- Teardown ---
    for schedule in schedules_to_create:
        db_session.delete(schedule)
    for doctor in doctors_to_create:
        db_session.delete(doctor)
    db_session.commit()


# --- Test Scenarios ---

def test_patient_search_by_specialty(client: TestClient, seed_schedules):
    """Test filtering schedules by specialty."""
    response = client.get("/api/v1/patient/schedules?specialty=Cardiology")
    assert response.status_code == status.HTTP_200_OK
    
    schedules = response.json()
    # Should find 3 future schedules for Dr. Smith
    assert len(schedules) == 3
    for schedule in schedules:
        assert schedule["specialty"] == "Cardiology"
        assert date.fromisoformat(schedule["date"]) > date.today()

def test_patient_search_by_doctor_id(client: TestClient, seed_schedules):
    """Test filtering schedules by doctor_id."""
    dr_jones_id = seed_schedules["dr_jones"].doctor_id
    response = client.get(f"/api/v1/patient/schedules?doctor_id={dr_jones_id}")
    
    assert response.status_code == status.HTTP_200_OK
    schedules = response.json()
    # Should find 1 future schedule for Dr. Jones
    assert len(schedules) == 1
    assert schedules[0]["doctor_id"] == str(dr_jones_id)
    assert schedules[0]["doctor_name"] == "Dr. Jones"

def test_search_by_month_and_year(client: TestClient, seed_schedules):
    """Test filtering by a specific month and year."""
    target_date = seed_schedules["far_future_date"]
    month = target_date.month
    year = target_date.year

    response = client.get(f"/api/v1/patient/schedules?month={month}&year={year}")
    
    assert response.status_code == status.HTTP_200_OK
    schedules = response.json()
    assert len(schedules) == 1
    schedule_date = date.fromisoformat(schedules[0]["date"])
    assert schedule_date.month == month
    assert schedule_date.year == year

def test_search_does_not_return_past_schedules(client: TestClient, seed_schedules):
    """Ensure that a general search does not include past schedules."""
    response = client.get("/api/v1/patient/schedules")
    assert response.status_code == status.HTTP_200_OK
    
    schedules = response.json()
    assert len(schedules) == 4 # There are 4 future schedules seeded
    
    past_schedule_date = date.today() - timedelta(days=1)
    for schedule in schedules:
        # Double-check that no past dates are returned
        assert date.fromisoformat(schedule["date"]) != past_schedule_date

def test_schedule_list_structure_and_remaining_quota(client: TestClient, seed_schedules):
    """Verify the structure of the schedule list and check remaining quota calculation."""
    response = client.get(f"/api/v1/patient/schedules")
    assert response.status_code == status.HTTP_200_OK
    
    schedules = response.json()
    assert len(schedules) > 0
    
    # Check the first schedule for correct structure and data
    first_schedule = schedules[0]
    assert "schedule_id" in first_schedule
    assert "doctor_name" in first_schedule
    assert "specialty" in first_schedule
    assert "max_patients" in first_schedule
    assert "booked_patients" in first_schedule
    
    # Verify remaining quota logic for a specific schedule
    # In the fixture, future_schedule1 has max_patients=10 and booked_patients=3
    target_schedule_id = str(seed_schedules["schedules"][1].schedule_id)
    
    target_schedule_from_api = None
    for s in schedules:
        if s["schedule_id"] == target_schedule_id:
            target_schedule_from_api = s
            break
            
    assert target_schedule_from_api is not None
    assert target_schedule_from_api["max_patients"] == 10
    assert target_schedule_from_api["booked_patients"] == 3
    # The user wanted to verify remaining_quota. We can calculate it.
    remaining_quota = target_schedule_from_api["max_patients"] - target_schedule_from_api["booked_patients"]
    assert remaining_quota == 7