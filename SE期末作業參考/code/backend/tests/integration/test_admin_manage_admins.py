import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from faker import Faker
import uuid

from app.models.admin import Admin

fake = Faker()

# --- Test Cases for Admin Managing Other Admins ---

class TestAdminManageAdmins:
    """
    Integration tests for a system admin managing other admin accounts.
    Covers endpoints in `routers/admins.py` and logic in `crud/crud_admin.py`.
    """

    def test_system_admin_create_dept_admin_success(self, authenticated_client_admin: TestClient):
        """Test a system admin successfully creating a new department admin."""
        admin_email = fake.email()
        admin_username = fake.unique.user_name()
        
        payload = {
            "name": fake.name(),
            "password": "adminpassword",
            "department": "Pediatrics",
            "email": admin_email,
            "account_username": admin_username,
            "is_system_admin": False
        }
        response = authenticated_client_admin.post("/api/v1/admins/", json=payload)
        
        assert response.status_code == 201, response.text
        data = response.json()
        assert data["email"] == admin_email
        assert data["account_username"] == admin_username
        assert data["is_system_admin"] is False
        assert data["department"] == "Pediatrics"
        assert "admin_id" in data

    def test_admin_create_admin_duplicate_username(self, authenticated_client_admin: TestClient, mock_admin_user: Admin, db_session: Session):
        """Test creating an admin with an already existing username."""
        db_session.add(mock_admin_user)
        db_session.commit()

        payload = {
            "name": fake.name(),
            "password": "newpassword",
            "department": "General",
            "email": fake.email(),
            "account_username": mock_admin_user.account_username,  # Duplicate username
            "is_system_admin": False
        }
        response = authenticated_client_admin.post("/api/v1/admins/", json=payload)
        
        # This assumes the DB has a unique constraint on account_username.
        # The exception might be caught at the DB level, leading to a 500 or a specific handler.
        # Let's check for a conflict or bad request status.
        assert response.status_code in [409, 400]

    def test_system_admin_list_and_get_admins(self, authenticated_client_admin: TestClient, db_session: Session, mock_admin_user: Admin):
        """Test system admin listing admins and getting a specific one by ID."""
        # Add the current admin to the DB so they appear in the list
        db_session.add(mock_admin_user)
        db_session.commit()

        # 1. Create another admin to ensure the list has multiple items
        admin_username = fake.unique.user_name()
        create_payload = {
            "name": "Specific Admin", "password": "password123", "department": "HR",
            "email": fake.email(), "account_username": admin_username, "is_system_admin": False
        }
        create_response = authenticated_client_admin.post("/api/v1/admins/", json=create_payload)
        assert create_response.status_code == 201
        created_admin_id = create_response.json()["admin_id"]

        # 2. List admins
        list_response = authenticated_client_admin.get("/api/v1/admins/")
        assert list_response.status_code == 200
        admins = list_response.json()
        assert isinstance(admins, list)
        # The list should contain the current admin and the new one
        assert len(admins) >= 2
        assert any(a["admin_id"] == created_admin_id for a in admins)
        assert any(a["admin_id"] == str(mock_admin_user.admin_id) for a in admins)

        # 3. Get the specific admin by ID
        get_response = authenticated_client_admin.get(f"/api/v1/admins/{created_admin_id}")
        assert get_response.status_code == 200
        assert get_response.json()["account_username"] == admin_username

    def test_system_admin_update_admin(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test system admin successfully updating another admin's details."""
        # 1. Create a target admin
        target_admin_payload = {
            "name": "To Be Updated", "password": "password123", "department": "Finance",
            "email": fake.email(), "account_username": fake.unique.user_name(), "is_system_admin": False
        }
        create_response = authenticated_client_admin.post("/api/v1/admins/", json=target_admin_payload)
        assert create_response.status_code == 201
        target_admin_id = create_response.json()["admin_id"]
        
        # 2. Update the target admin
        update_payload = {"name": "Updated Admin Name", "department": "Accounting"}
        response = authenticated_client_admin.put(f"/api/v1/admins/{target_admin_id}", json=update_payload)
        
        assert response.status_code == 200, response.text
        assert response.json()["name"] == "Updated Admin Name"
        assert response.json()["department"] == "Accounting"

    def test_system_admin_delete_admin(self, authenticated_client_admin: TestClient, db_session: Session):
        """Test system admin successfully deleting another admin."""
        # 1. Create a target admin to delete
        target_admin_payload = {
            "name": "To Be Deleted", "password": "password123", "department": "Redundant",
            "email": fake.email(), "account_username": fake.unique.user_name(), "is_system_admin": False
        }
        create_response = authenticated_client_admin.post("/api/v1/admins/", json=target_admin_payload)
        assert create_response.status_code == 201
        target_admin_id = create_response.json()["admin_id"]

        # 2. Delete the admin
        delete_response = authenticated_client_admin.delete(f"/api/v1/admins/{target_admin_id}")
        assert delete_response.status_code == 204

        # 3. Verify admin is deleted
        get_response = authenticated_client_admin.get(f"/api/v1/admins/{target_admin_id}")
        assert get_response.status_code == 404

    def test_admin_cannot_delete_self(self, authenticated_client_admin: TestClient, mock_admin_user: Admin, db_session: Session):
        """Test that an admin cannot delete their own account."""
        # Add the admin to the DB so the endpoint can find it
        db_session.add(mock_admin_user)
        db_session.commit()
        
        current_admin_id = mock_admin_user.admin_id
        
        # Attempt to delete self
        response = authenticated_client_admin.delete(f"/api/v1/admins/{current_admin_id}")
        assert response.status_code == 403
