import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date

from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.admin import Admin
from app.models.medical_record import MedicalRecord
from app.core.security import get_password_hash

# --- Comprehensive Setup Fixture ---

@pytest.fixture(scope="function")
def setup_for_rbac_test(client: TestClient, db_session: Session):
    """
    A function-scoped fixture to set up all necessary users and a medical record for RBAC tests.
    """
    # Helper to create a user and get a token
    def create_user_and_get_token(user_type: str, login_id: str):
        password = "password"
        user_obj = None
        email = f"{login_id}@example.com"
        
        if user_type == "patient":
            user_obj = Patient(patient_id=str(uuid.uuid4()), card_number=login_id.upper(), name=login_id, password_hash=get_password_hash(password), dob=date(1990,1,1), phone="123", email=email, is_verified=True)
        elif user_type == "doctor":
            user_obj = Doctor(doctor_id=str(uuid.uuid4()), doctor_login_id=login_id, password_hash=get_password_hash(password), name=login_id, specialty="Testing", email=email)
        elif user_type == "admin":
            user_obj = Admin(admin_id=str(uuid.uuid4()), account_username=login_id, password_hash=get_password_hash(password), name=login_id, email=email, is_system_admin=True)
        
        db_session.add(user_obj)
        db_session.commit()
        
        username = login_id if user_type != "patient" else email
        response = client.post("/api/v1/auth/token", data={"username": username, "password": password})
        assert response.status_code == 200, f"Failed to log in {user_type}"
        token = response.json()["access_token"]
        
        return {"user": user_obj, "headers": {"Authorization": f"Bearer {token}"}}

    # Create all actors
    doctor_actor = create_user_and_get_token("doctor", f"rbac_doc_{uuid.uuid4().hex[:4]}")
    patient_a_actor = create_user_and_get_token("patient", f"patient_a_{uuid.uuid4().hex[:4]}")
    patient_b_actor = create_user_and_get_token("patient", f"patient_b_{uuid.uuid4().hex[:4]}")
    admin_actor = create_user_and_get_token("admin", f"rbac_admin_{uuid.uuid4().hex[:4]}")

    # Doctor creates a medical record for Patient A
    record_payload = {
        "patient_id": str(patient_a_actor["user"].patient_id),
        "summary": "Initial diagnosis for RBAC test.",
        "prescription": "Standard tests",
    }
    response = client.post("/api/v1/medical-records/", headers=doctor_actor["headers"], json=record_payload)
    assert response.status_code == status.HTTP_201_CREATED
    record_a_id = response.json()["record_id"]
    
    # The fixture yields all necessary data for the tests
    yield {
        "record_a_id": record_a_id,
        "patient_a": patient_a_actor,
        "patient_b": patient_b_actor,
        "doctor": doctor_actor,
        "admin": admin_actor
    }

    # Teardown will happen automatically due to the function-scoped db_session fixture's rollback
    # No manual deletion needed


# --- Test Scenarios ---

def test_patient_cannot_read_other_patient_record(client: TestClient, setup_for_rbac_test):
    """
    Horizontal Escalation Test: Patient B must not be able to read Patient A's record.
    """
    record_id = setup_for_rbac_test["record_a_id"]
    patient_b_headers = setup_for_rbac_test["patient_b"]["headers"]

    response = client.get(f"/api/v1/medical-records/{record_id}", headers=patient_b_headers)

    # A 403 (Forbidden) is the expected response as the user is authenticated but not authorized.
    assert response.status_code == status.HTTP_403_FORBIDDEN

def test_patient_cannot_update_own_record(client: TestClient, setup_for_rbac_test):
    """
    Vertical Escalation Test: A patient must not be able to modify their own medical record.
    """
    record_id = setup_for_rbac_test["record_a_id"]
    patient_a_headers = setup_for_rbac_test["patient_a"]["headers"]
    update_payload = {"summary": "Patient trying to tamper with data."}

    response = client.put(f"/api/v1/medical-records/{record_id}", headers=patient_a_headers, json=update_payload)
    
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert "Only the doctor who created the record can update it" in response.json()["detail"]

def test_admin_cannot_update_record(client: TestClient, setup_for_rbac_test):
    """
    Vertical Escalation Test: An admin must not be able to modify a clinical medical record.
    """
    record_id = setup_for_rbac_test["record_a_id"]
    admin_headers = setup_for_rbac_test["admin"]["headers"]
    update_payload = {"summary": "Admin trying to tamper with data."}

    response = client.put(f"/api/v1/medical-records/{record_id}", headers=admin_headers, json=update_payload)
    
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert "Only the doctor who created the record can update it" in response.json()["detail"]

def test_unauthenticated_user_cannot_read_record(client: TestClient, setup_for_rbac_test):
    """
    Unauthorized Access Test: An unauthenticated user must not be able to read any record.
    """
    record_id = setup_for_rbac_test["record_a_id"]

    response = client.get(f"/api/v1/medical-records/{record_id}") # No headers
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED