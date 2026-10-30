import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import date, timedelta
from contextlib import contextmanager
import uuid

from app.main import app
from app.models.doctor import Doctor
from app.models.admin import Admin
from app.models.patient import Patient
from app.api.dependencies import get_current_user, oauth2_scheme

# Helper context manager for setting user overrides
@contextmanager
def as_user(user_obj, role: str):
    """A context manager to temporarily set the authenticated user for a test client call."""
    if role == 'doctor':
        user_id_attr = 'doctor_id'
    elif role == 'admin':
        user_id_attr = 'admin_id'
    elif role == 'patient':
        user_id_attr = 'patient_id'
    else:
        raise ValueError(f"Unknown role: {role}")

    try:
        user_id = getattr(user_obj, user_id_attr)
        
        def override_get_current_user():
            return {
                "user_id": str(user_id), "user_obj": user_obj, "role": role,
            }

        app.dependency_overrides[get_current_user] = override_get_current_user
        app.dependency_overrides[oauth2_scheme] = lambda: "dummy-token"
        yield
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(oauth2_scheme, None)


class TestScheduleCreationFlow:
    """
    Integration tests for complex schedule creation, update, and deletion flows.
    """

    @pytest.fixture(autouse=True)
    def setup_users(self, db_session: Session, mock_doctor_user: Doctor, mock_admin_user: Admin, mock_patient_user: Patient):
        """Add users to the DB for the tests."""
        db_session.add(mock_doctor_user)
        db_session.add(mock_admin_user)
        db_session.add(mock_patient_user)
        db_session.commit()

    def test_create_conflicting_single_schedule_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """
        Tests that creating a single schedule that conflicts with an existing one fails.
        """
        schedule_date = date.today() + timedelta(days=10)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "date": schedule_date.isoformat(),
            "time_period": "morning",
            "max_patients": 10
        }

        # Create the first schedule
        with as_user(mock_admin_user, "admin"):
            response1 = client.post("/api/v1/schedules/", json=schedule_payload)
        assert response1.status_code == 201

        # Attempt to create the exact same schedule again
        with as_user(mock_admin_user, "admin"):
            response2 = client.post("/api/v1/schedules/", json=schedule_payload)
        
        assert response2.status_code == 409
        assert "已有班表" in response2.json()["detail"]

    def test_create_recurring_schedule_with_conflict_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """
        Tests that creating a recurring schedule fails if it conflicts with an existing single schedule.
        """
        # Find the next Monday
        start_date = date.today() + timedelta(days=1)
        while start_date.weekday() != 0: # 0 = Monday
            start_date += timedelta(days=1)
        
        conflict_date = start_date + timedelta(days=7) # The Monday of the next week

        # First, create a single schedule that will conflict
        single_schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "date": conflict_date.isoformat(),
            "time_period": "afternoon",
            "max_patients": 5
        }
        with as_user(mock_admin_user, "admin"):
            response = client.post("/api/v1/schedules/", json=single_schedule_payload)
        assert response.status_code == 201

        # Now, attempt to create a recurring schedule that includes the conflict_date
        recurring_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "start_date": start_date.isoformat(),
            "months_to_create": 1,
            "day_of_week": 0, # Mondays
            "time_period": "afternoon",
            "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            recurring_response = client.post("/api/v1/schedules/recurring", json=recurring_payload)

        assert recurring_response.status_code == 409
        assert "已有班表" in recurring_response.json()["detail"]

    def test_update_and_delete_single_schedule(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """
        Tests updating and then deleting a single schedule.
        """
        schedule_date = date.today() + timedelta(days=20)
        schedule_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "date": schedule_date.isoformat(),
            "time_period": "night",
            "max_patients": 10
        }

        # 1. Create the schedule
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/", json=schedule_payload)
        assert create_response.status_code == 201
        schedule_id = create_response.json()["schedule_id"]

        # 2. Update the schedule
        update_payload = {"max_patients": 20}
        with as_user(mock_admin_user, "admin"):
            update_response = client.put(f"/api/v1/schedules/{schedule_id}", json=update_payload)
        assert update_response.status_code == 200
        assert update_response.json()["max_patients"] == 20
        assert update_response.json()["time_period"] == "night" # Ensure other fields are unchanged

        # 3. Delete the schedule
        with as_user(mock_admin_user, "admin"):
            delete_response = client.delete(f"/api/v1/schedules/{schedule_id}")
        assert delete_response.status_code == 204

        # 4. Verify it's gone
        with as_user(mock_admin_user, "admin"):
            get_response = client.get(f"/api/v1/schedules/{schedule_id}")
        assert get_response.status_code == 404

    def test_list_schedules_with_filters(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """
        Tests listing schedules with various filters.
        """
        # Create a known schedule to filter for
        schedule_date = date.today() + timedelta(days=30)
        with as_user(mock_admin_user, "admin"):
            client.post("/api/v1/schedules/", json={
                "doctor_id": str(mock_doctor_user.doctor_id),
                "date": schedule_date.isoformat(),
                "time_period": "morning",
                "max_patients": 10
            })
        
        # Filter by doctor_id
        with as_user(mock_admin_user, "admin"):
            response = client.get(f"/api/v1/schedules/?doctor_ids={mock_doctor_user.doctor_id}")
        assert response.status_code == 200
        assert len(response.json()) >= 1
        assert response.json()[0]["doctor_id"] == str(mock_doctor_user.doctor_id)

        # Filter by date
        with as_user(mock_admin_user, "admin"):
            response = client.get(f"/api/v1/schedules/?date={schedule_date.isoformat()}")
        assert response.status_code == 200
        assert len(response.json()) >= 1
        assert response.json()[0]["date"] == schedule_date.isoformat()

        # Filter by month and year
        with as_user(mock_admin_user, "admin"):
            response = client.get(f"/api/v1/schedules/?year={schedule_date.year}&month={schedule_date.month}")
        assert response.status_code == 200
        assert len(response.json()) >= 1

    def test_recurring_schedule_lifecycle(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """
        Tests the full lifecycle of a recurring schedule: create, get by group, update group, delete future.
        """
        # Find the next Tuesday
        start_date = date.today() + timedelta(days=1)
        while start_date.weekday() != 1: # 1 = Tuesday
            start_date += timedelta(days=1)

        # 1. Create a recurring schedule for 2 months
        recurring_payload = {
            "doctor_id": str(mock_doctor_user.doctor_id),
            "start_date": start_date.isoformat(),
            "months_to_create": 2,
            "day_of_week": 1, # Tuesdays
            "time_period": "morning",
            "max_patients": 10
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/schedules/recurring", json=recurring_payload)
        assert create_response.status_code == 201
        schedules = create_response.json()
        assert len(schedules) >= 8 # Should be at least 8 Tuesdays in 2 months
        recurring_group_id = schedules[0]["recurring_group_id"]
        first_schedule_id = schedules[0]["schedule_id"]
        assert recurring_group_id is not None

        # 2. Update all schedules in the group
        update_payload = {"time_period": "afternoon", "max_patients": 15}
        with as_user(mock_admin_user, "admin"):
            update_response = client.put(f"/api/v1/schedules/recurring/{recurring_group_id}", json=update_payload)
        assert update_response.status_code == 200
        updated_schedules = update_response.json()
        assert len(updated_schedules) == len(schedules)
        
        # 3. Verify the update by checking a single schedule from the group
        with as_user(mock_admin_user, "admin"):
            get_response = client.get(f"/api/v1/schedules/{first_schedule_id}")
        assert get_response.status_code == 200
        assert get_response.json()["time_period"] == "afternoon"
        assert get_response.json()["max_patients"] == 15

        # 4. Delete future instances of the recurring schedule
        delete_from_date = start_date + timedelta(days=30)
        with as_user(mock_admin_user, "admin"):
            delete_response = client.delete(f"/api/v1/schedules/recurring/{recurring_group_id}?start_date={delete_from_date.isoformat()}")
        assert delete_response.status_code == 200
        assert "message" in delete_response.json()
        
    def test_update_schedule_to_conflict_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor):
        """
        Tests that updating a schedule to a time that conflicts with another fails.
        """
        date1 = date.today() + timedelta(days=40)
        date2 = date.today() + timedelta(days=41)

        # Create two separate schedules
        with as_user(mock_admin_user, "admin"):
            res1 = client.post("/api/v1/schedules/", json={"doctor_id": str(mock_doctor_user.doctor_id), "date": date1.isoformat(), "time_period": "morning", "max_patients": 10})
            res2 = client.post("/api/v1/schedules/", json={"doctor_id": str(mock_doctor_user.doctor_id), "date": date2.isoformat(), "time_period": "morning", "max_patients": 10})
        assert res1.status_code == 201
        assert res2.status_code == 201
        schedule2_id = res2.json()["schedule_id"]

        # Try to update the second schedule to conflict with the first
        update_payload = {"date": date1.isoformat()}
        with as_user(mock_admin_user, "admin"):
            update_response = client.put(f"/api/v1/schedules/{schedule2_id}", json=update_payload)
        
        assert update_response.status_code == 409
    
    def test_delete_schedule_with_bookings_fails(self, client: TestClient, mock_admin_user: Admin, mock_doctor_user: Doctor, mock_patient_user: Patient):
        """
        Tests that deleting a schedule with active bookings fails.
        """
        schedule_date = date.today() + timedelta(days=50)
        
        # 1. Create schedule
        with as_user(mock_admin_user, "admin"):
            create_res = client.post("/api/v1/schedules/", json={"doctor_id": str(mock_doctor_user.doctor_id), "date": schedule_date.isoformat(), "time_period": "morning", "max_patients": 10})
        assert create_res.status_code == 201
        schedule_id = create_res.json()["schedule_id"]

        # 2. Patient books an appointment
        with as_user(mock_patient_user, "patient"):
            appt_payload = {"doctor_id": str(mock_doctor_user.doctor_id), "date": schedule_date.isoformat(), "time_period": "morning"}
            appt_res = client.post("/api/v1/patient/appointments", json=appt_payload)
        assert appt_res.status_code == 201

        # 3. Attempt to delete the schedule
        with as_user(mock_admin_user, "admin"):
            delete_response = client.delete(f"/api/v1/schedules/{schedule_id}")
        assert delete_response.status_code == 409
        assert "Cannot delete schedule with active bookings" in delete_response.json()["detail"]
