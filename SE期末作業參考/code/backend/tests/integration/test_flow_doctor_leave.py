import pytest
from starlette.testclient import TestClient
from starlette import status
from sqlalchemy.orm import Session
import uuid
from datetime import date, timedelta

from app.models.admin import Admin
from app.models.doctor import Doctor
from app.models.schedule import Schedule
from app.models.leave_request import LeaveRequest
from app.core.security import get_password_hash

# --- Fixtures ---

@pytest.fixture
def admin_auth_header(client: TestClient, db_session: Session):
    """Fixture for creating a system admin and getting an auth token."""
    username = f"leave_admin_{uuid.uuid4().hex[:4]}"
    password = "admin_password"
    admin = Admin(
        account_username=username,
        password_hash=get_password_hash(password),
        name="Leave Admin",
        email=f"{username}@example.com",
        is_system_admin=True,
    )
    db_session.add(admin)
    db_session.commit()

    response = client.post("/api/v1/auth/token", data={"username": username, "password": password})
    assert response.status_code == status.HTTP_200_OK, "Failed to log in as admin."
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

@pytest.fixture
def doctor_and_token(client: TestClient, db_session: Session):
    """Fixture for creating a doctor and getting an auth token."""
    login_id = f"leave_doc_{uuid.uuid4().hex[:4]}"
    password = "doc_password"
    doctor = Doctor(
        doctor_login_id=login_id,
        password_hash=get_password_hash(password),
        name="Dr. Leave",
        specialty="General",
        email=f"{login_id}@example.com"
    )
    db_session.add(doctor)
    db_session.commit()

    response = client.post("/api/v1/auth/token", data={"username": login_id, "password": password})
    assert response.status_code == status.HTTP_200_OK, "Failed to log in as doctor."
    token = response.json()['access_token']
    
    return {"doctor": doctor, "token": token}

# --- Test Scenario ---

def test_doctor_leave_request_workflow(
    client: TestClient, 
    db_session: Session, 
    admin_auth_header: dict, 
    doctor_and_token
):
    """
    Tests the full workflow for a doctor's leave request:
    1. Doctor submits a leave request for a schedule.
    2. Admin approves the request, schedule status changes, and leave request is deleted.
    3. Doctor submits another request for a different schedule.
    4. Admin rejects the second request, schedule status reverts, and leave request is deleted.
    """
    doctor = doctor_and_token["doctor"]
    doctor_headers = {"Authorization": f"Bearer {doctor_and_token['token']}"}

    # --- ARRANGE for Approval Test ---
    schedule_to_approve = Schedule(
        doctor_id=doctor.doctor_id,
        date=date.today() + timedelta(days=30),
        time_period="morning",
        status="available"
    )
    db_session.add(schedule_to_approve)
    db_session.commit()
    db_session.refresh(schedule_to_approve)

    # --- 1. Doctor Submits Leave Request for Approval ---
    leave_payload_approve = {
        "date": str(schedule_to_approve.date),
        "time_period": schedule_to_approve.time_period,
        "reason": "Personal emergency"
    }
    response = client.post("/api/v1/doctor-schedules/me/leave-requests", headers=doctor_headers, json=leave_payload_approve)
    assert response.status_code == status.HTTP_201_CREATED
    
    # Verify state before approval
    db_session.refresh(schedule_to_approve)
    assert schedule_to_approve.status == "leave_pending"
    assert db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == schedule_to_approve.schedule_id).one_or_none() is not None

    # --- 2. Admin Approves the Request ---
    approve_response = client.put(f"/api/v1/admin/leave-requests/{schedule_to_approve.schedule_id}/approve", headers=admin_auth_header)
    assert approve_response.status_code == status.HTTP_200_OK
    
    # Verify state after approval
    db_session.refresh(schedule_to_approve)
    assert schedule_to_approve.status == "leave_approved"
    assert db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == schedule_to_approve.schedule_id).one_or_none() is None

    # --- ARRANGE for Rejection Test ---
    schedule_to_reject = Schedule(
        doctor_id=doctor.doctor_id,
        date=date.today() + timedelta(days=31),
        time_period="afternoon",
        status="available"
    )
    db_session.add(schedule_to_reject)
    db_session.commit()
    db_session.refresh(schedule_to_reject)

    # --- 3. Doctor Submits Leave Request for Rejection ---
    leave_payload_reject = {
        "date": str(schedule_to_reject.date),
        "time_period": schedule_to_reject.time_period,
        "reason": "Conference"
    }
    response_reject = client.post("/api/v1/doctor-schedules/me/leave-requests", headers=doctor_headers, json=leave_payload_reject)
    assert response_reject.status_code == status.HTTP_201_CREATED

    # Verify state before rejection
    db_session.refresh(schedule_to_reject)
    assert schedule_to_reject.status == "leave_pending"
    assert db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == schedule_to_reject.schedule_id).one_or_none() is not None

    # --- 4. Admin Rejects the Second Request ---
    reject_response = client.put(f"/api/v1/admin/leave-requests/{schedule_to_reject.schedule_id}/reject", headers=admin_auth_header)
    assert reject_response.status_code == status.HTTP_200_OK
    
    # Verify state after rejection
    db_session.refresh(schedule_to_reject)
    assert schedule_to_reject.status == "available"
    assert db_session.query(LeaveRequest).filter(LeaveRequest.schedule_id == schedule_to_reject.schedule_id).one_or_none() is None