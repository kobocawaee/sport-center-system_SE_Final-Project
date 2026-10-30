import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import asyncio

# Load .env.test BEFORE importing app or any app modules
env_test_path = Path(__file__).parent.parent / ".env.test"
if env_test_path.exists():
    load_dotenv(env_test_path, override=True)
else:
    # Fallback: ensure we're using SQLite for tests
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"

# Configure event loop policy for testing (important for async tests)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.base import Base
from app.db.session import get_db

from app.main import app
from app.api.dependencies import get_current_user, get_current_active_doctor, get_current_active_admin, oauth2_scheme
from app.models.admin import Admin
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.utils.email_sender import email_sender


def pytest_configure(config):
    """Configure pytest with proper event loop handling"""
    # Clear any existing event loops before tests start
    try:
        loop = asyncio.get_event_loop()
        if loop and not loop.is_closed():
            loop.close()
    except RuntimeError:
        pass
    asyncio.set_event_loop(None)
    # Store in config that we haven't run e2e tests yet
    config.has_run_e2e = False


def pytest_collection_modifyitems(config, items):
    """Reorder tests so e2e tests run last to avoid event loop contamination"""
    e2e_tests = []
    regular_tests = []
    
    for item in items:
        if "e2e" in str(item.fspath):
            e2e_tests.append(item)
        else:
            regular_tests.append(item)
    
    # Clear items and add regular tests first, then e2e tests
    items.clear()
    items.extend(regular_tests)
    items.extend(e2e_tests)
from unittest.mock import MagicMock, patch
from uuid import uuid4
import uuid
from datetime import datetime, date
from starlette.testclient import TestClient
from fastapi import HTTPException, status
import sqlite3

def adapt_uuid_to_str(uuid_obj):
    return str(uuid_obj)

sqlite3.register_adapter(uuid.UUID, adapt_uuid_to_str)

# Mock email_sender globally for all tests
@pytest.fixture(scope="session", autouse=True)
def mock_email_sender():
    """Mock the email sender to prevent SMTP connection attempts during tests."""
    email_sender.send_verification_email = MagicMock()
    email_sender.send_password_reset_email = MagicMock()
    email_sender._send_email = MagicMock()
    yield
    # Cleanup is not strictly necessary for mocks, but good practice

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()

@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db_for_test():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db_for_test
    with TestClient(app) as c:
        yield c
    del app.dependency_overrides[get_db]


@pytest.fixture
def mock_admin_user():
    return Admin(
        admin_id=str(uuid4()),
        name="Test Admin",
        email="admin@test.com",
        account_username="testadmin",
        password_hash="hashed_password",
        is_system_admin=True,
        department="System",
        created_at=datetime.now()  # Add missing field
    )

@pytest.fixture
def mock_doctor_user():
    return Doctor(
        doctor_id=str(uuid4()),
        doctor_login_id="testdoc001",
        password_hash="hashed_password",
        name="Dr. Test Doctor",
        specialty="Cardiology",
        email="doctor@test.com",
        created_at=datetime.now()  # Add missing field
    )

@pytest.fixture
def mock_patient_user():
    return Patient(
        patient_id=str(uuid4()),
        name="Test Patient",
        password_hash="hashed_password",
        dob=date(1990, 1, 1),
        phone="0912345678",
        email="patient@test.com",
        card_number="CARD123456",
        is_verified=True,          # Add missing field
        created_at=datetime.now()  # Add missing field
    )

@pytest.fixture(scope="function")
def authenticated_client_doctor(db_session, mock_doctor_user):
    print("\n--- Inside authenticated_client_doctor fixture ---")
    def override_get_db_for_test():
        print("--- Called override_get_db_for_test ---")
        yield db_session
    
    def override_get_current_active_doctor():
        print(f"--- Called override_get_current_active_doctor, returning: {mock_doctor_user.name} ---")
        return mock_doctor_user

    def override_get_current_user():
        user_dict = {"user_id": str(mock_doctor_user.doctor_id), "user_obj": mock_doctor_user, "role": "doctor"}
        print(f"--- Called override_get_current_user, returning: {user_dict} ---")
        return user_dict

    app.dependency_overrides[get_db] = override_get_db_for_test

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[oauth2_scheme] = lambda: "dummy-token" # Provide a dummy token for oauth2_scheme to pass
    print(f"--- app.dependency_overrides set: {app.dependency_overrides.keys()} ---")

    with TestClient(app) as c:
        yield c
    
    print("--- Cleaning up authenticated_client_doctor overrides ---")
    app.dependency_overrides.pop(get_db, None)

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(oauth2_scheme, None)


