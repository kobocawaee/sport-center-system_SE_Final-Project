import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import date, timedelta
import uuid
from contextlib import contextmanager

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

class TestPatientManagementFlow:
    """
    Integration tests for patient CRUD operations managed by an Admin.
    """

    @pytest.fixture(autouse=True)
    def setup_users(self, db_session: Session, mock_admin_user: Admin):
        """Add admin user to the DB for the tests."""
        db_session.add(mock_admin_user)
        db_session.commit()

    def test_admin_patient_crud_lifecycle(self, client: TestClient, mock_admin_user: Admin, db_session: Session):
        """
        Tests the complete CRUD lifecycle for a patient managed by an admin.
        """
        # 1. Admin creates a new patient
        new_patient_email = f"crud_test_patient_{uuid.uuid4().hex}@test.com"
        create_payload = {
            "email": new_patient_email,
            "password": "crudtestpassword",
            "name": "CRUD Test Patient",
            "dob": "1985-05-15",
            "phone": "0912345677",
            "card_number": "CRUD123456"
        }
        with as_user(mock_admin_user, "admin"):
            create_response = client.post("/api/v1/patients/", json=create_payload)
        assert create_response.status_code == 201
        created_patient_id = create_response.json()["patient_id"]
        assert created_patient_id is not None
        assert create_response.json()["email"] == new_patient_email

        # 2. Admin retrieves the created patient by ID
        with as_user(mock_admin_user, "admin"):
            get_response = client.get(f"/api/v1/patients/{created_patient_id}")
        assert get_response.status_code == 200
        retrieved_patient = get_response.json()
        assert retrieved_patient["patient_id"] == created_patient_id
        assert retrieved_patient["name"] == "CRUD Test Patient"

        # 3. Admin updates the patient's details
        update_payload = {"name": "Updated CRUD Patient", "phone": "0987654321"}
        with as_user(mock_admin_user, "admin"):
            update_response = client.put(f"/api/v1/patients/{created_patient_id}", json=update_payload)
        assert update_response.status_code == 200
        updated_patient = update_response.json()
        assert updated_patient["name"] == "Updated CRUD Patient"
        assert updated_patient["phone"] == "0987654321"

        # 4. Admin deletes the patient
        with as_user(mock_admin_user, "admin"):
            delete_response = client.delete(f"/api/v1/patients/{created_patient_id}")
        assert delete_response.status_code == 204

        # 5. Verify the patient is gone
        with as_user(mock_admin_user, "admin"):
            get_after_delete_response = client.get(f"/api/v1/patients/{created_patient_id}")
        assert get_after_delete_response.status_code == 404

    def test_admin_list_patients_with_filters(self, client: TestClient, mock_admin_user: Admin, db_session: Session):
        """
        Tests that an admin can list patients with and without filters.
        """
        # 1. Admin creates a few patients
        patient_data = []
        for i in range(3):
            email = f"list_test_patient_{i}_{uuid.uuid4().hex}@test.com"
            name = f"List Patient {i}"
            payload = {
                "email": email,
                "password": "listtestpassword",
                "name": name,
                "dob": "1990-01-01",
                "phone": f"09112233{i}{i}",
                "card_number": f"LIST{i}{uuid.uuid4().hex[:4]}"
            }
            with as_user(mock_admin_user, "admin"):
                response = client.post("/api/v1/patients/", json=payload)
            assert response.status_code == 201
            patient_data.append(response.json())
        
        # 2. Admin lists all patients (without filters)
        with as_user(mock_admin_user, "admin"):
            all_patients_response = client.get("/api/v1/patients/")
        assert all_patients_response.status_code == 200
        # Ensure we get at least the patients we created, plus any from other tests/fixtures
        assert len(all_patients_response.json()) >= 3

        # 3. Admin lists patients filtered by name
        filter_name = patient_data[0]["name"]
        with as_user(mock_admin_user, "admin"):
            filtered_by_name_response = client.get(f"/api/v1/patients/?name={filter_name}")
        assert filtered_by_name_response.status_code == 200
        assert len(filtered_by_name_response.json()) == 1
        assert filtered_by_name_response.json()[0]["name"] == filter_name

        # 4. Admin lists patients filtered by email
        filter_email = patient_data[1]["email"]
        with as_user(mock_admin_user, "admin"):
            filtered_by_email_response = client.get(f"/api/v1/patients/?email={filter_email}")
        assert filtered_by_email_response.status_code == 200
        assert len(filtered_by_email_response.json()) == 1
        assert filtered_by_email_response.json()[0]["email"] == filter_email
