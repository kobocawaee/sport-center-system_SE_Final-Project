import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from faker import Faker
import uuid

from app.models.patient import Patient

fake = Faker()

# --- Test Cases for Admin Managing Patients ---

class TestAdminManagePatients:
    """
    Integration tests for an admin managing patient accounts.
    Covers endpoints in `routers/patients.py` and logic in `crud/crud_patient.py`.
    """

    def test_admin_create_patient_success(self, authenticated_client_admin: TestClient):
        """Test admin successfully creating a new patient."""
        patient_email = fake.email()
        patient_card_number = fake.unique.ssn().replace("-", "")
        
        payload = {
            "name": fake.name(),
            "password": "password123",
            "dob": "1995-05-10",
            "phone": "0912345678",
            "email": patient_email,
            "card_number": patient_card_number
        }
        response = authenticated_client_admin.post("/api/v1/patients/", json=payload)
        
        assert response.status_code == 201, response.text
        data = response.json()
        assert data["email"] == patient_email
        assert data["name"] == payload["name"]
        assert "patient_id" in data

    def test_admin_create_patient_duplicate_email(self, authenticated_client_admin: TestClient, mock_patient_user: Patient, db_session: Session):
        """Test admin creating a patient with an already existing email."""
        db_session.add(mock_patient_user)
        db_session.commit()

        payload = {
            "name": fake.name(),
            "password": "password123",
            "dob": "1995-05-10",
            "phone": "0912345678",
            "email": mock_patient_user.email,  # Duplicate email
            "card_number": fake.unique.ssn().replace("-", "")
        }
        response = authenticated_client_admin.post("/api/v1/patients/", json=payload)
        
        assert response.status_code == 409 # The router now correctly returns a 409

    def test_admin_list_and_get_patient(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test admin listing patients and getting a specific one by ID."""
        # 1. Create a patient to ensure the list is not empty
        patient_email = fake.email()
        create_payload = {
            "name": "Specific Patient", "password": "password123", "dob": "2000-01-01", 
            "phone": "0988777666", "email": patient_email, "card_number": fake.unique.ssn()
        }
        create_response = authenticated_client_admin.post("/api/v1/patients/", json=create_payload)
        assert create_response.status_code == 201
        created_patient_id = create_response.json()["patient_id"]

        # 2. List patients
        list_response = authenticated_client_admin.get("/api/v1/patients/")
        assert list_response.status_code == 200
        patients = list_response.json()
        assert isinstance(patients, list)
        assert any(p["patient_id"] == created_patient_id for p in patients)

        # 3. Get the specific patient by ID
        get_response = authenticated_client_admin.get(f"/api/v1/patients/{created_patient_id}")
        assert get_response.status_code == 200
        assert get_response.json()["email"] == patient_email

    def test_admin_get_nonexistent_patient(self, authenticated_client_admin: TestClient):
        """Test getting a non-existent patient results in 404."""
        non_existent_id = uuid.uuid4()
        response = authenticated_client_admin.get(f"/api/v1/patients/{non_existent_id}")
        assert response.status_code == 404

    def test_admin_update_patient(self, authenticated_client_admin: TestClient, mock_patient_user: Patient, db_session: Session):
        """Test admin successfully updating a patient's details."""
        db_session.add(mock_patient_user)
        db_session.commit()

        update_payload = {"name": "Updated Patient Name"}
        response = authenticated_client_admin.put(f"/api/v1/patients/{mock_patient_user.patient_id}", json=update_payload)
        
        assert response.status_code == 200, response.text
        assert response.json()["name"] == "Updated Patient Name"
        assert response.json()["email"] == mock_patient_user.email # Ensure other fields are unchanged

        # Verify in DB
        db_session.refresh(mock_patient_user)
        assert mock_patient_user.name == "Updated Patient Name"

    def test_admin_delete_patient(self, authenticated_client_admin: TestClient, mock_patient_user: Patient, db_session: Session):
        """Test admin successfully deleting a patient."""
        db_session.add(mock_patient_user)
        db_session.commit()
        
        patient_id = mock_patient_user.patient_id

        # Delete the patient
        delete_response = authenticated_client_admin.delete(f"/api/v1/patients/{patient_id}")
        assert delete_response.status_code == 204

        # Verify patient is deleted
        get_response = authenticated_client_admin.get(f"/api/v1/patients/{patient_id}")
        assert get_response.status_code == 404
