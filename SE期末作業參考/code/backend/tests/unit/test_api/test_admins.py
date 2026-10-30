import pytest
from unittest.mock import patch, ANY
from uuid import uuid4
from datetime import datetime

from app.main import app
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin
from app.crud import crud_admin # Import crud_admin for testing update/delete methods

# --- Test Setup ---
@pytest.fixture
def mock_admin_user_system():
    return Admin(admin_id=uuid4(), name="System Admin", email="sys@admin.com", account_username="sysadmin", password_hash="hash", is_system_admin=True, department="IT")

@pytest.fixture
def mock_admin_user_dept():
    return Admin(admin_id=uuid4(), name="Dept Admin", email="dept@admin.com", account_username="deptadmin", password_hash="hash", is_system_admin=False, department="Cardiology")

# --- Test Suite ---

@patch('app.api.routers.admins.crud_admin.create_admin')
def test_create_admin_success(mock_create_admin, client, mock_admin_user_system):
    """Test successful creation of an admin by a system admin."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    admin_payload = {"account_username": "newadmin", "password": "newpassword", "name": "New Admin", "email": "new@admin.com", "department": "Surgery"}
    
    mock_return_admin = Admin(
        admin_id=uuid4(),
        account_username=admin_payload["account_username"],
        name=admin_payload["name"],
        email=admin_payload["email"],
        department=admin_payload["department"],
        password_hash="a-hashed-password",
        is_system_admin=False,
        created_at=datetime.now()
    )
    mock_create_admin.return_value = mock_return_admin

    response = client.post("/api/v1/admins/", json=admin_payload)

    assert response.status_code == 201
    assert response.json()["account_username"] == "newadmin"
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.create_admin')
def test_create_admin_dept_admin_forbidden_other_department(mock_create_admin, client, mock_admin_user_dept):
    """Test that a department admin cannot create an admin for another department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    admin_payload = {"account_username": "newadmin", "password": "newpassword", "name": "New Admin", "email": "new@admin.com", "department": "Surgery"}

    response = client.post("/api/v1/admins/", json=admin_payload)

    assert response.status_code == 403
    assert "您只能建立您所在科別" in response.json()["detail"]
    mock_create_admin.assert_not_called()
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.create_admin')
def test_create_admin_dept_admin_create_system_admin_forbidden(mock_create_admin, client, mock_admin_user_dept):
    """Test that a department admin cannot create a system admin."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    admin_payload = {"account_username": "sysadmin_new", "password": "newpassword", "name": "New Sys Admin", "email": "sysadmin_new@admin.com", "department": "Cardiology", "is_system_admin": True}

    response = client.post("/api/v1/admins/", json=admin_payload)

    assert response.status_code == 403
    assert "不能建立系統管理員帳號" in response.json()["detail"]
    mock_create_admin.assert_not_called()
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.list_admins')
def test_list_admins_as_system_admin(mock_list_admins, client, mock_admin_user_system):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    mock_list_admins.return_value = [
        Admin(admin_id=uuid4(), account_username="test1", name="Test1", email="test1@test.com", is_system_admin=False, department="Dept1", created_at=datetime.now())
    ]

    response = client.get("/api/v1/admins/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]['account_username'] == "test1"
    mock_list_admins.assert_called_once_with(db=ANY, skip=0, limit=100)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.list_admins')
def test_list_admins_as_dept_admin_no_results(mock_list_admins, client, mock_admin_user_dept):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    mock_list_admins.return_value = []

    response = client.get("/api/v1/admins/")

    assert response.status_code == 200
    assert len(response.json()) == 0
    mock_list_admins.assert_called_once_with(db=ANY, department="Cardiology", is_system_admin=False, skip=0, limit=100)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.list_admins')
def test_list_admins_as_dept_admin_with_results(mock_list_admins, client, mock_admin_user_dept):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    mock_list_admins.return_value = [
        Admin(admin_id=uuid4(), account_username="deptadmin2", name="Dept Admin 2", email="dept2@test.com", is_system_admin=False, department="Cardiology", created_at=datetime.now())
    ]

    response = client.get("/api/v1/admins/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]['account_username'] == "deptadmin2"
    mock_list_admins.assert_called_once_with(db=ANY, department="Cardiology", is_system_admin=False, skip=0, limit=100)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_get_admin_success_system_admin_accesses_general(mock_get_admin, client, mock_admin_user_system):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="generaladmin", name="General Admin", email="general@test.com", is_system_admin=False, department="Surgery", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin

    response = client.get(f"/api/v1/admins/{target_admin_id}")

    assert response.status_code == 200
    assert response.json()["account_username"] == "generaladmin"
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_get_admin_success_dept_admin_accesses_own_dept_admin(mock_get_admin, client, mock_admin_user_dept):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="cardioadmin", name="Cardio Admin", email="cardio@test.com", is_system_admin=False, department="Cardiology", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin

    response = client.get(f"/api/v1/admins/{target_admin_id}")

    assert response.status_code == 200
    assert response.json()["account_username"] == "cardioadmin"
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_get_admin_forbidden_dept_admin_accesses_system_admin(mock_get_admin, client, mock_admin_user_dept):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="sysadmin", name="Sys Admin", email="sys@test.com", is_system_admin=True, department="IT", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin

    response = client.get(f"/api/v1/admins/{target_admin_id}")

    assert response.status_code == 403
    assert "一般管理員不能存取系統管理員帳號" in response.json()["detail"]
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_get_admin_forbidden_dept_admin_accesses_other_dept_admin(mock_get_admin, client, mock_admin_user_dept):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="surgeryadmin", name="Surgery Admin", email="surgery@test.com", is_system_admin=False, department="Surgery", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin

    response = client.get(f"/api/v1/admins/{target_admin_id}")

    assert response.status_code == 403
    assert "只能存取您所在科別的管理員帳號" in response.json()["detail"]
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_get_admin_not_found(mock_get_admin, client, mock_admin_user_system):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    mock_get_admin.return_value = None
    response = client.get(f"/api/v1/admins/{uuid4()}")
    assert response.status_code == 404
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=ANY)
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admins.crud_admin.update_admin')
@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_update_admin_success_system_admin(mock_get_admin, mock_update_admin, client, mock_admin_user_system):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="targetadmin", name="Target Admin", email="target@test.com", is_system_admin=False, department="IT", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin
    mock_updated_admin_obj = Admin(admin_id=target_admin_id, account_username="targetadmin", name="Updated Admin Name", email="target@test.com", is_system_admin=False, department="IT", created_at=datetime.now())
    mock_update_admin.return_value = mock_updated_admin_obj # Simulate successful update

    update_payload = {"name": "Updated Admin Name"}
    response = client.put(f"/api/v1/admins/{target_admin_id}", json=update_payload)

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Admin Name"
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    mock_update_admin.assert_called_once()
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.update_admin')
@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_update_admin_forbidden_dept_admin_promote_to_system_admin(mock_get_admin, mock_update_admin, client, mock_admin_user_dept):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="targetadmin", name="Target Admin", email="target@test.com", is_system_admin=False, department="Cardiology", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin

    update_payload = {"name": "Updated Name", "email": "updated@test.com", "department": "Cardiology", "is_system_admin": True}
    response = client.put(f"/api/v1/admins/{target_admin_id}", json=update_payload)

    assert response.status_code == 403
    assert "不能將其他使用者設為系統管理員" in response.json()["detail"]
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    mock_update_admin.assert_not_called()
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.update_admin')
@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_update_admin_crud_fails_not_found(mock_get_admin, mock_update_admin, client, mock_admin_user_system):
    """Test that if crud_admin.update_admin returns None, a 404 is returned."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    target_admin_id = uuid4()
    mock_target_admin = Admin(admin_id=target_admin_id, account_username="targetadmin", name="Target Admin", email="target@test.com", is_system_admin=False, department="IT", created_at=datetime.now())
    mock_get_admin.return_value = mock_target_admin # Admin found by _get_and_verify_admin_access
    mock_update_admin.return_value = None # CRUD update fails

    update_payload = {"name": "Updated Name"}
    response = client.put(f"/api/v1/admins/{target_admin_id}", json=update_payload)

    assert response.status_code == 404
    assert "Admin not found" in response.json()["detail"]
    mock_get_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    mock_update_admin.assert_called_once()
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.admins.crud_admin.delete_admin')
@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_delete_admin_success(mock_get_admin, mock_delete_admin, client, mock_admin_user_system):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    target_admin_id = uuid4()
    mock_get_admin.return_value = Admin(admin_id=target_admin_id)
    response = client.delete(f"/api/v1/admins/{target_admin_id}")
    assert response.status_code == 204
    mock_delete_admin.assert_called_once_with(db=ANY, admin_id=target_admin_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_delete_admin_not_found_from_get_access(mock_get_admin, client, mock_admin_user_system):
    """Test delete returns 404 if admin not found by _get_and_verify_admin_access."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    mock_get_admin.return_value = None
    response = client.delete(f"/api/v1/admins/{uuid4()}")
    assert response.status_code == 404
    assert "Admin not found" in response.json()["detail"]
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.admins.crud_admin.delete_admin')
@patch('app.api.routers.admins.crud_admin.get_admin_by_id')
def test_delete_own_account_forbidden(mock_get_admin, mock_delete_admin, client, mock_admin_user_system):
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    own_id = mock_admin_user_system.admin_id
    mock_get_admin.return_value = mock_admin_user_system
    
    response = client.delete(f"/api/v1/admins/{own_id}")

    assert response.status_code == 403
    assert "您不能刪除自己的帳號" in response.json()["detail"]
    mock_delete_admin.assert_not_called()
    del app.dependency_overrides[get_current_active_admin]
