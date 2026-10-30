import pytest
import uuid
from sqlalchemy.orm import Session
from datetime import datetime

from app.crud import crud_admin
from app.schemas.admin import AdminCreate, AdminUpdate
from app.models.admin import Admin
from app.core import security # To hash passwords for comparison

# --- Test Data Generation ---
def generate_admin_create_data(
    name_suffix: str = "",
    email_suffix: str = "",
    username_suffix: str = "",
    department: str = "General",
    is_system_admin_flag: bool = False # Change parameter name
) -> AdminCreate:
    unique_id = uuid.uuid4().hex[:8]
    return AdminCreate(
        name=f"Test Admin {name_suffix}{unique_id}",
        email=f"test.admin.{email_suffix}{unique_id}@example.com",
        account_username=f"admin_user_{username_suffix}{unique_id}",
        password="testpassword",
        department=department,
        is_system_admin=is_system_admin_flag # Use the correct field name
    )

# --- Tests for crud_admin ---

def test_create_admin(db_session: Session):
    admin_in = generate_admin_create_data()
    admin = crud_admin.create_admin(db_session, admin_in=admin_in)

    assert admin.admin_id is not None
    assert admin.name == admin_in.name
    assert admin.email == admin_in.email
    assert admin.account_username == admin_in.account_username
    assert security.verify_password(admin_in.password, admin.password_hash)
    assert admin.is_system_account is False
    assert admin.is_system_admin is False
    assert admin.department == admin_in.department
    assert isinstance(admin.created_at, datetime)

    retrieved_admin = db_session.query(Admin).filter(Admin.admin_id == str(admin.admin_id)).first()
    assert retrieved_admin is not None
    assert retrieved_admin.account_username == admin_in.account_username

def test_get_admin_by_id(db_session: Session):
    admin_in = generate_admin_create_data()
    created_admin = crud_admin.create_admin(db_session, admin_in=admin_in)

    fetched_admin = crud_admin.get_admin_by_id(db_session, admin_id=created_admin.admin_id)
    assert fetched_admin is not None
    assert str(fetched_admin.admin_id) == str(created_admin.admin_id)
    assert fetched_admin.account_username == created_admin.account_username

    non_existent_admin = crud_admin.get_admin_by_id(db_session, admin_id=str(uuid.uuid4()))
    assert non_existent_admin is None

def test_get_admin_by_username(db_session: Session):
    admin_in = generate_admin_create_data()
    created_admin = crud_admin.create_admin(db_session, admin_in=admin_in)

    fetched_admin = crud_admin.get_admin_by_username(db_session, username=created_admin.account_username)
    assert fetched_admin is not None
    assert str(fetched_admin.admin_id) == str(created_admin.admin_id)
    assert fetched_admin.account_username == created_admin.account_username

    non_existent_admin = crud_admin.get_admin_by_username(db_session, username="non_existent_user")
    assert non_existent_admin is None

def test_list_admins(db_session: Session):
    admin1 = crud_admin.create_admin(db_session, admin_in=generate_admin_create_data(name_suffix="1", department="Cardiology"))
    admin2 = crud_admin.create_admin(db_session, admin_in=generate_admin_create_data(name_suffix="2", department="Pediatrics"))
    admin3 = crud_admin.create_admin(db_session, admin_in=generate_admin_create_data(name_suffix="3", department="Cardiology", is_system_admin_flag=True))

    all_admins = crud_admin.list_admins(db_session)
    assert len(all_admins) >= 3

    cardiology_admins = crud_admin.list_admins(db_session, department="Cardiology")
    assert len(cardiology_admins) >= 2
    assert all(admin.department == "Cardiology" for admin in cardiology_admins)

    system_admins = crud_admin.list_admins(db_session, is_system_admin=True)
    assert len(system_admins) >= 1
    assert str(system_admins[0].admin_id) == str(admin3.admin_id)

    cardiology_system_admins = crud_admin.list_admins(db_session, department="Cardiology", is_system_admin=True)
    assert len(cardiology_system_admins) == 1
    assert str(cardiology_system_admins[0].admin_id) == str(admin3.admin_id)

    limited_admins = crud_admin.list_admins(db_session, skip=1, limit=1)
    assert len(limited_admins) == 1

def test_update_admin(db_session: Session):
    admin_in = generate_admin_create_data()
    created_admin = crud_admin.create_admin(db_session, admin_in=admin_in)

    update_data = AdminUpdate(
        name="Updated Admin Name",
        email="updated.admin@example.com",
        department="Neurology",
        password="new_password"
    )
    updated_admin = crud_admin.update_admin(db_session, admin_id=created_admin.admin_id, admin_in=update_data)

    assert updated_admin is not None
    assert str(updated_admin.admin_id) == str(created_admin.admin_id)
    assert updated_admin.name == update_data.name
    assert updated_admin.email == update_data.email
    assert updated_admin.department == update_data.department
    assert security.verify_password(update_data.password, updated_admin.password_hash)

    retrieved_admin = crud_admin.get_admin_by_id(db_session, admin_id=created_admin.admin_id)
    assert retrieved_admin.name == update_data.name
    assert retrieved_admin.email == update_data.email
    assert retrieved_admin.department == update_data.department
    assert security.verify_password(update_data.password, retrieved_admin.password_hash)

    non_existent_update = crud_admin.update_admin(db_session, admin_id=str(uuid.uuid4()), admin_in=update_data)
    assert non_existent_update is None

def test_delete_admin(db_session: Session):
    admin_in = generate_admin_create_data()
    created_admin = crud_admin.create_admin(db_session, admin_in=admin_in)

    deleted_admin = crud_admin.delete_admin(db_session, admin_id=created_admin.admin_id)
    assert deleted_admin is not None
    assert str(deleted_admin.admin_id) == str(created_admin.admin_id)

    retrieved_admin = crud_admin.get_admin_by_id(db_session, admin_id=created_admin.admin_id)
    assert retrieved_admin is None

    non_existent_delete = crud_admin.delete_admin(db_session, admin_id=str(uuid.uuid4()))
    assert non_existent_delete is None
