import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from faker import Faker
import uuid

from app.models.doctor import Doctor

fake = Faker()

# --- Test Cases for Admin Managing Doctors ---

class TestAdminManageDoctors:
    """
    Integration tests for an admin managing doctor accounts.
    Covers endpoints in `routers/doctors.py` and logic in `crud/crud_doctor.py`.
    """

    def test_admin_create_doctor_success(self, authenticated_client_admin: TestClient):
        """Test a system admin successfully creating a new doctor."""
        doctor_email = fake.email()
        doctor_login_id = fake.user_name()
        
        payload = {
            "name": fake.name(),
            "password": "doctorpassword",
            "specialty": "Cardiology",
            "email": doctor_email,
            "doctor_login_id": doctor_login_id
        }
        response = authenticated_client_admin.post("/api/v1/doctors/", json=payload)
        
        assert response.status_code == 201, response.text
        data = response.json()
        assert data["email"] == doctor_email
        assert data["doctor_login_id"] == doctor_login_id
        assert "doctor_id" in data

    def test_admin_create_doctor_duplicate_email(self, authenticated_client_admin: TestClient, mock_doctor_user: Doctor, db_session: Session):
        """Test creating a doctor with an already existing email."""
        db_session.add(mock_doctor_user)
        db_session.commit()

        payload = {
            "name": fake.name(),
            "password": "newpassword",
            "specialty": "General",
            "email": mock_doctor_user.email,  # Duplicate email
            "doctor_login_id": fake.unique.user_name()
        }
        response = authenticated_client_admin.post("/api/v1/doctors/", json=payload)
        
        assert response.status_code == 409

    def test_admin_list_and_get_doctor(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test admin listing doctors and getting a specific one by ID."""
        # 1. Create a doctor to ensure the list is not empty
        doctor_email = fake.email()
        create_payload = {
            "name": "Dr. Specific", "password": "password123", "specialty": "Neurology", 
            "email": doctor_email, "doctor_login_id": fake.unique.user_name()
        }
        create_response = authenticated_client_admin.post("/api/v1/doctors/", json=create_payload)
        assert create_response.status_code == 201
        created_doctor_id = create_response.json()["doctor_id"]

        # 2. List doctors
        list_response = authenticated_client_admin.get("/api/v1/doctors/")
        assert list_response.status_code == 200
        doctors = list_response.json()
        assert isinstance(doctors, list)
        assert any(d["doctor_id"] == created_doctor_id for d in doctors)

        # 3. Get the specific doctor by ID
        get_response = authenticated_client_admin.get(f"/api/v1/doctors/{created_doctor_id}")
        assert get_response.status_code == 200
        assert get_response.json()["email"] == doctor_email

    def test_admin_update_doctor(self, authenticated_client_admin: TestClient, mock_doctor_user: Doctor, db_session: Session):
        """Test admin successfully updating a doctor's details."""
        db_session.add(mock_doctor_user)
        db_session.commit()

        update_payload = {"name": "Dr. Updated Name", "specialty": "Oncology"}
        response = authenticated_client_admin.put(f"/api/v1/doctors/{mock_doctor_user.doctor_id}", json=update_payload)
        
        assert response.status_code == 200, response.text
        assert response.json()["name"] == "Dr. Updated Name"
        assert response.json()["specialty"] == "Oncology"

        # Verify in DB
        db_session.refresh(mock_doctor_user)
        assert mock_doctor_user.name == "Dr. Updated Name"
        assert mock_doctor_user.specialty == "Oncology"

    def test_admin_delete_doctor(self, authenticated_client_admin: TestClient, mock_doctor_user: Doctor, db_session: Session):
        """Test admin successfully deleting a doctor."""
        db_session.add(mock_doctor_user)
        db_session.commit()
        
        doctor_id = mock_doctor_user.doctor_id

        # Delete the doctor
        delete_response = authenticated_client_admin.delete(f"/api/v1/doctors/{doctor_id}")
        assert delete_response.status_code == 204

        # Verify doctor is deleted
        get_response = authenticated_client_admin.get(f"/api/v1/doctors/{doctor_id}")
        assert get_response.status_code == 404