@pytest.fixture(scope="function")
def authenticated_client_doctor_with_user(db_session):
    from app.schemas.doctor import DoctorCreate
    from app.crud import crud_doctor

    doctor_in = DoctorCreate(
        name="Dr. Test User",
        email=f"dr.test.user.{uuid.uuid4().hex[:6]}@example.com",
        password="testpassword",
        specialty="General",
        doctor_login_id=f"dr_test_user_{uuid.uuid4().hex[:4]}"
    )
    user = crud_doctor.create_doctor(db=db_session, doctor_in=doctor_in)

    def override_get_current_user():
        return {"user_id": str(user.doctor_id), "role": "doctor", "user_obj": user}

    app.dependency_overrides[get_current_user] = override_get_current_user
    
    with TestClient(app) as client:
        yield {"client": client, "user_obj": user}
    
    del app.dependency_overrides[get_current_user]

@pytest.fixture(scope="function")
def authenticated_client_admin(db_session, mock_admin_user):
    print("\n--- Inside authenticated_client_admin fixture ---")
    def override_get_db_for_test():
        print("--- Called override_get_db_for_test (admin) ---")
        yield db_session

    def override_get_current_active_admin():
        print(f"--- Called override_get_current_active_admin, returning: {mock_admin_user.name} ---")
        return mock_admin_user

    def override_get_current_user():
        user_dict = {"user_id": str(mock_admin_user.admin_id), "user_obj": mock_admin_user, "role": "admin"}
        print(f"--- Called override_get_current_user (admin), returning: {user_dict} ---")
        return user_dict
    
    app.dependency_overrides[get_db] = override_get_db_for_test

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[oauth2_scheme] = lambda: "dummy-admin-token"
    print(f"--- app.dependency_overrides set (admin): {app.dependency_overrides.keys()} ---")
    
    with TestClient(app) as c:
        yield c
    
    print("--- Cleaning up authenticated_client_admin overrides ---")
    app.dependency_overrides.pop(get_db, None)

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(oauth2_scheme, None)

@pytest.fixture(scope="function")
def authenticated_client_patient(db_session, mock_patient_user):
    print("\n--- Inside authenticated_client_patient fixture ---")
    def override_get_db_for_test():
        print("--- Called override_get_db_for_test (patient) ---")
        yield db_session

    def override_get_current_user():
        user_dict = {"user_id": mock_patient_user.patient_id, "user_obj": mock_patient_user, "role": "patient"}
        print(f"--- Called override_get_current_user (patient), returning: {user_dict} ---")
        return user_dict
    
    app.dependency_overrides[get_db] = override_get_db_for_test
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[oauth2_scheme] = lambda: "dummy-patient-token"
    print(f"--- app.dependency_overrides set (patient): {app.dependency_overrides.keys()} ---")
    
    with TestClient(app) as c:
        yield c
    
    print("--- Cleaning up authenticated_client_patient overrides ---")
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(oauth2_scheme, None)

@pytest.fixture(scope="function")
def authenticated_client_unauthorized(db_session):
    print("\n--- Inside authenticated_client_unauthorized fixture ---")
    def override_get_db_for_test():
        print("--- Called override_get_db_for_test (unauthorized) ---")
        yield db_session

    def override_get_current_user_unauthorized():
        print("--- Called override_get_current_user_unauthorized ---")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    app.dependency_overrides[get_db] = override_get_db_for_test
    app.dependency_overrides[get_current_user] = override_get_current_user_unauthorized
    app.dependency_overrides[oauth2_scheme] = lambda: ""
    print(f"--- app.dependency_overrides set (unauthorized): {app.dependency_overrides.keys()} ---")
    
    with TestClient(app) as c:
        yield c
    
    print("--- Cleaning up authenticated_client_unauthorized overrides ---")
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(oauth2_scheme, None)


def pytest_runtest_setup(item):
    """Manage event loop for tests to prevent conflicts with pytest-asyncio"""
    # After e2e tests, reset event loop before running other tests
    is_e2e = "e2e" in str(item.fspath)
    
    if not is_e2e:
        # For non-e2e tests (especially after e2e), ensure clean event loop
        # This is critical: if previous tests were e2e, they left a loop
        try:
            try:
                loop = asyncio.get_running_loop()
                # A loop is running - check if it's the old one
                # We need to force pytest-asyncio to create new one
            except RuntimeError:
                # No running loop - good, close any existing
                try:
                    loop = asyncio.get_event_loop()
                    if loop and not loop.is_closed():
                        loop.close()
                except RuntimeError:
                    pass
            # Always reset to None before non-e2e tests
            # This forces pytest-asyncio plugin to create fresh loop
            asyncio.set_event_loop(None)
        except Exception:
            pass


def pytest_runtest_teardown(item):
    """Clean up event loop after tests"""
    is_e2e = "e2e" in str(item.fspath)
    if is_e2e:
        # After e2e test, aggressively close any event loop
        try:
            try:
                loop = asyncio.get_running_loop()
                # Loop is running - don't close
            except RuntimeError:
                # No running loop - safe to close
                try:
                    loop = asyncio.get_event_loop()
                    if loop and not loop.is_closed():
                        try:
                            # Cancel pending tasks
                            pending = asyncio.all_tasks(loop)
                            for task in pending:
                                task.cancel()
                        except Exception:
                            pass
                        loop.close()
                except RuntimeError:
                    pass
            # Reset to None
            asyncio.set_event_loop(None)
        except Exception:
            pass
