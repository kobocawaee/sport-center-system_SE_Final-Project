import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
import uuid
from app.models.patient import Patient # Import Patient model for db add

# --- Test Cases for User Profile Management ---

class TestUserProfile:
    """
    Integration tests for user profile management (reading and updating own profile).
    Covers endpoints in `user_profile.py` and logic in `crud_profile.py`.
    """

    # --- Test Reading Own Profile ---

    def test_patient_read_own_profile(self, authenticated_client_patient: TestClient, mock_patient_user):
        """Test a logged-in patient can read their own profile."""
        response = authenticated_client_patient.get("/api/v1/profile/me")
        
        assert response.status_code == 200
        profile_data = response.json()
        assert profile_data["email"] == mock_patient_user.email
        assert profile_data["name"] == mock_patient_user.name
        assert profile_data["role"] == "patient"

    def test_doctor_read_own_profile(self, authenticated_client_doctor: TestClient, mock_doctor_user):
        """Test a logged-in doctor can read their own profile."""
        response = authenticated_client_doctor.get("/api/v1/profile/me")
        
        assert response.status_code == 200
        profile_data = response.json()
        assert profile_data["email"] == mock_doctor_user.email
        assert profile_data["specialty"] == mock_doctor_user.specialty
        assert profile_data["role"] == "doctor"

    def test_admin_read_own_profile(self, authenticated_client_admin: TestClient, mock_admin_user):
        """Test a logged-in admin can read their own profile."""
        response = authenticated_client_admin.get("/api/v1/profile/me")
        
        assert response.status_code == 200
        profile_data = response.json()
        assert profile_data["email"] == mock_admin_user.email
        assert profile_data["account_username"] == mock_admin_user.account_username
        assert profile_data["role"] == "admin"

    def test_unauthenticated_read_profile_fails(self, client: TestClient):
        """Test that an unauthenticated user cannot access the profile endpoint."""
        response = client.get("/api/v1/profile/me")
        assert response.status_code == 401 # Expect Unauthorized

    # --- Test Updating Own Profile ---

    def test_patient_update_own_profile_success(self, authenticated_client_patient: TestClient, db_session: Session, mock_patient_user):
        """Test a patient successfully updates their own profile (e.g., phone number)."""
        db_session.add(mock_patient_user)
        db_session.commit()
        
        update_payload = {"phone": "0987654321"}
        response = authenticated_client_patient.put("/api/v1/profile/me", json=update_payload)
        
        assert response.status_code == 200
        updated_data = response.json()
        assert updated_data["phone"] == "0987654321"

        # Verify in DB
        db_session.refresh(mock_patient_user)
        assert mock_patient_user.phone == "0987654321"


    def test_doctor_update_own_profile_success(self, authenticated_client_doctor: TestClient, db_session: Session, mock_doctor_user):
        """Test a doctor successfully updates their own profile (e.g., email)."""
        db_session.add(mock_doctor_user)
        db_session.commit()
        
        new_email = f"new_doc_{uuid.uuid4().hex[:6]}@example.com"
        update_payload = {"email": new_email}
        response = authenticated_client_doctor.put("/api/v1/profile/me", json=update_payload)
        
        assert response.status_code == 200
        assert response.json()["email"] == new_email

        # Verify in DB
        db_session.refresh(mock_doctor_user)
        assert mock_doctor_user.email == new_email


    def test_admin_update_own_profile_success(self, authenticated_client_admin: TestClient, db_session: Session, mock_admin_user):
        """Test an admin successfully updates their own profile (e.g., name)."""
        db_session.add(mock_admin_user)
        db_session.commit()

        update_payload = {"name": "Super Admin"}
        response = authenticated_client_admin.put("/api/v1/profile/me", json=update_payload)
        
        assert response.status_code == 200
        assert response.json()["name"] == "Super Admin"

        db_session.refresh(mock_admin_user)
        assert mock_admin_user.name == "Super Admin"

    # --- Test Edge Cases for Updates ---

    def test_patient_update_profile_invalid_phone(self, authenticated_client_patient: TestClient, db_session: Session, mock_patient_user):
        """Test updating with an invalid phone number format fails validation."""
        db_session.add(mock_patient_user)
        db_session.commit()
        
        update_payload = {"phone": "invalid-phone-number"}
        response = authenticated_client_patient.put("/api/v1/profile/me", json=update_payload)
        
        assert response.status_code == 400 # The router explicitly raises 400 for validation errors

    def test_doctor_update_profile_duplicate_email(self, authenticated_client_doctor: TestClient, db_session: Session, mock_doctor_user, mock_patient_user):
        """Test updating a doctor's email to one that already exists fails."""
        # Add both users to the DB
        db_session.add(mock_patient_user)
        db_session.add(mock_doctor_user)
        db_session.commit()

        update_payload = {"email": mock_patient_user.email} # Try to use the patient's email
        response = authenticated_client_doctor.put("/api/v1/profile/me", json=update_payload)
        
        assert response.status_code == 409 # Expect Conflict

    def test_update_profile_with_empty_payload(self, authenticated_client_patient: TestClient, db_session: Session, mock_patient_user):
        """Test that sending an empty payload does not cause an error."""
        db_session.add(mock_patient_user)
        db_session.commit()

        response = authenticated_client_patient.put("/api/v1/profile/me", json={})
        
        assert response.status_code == 200
        # Check that the name is unchanged
        assert response.json()["name"] == mock_patient_user.name