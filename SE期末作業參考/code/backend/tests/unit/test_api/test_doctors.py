import pytest
from unittest.mock import patch, ANY
from uuid import uuid4
from datetime import datetime

from app.main import app
from app.api.dependencies import get_current_active_admin
from app.models.admin import Admin
from app.models.doctor import Doctor
from app.schemas.doctor import DoctorCreate # Import DoctorCreate

# --- Test Setup ---
@pytest.fixture
def mock_admin_user_system():
    return Admin(admin_id=uuid4(), name="System Admin", is_system_admin=True, department="IT")

@pytest.fixture
def mock_admin_user_dept():
    return Admin(admin_id=uuid4(), name="Dept Admin", is_system_admin=False, department="Cardiology")

# --- Test Suite for Doctors ---

@patch('app.api.routers.doctors.crud_doctor.create_doctor')
def test_create_doctor_as_system_admin(mock_create_doctor, client, mock_admin_user_system):
    """Test a system admin can create a doctor in any department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    doctor_payload = {"doctor_login_id": "newdoc", "password": "newpassword", "name": "New Doctor", "email": "newdoc@hospital.com", "specialty": "Surgery"}
    
    mock_doctor_return = Doctor(
        doctor_id=uuid4(),
        doctor_login_id=doctor_payload["doctor_login_id"],
        name=doctor_payload["name"],
        specialty=doctor_payload["specialty"],
        email=doctor_payload["email"],
        password_hash="a-hashed-password", # crud hashes it
        created_at=datetime.now()
    )
    mock_create_doctor.return_value = mock_doctor_return

    response = client.post("/api/v1/doctors/", json=doctor_payload)

    assert response.status_code == 201
    assert response.json()["name"] == "New Doctor"
    
    # Asserting the call to create_doctor
    assert mock_create_doctor.call_count == 1
    call_args, call_kwargs = mock_create_doctor.call_args
    assert call_kwargs['db'] == ANY # Check that db is passed
    
    doctor_in_arg = call_kwargs['doctor_in']
    assert isinstance(doctor_in_arg, DoctorCreate)
    assert doctor_in_arg.doctor_login_id == doctor_payload["doctor_login_id"]
    assert doctor_in_arg.name == doctor_payload["name"]
    assert doctor_in_arg.email == doctor_payload["email"]
    assert doctor_in_arg.specialty == doctor_payload["specialty"]
    assert doctor_in_arg.password == doctor_payload["password"] # Check password is in doctor_in

    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.create_doctor')
def test_create_doctor_as_dept_admin_own_dept(mock_create_doctor, client, mock_admin_user_dept):
    """Test a dept admin can create a doctor for their own department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    doctor_payload = {"doctor_login_id": "newdeptdoc", "password": "newpassword", "name": "New Dept Doctor", "email": "newdeptdoc@hospital.com", "specialty": "Cardiology"} # Same dept as admin
    
    mock_doctor_return = Doctor(
        doctor_id=uuid4(),
        doctor_login_id=doctor_payload["doctor_login_id"],
        name=doctor_payload["name"],
        specialty=doctor_payload["specialty"],
        email=doctor_payload["email"],
        password_hash="a-hashed-password", # crud hashes it
        created_at=datetime.now()
    )
    mock_create_doctor.return_value = mock_doctor_return

    response = client.post("/api/v1/doctors/", json=doctor_payload)

    assert response.status_code == 201
    assert response.json()["name"] == "New Dept Doctor"
    mock_create_doctor.assert_called_once() # Should be called
    del app.dependency_overrides[get_current_active_admin]



def test_create_doctor_as_dept_admin_forbidden(client, mock_admin_user_dept):
    """Test a dept admin cannot create a doctor for another department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    doctor_payload = {"doctor_login_id": "newdoc", "password": "newpassword", "name": "New Doctor", "email": "newdoc@hospital.com", "specialty": "Surgery"} # Different dept

    response = client.post("/api/v1/doctors/", json=doctor_payload)

    assert response.status_code == 403
    assert "您只能為您所在的科別" in response.json()["detail"]
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.list_doctors')
def test_list_doctors_as_system_admin(mock_list_doctors, client, mock_admin_user_system):
    """Test a system admin can list all doctors."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    mock_list_doctors.return_value = [] # Mock empty list for simplicity

    response = client.get("/api/v1/doctors/")

    assert response.status_code == 200
    mock_list_doctors.assert_called_once_with(db=ANY, specialty=None, skip=0, limit=100)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.list_doctors')
def test_list_doctors_with_pagination(mock_list_doctors, client, mock_admin_user_system):
    """Test listing doctors with skip and limit parameters."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    mock_list_doctors.return_value = [] # Mock empty list for simplicity

    response = client.get("/api/v1/doctors/?skip=10&limit=50")

    assert response.status_code == 200
    mock_list_doctors.assert_called_once_with(db=ANY, specialty=None, skip=10, limit=50)
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.doctors.crud_doctor.list_doctors')
def test_list_doctors_as_dept_admin(mock_list_doctors, client, mock_admin_user_dept):
    """Test a dept admin can only list doctors from their department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    mock_list_doctors.return_value = []

    response = client.get("/api/v1/doctors/")

    assert response.status_code == 200
    mock_list_doctors.assert_called_once_with(db=ANY, specialty="Cardiology", skip=0, limit=100)
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_get_doctor_by_dept_admin_forbidden(mock_get_doctor, client, mock_admin_user_dept):
    """Test a dept admin cannot get a doctor from another department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    mock_doctor = Doctor(doctor_id=uuid4(), specialty="Surgery", doctor_login_id="doc1", name="doc1", email="doc1@h.com")
    mock_get_doctor.return_value = mock_doctor

    response = client.get(f"/api/v1/doctors/{mock_doctor.doctor_id}")

    assert response.status_code == 403
    assert "您只能存取您所在科別的醫生帳號" in response.json()["detail"]
    del app.dependency_overrides[get_current_active_admin]


@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_get_doctor_not_found(mock_get_doctor, client, mock_admin_user_system):
    """Test GET /doctors/{doctor_id} when the doctor is not found."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    mock_get_doctor.return_value = None
    
    response = client.get(f"/api/v1/doctors/{uuid4()}")

    assert response.status_code == 404
    assert "Doctor not found" in response.json()["detail"]
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.update_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_update_doctor_as_system_admin_success(mock_get_doctor, mock_update_doctor, client, mock_admin_user_system):
    """Test a system admin can update a doctor."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    doctor_id = uuid4()
    original_doctor = Doctor(doctor_id=doctor_id, specialty="Surgery", doctor_login_id="doc1", name="doc1", email="doc1@h.com")
    updated_doctor_data = {"name": "Updated Doctor Name", "specialty": "Pediatrics"}
    
    mock_get_doctor.return_value = original_doctor
    mock_update_doctor.return_value = Doctor(
        doctor_id=original_doctor.doctor_id,
        doctor_login_id=original_doctor.doctor_login_id,
                    name=updated_doctor_data["name"],
                    specialty=updated_doctor_data["specialty"],
                    email=original_doctor.email,
                    password_hash=original_doctor.password_hash,
                    created_at=datetime.now() # Add created_at
                )
    response = client.put(f"/api/v1/doctors/{doctor_id}", json=updated_doctor_data)

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Doctor Name"
    assert response.json()["specialty"] == "Pediatrics"
    mock_get_doctor.assert_called_once()
    mock_update_doctor.assert_called_once_with(db=ANY, doctor_id=doctor_id, doctor_in=ANY)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.update_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_update_doctor_as_dept_admin_own_dept_success(mock_get_doctor, mock_update_doctor, client, mock_admin_user_dept):
    """Test a dept admin can update a doctor in their own department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    doctor_id = uuid4()
    original_doctor = Doctor(doctor_id=doctor_id, specialty="Cardiology", doctor_login_id="doc2", name="doc2", email="doc2@h.com")
    updated_doctor_data = {"name": "Updated Doc Name"}
    
    mock_get_doctor.return_value = original_doctor
    mock_update_doctor.return_value = Doctor(
        doctor_id=original_doctor.doctor_id,
        doctor_login_id=original_doctor.doctor_login_id,
                    name=updated_doctor_data["name"],
                    specialty=original_doctor.specialty,
                    email=original_doctor.email,
                    password_hash=original_doctor.password_hash,
                    created_at=datetime.now() # Add created_at
                )
    response = client.put(f"/api/v1/doctors/{doctor_id}", json=updated_doctor_data)

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Doc Name"
    mock_get_doctor.assert_called_once()
    mock_update_doctor.assert_called_once_with(db=ANY, doctor_id=doctor_id, doctor_in=ANY)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.update_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_update_doctor_as_dept_admin_change_specialty_forbidden(mock_get_doctor, mock_update_doctor, client, mock_admin_user_dept):
    """Test a dept admin cannot change a doctor's specialty to another department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    doctor_id = uuid4()
    original_doctor = Doctor(doctor_id=doctor_id, specialty="Cardiology", doctor_login_id="doc3", name="doc3", email="doc3@h.com")
    updated_doctor_data = {"specialty": "Surgery"} # Different dept
    
    mock_get_doctor.return_value = original_doctor

    response = client.put(f"/api/v1/doctors/{doctor_id}", json=updated_doctor_data)

    assert response.status_code == 403
    assert "您不能將醫生移轉至其他科別" in response.json()["detail"]
    mock_get_doctor.assert_called_once()
    mock_update_doctor.assert_not_called()
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.update_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_update_doctor_not_found(mock_get_doctor, mock_update_doctor, client, mock_admin_user_system):
    """Test PUT /doctors/{doctor_id} when crud_doctor.update_doctor returns None."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    doctor_id = uuid4()
    mock_get_doctor.return_value = Doctor(doctor_id=doctor_id, specialty="Surgery", doctor_login_id="doc1", name="doc1", email="doc1@h.com")
    mock_update_doctor.return_value = None # Simulate update failure

    response = client.put(f"/api/v1/doctors/{doctor_id}", json={"name": "New Name"})

    assert response.status_code == 404
    assert "Doctor not found" in response.json()["detail"]
    mock_get_doctor.assert_called_once()
    mock_update_doctor.assert_called_once()
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.delete_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_delete_doctor_as_system_admin_success(mock_get_doctor, mock_delete_doctor, client, mock_admin_user_system):
    """Test a system admin can delete a doctor."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    doctor_id = uuid4()
    mock_get_doctor.return_value = Doctor(doctor_id=doctor_id, specialty="Surgery", doctor_login_id="doc1", name="doc1", email="doc1@h.com")
    mock_delete_doctor.return_value = Doctor(doctor_id=doctor_id) # Simulate successful deletion

    response = client.delete(f"/api/v1/doctors/{doctor_id}")

    assert response.status_code == 204
    mock_get_doctor.assert_called_once()
    mock_delete_doctor.assert_called_once_with(db=ANY, doctor_id=doctor_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.delete_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_delete_doctor_as_dept_admin_own_dept_success(mock_get_doctor, mock_delete_doctor, client, mock_admin_user_dept):
    """Test a dept admin can delete a doctor in their own department."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_dept
    
    doctor_id = uuid4()
    mock_get_doctor.return_value = Doctor(doctor_id=doctor_id, specialty="Cardiology", doctor_login_id="doc2", name="doc2", email="doc2@h.com")
    mock_delete_doctor.return_value = Doctor(doctor_id=doctor_id) # Simulate successful deletion

    response = client.delete(f"/api/v1/doctors/{doctor_id}")

    assert response.status_code == 204
    mock_get_doctor.assert_called_once()
    mock_delete_doctor.assert_called_once_with(db=ANY, doctor_id=doctor_id)
    del app.dependency_overrides[get_current_active_admin]

@patch('app.api.routers.doctors.crud_doctor.delete_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_delete_doctor_not_found(mock_get_doctor, mock_delete_doctor, client, mock_admin_user_system):
    """Test DELETE /doctors/{doctor_id} when crud_doctor.delete_doctor returns None."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    doctor_id = uuid4()
    mock_get_doctor.return_value = Doctor(doctor_id=doctor_id, specialty="Surgery", doctor_login_id="doc1", name="doc1", email="doc1@h.com")
    mock_delete_doctor.return_value = None # Simulate delete failure (doctor not found by crud)

    response = client.delete(f"/api/v1/doctors/{doctor_id}")

    assert response.status_code == 404
    assert "Doctor not found" in response.json()["detail"]
    mock_get_doctor.assert_called_once()
    mock_delete_doctor.assert_called_once_with(db=ANY, doctor_id=doctor_id)
    del app.dependency_overrides[get_current_active_admin]




@patch('app.api.routers.doctors.crud_doctor.delete_doctor')
@patch('app.api.routers.doctors.crud_doctor.get_doctor')
def test_delete_doctor_success(mock_get_doctor, mock_delete_doctor, client, mock_admin_user_system):
    """Test successful deletion of a doctor."""
    app.dependency_overrides[get_current_active_admin] = lambda: mock_admin_user_system
    
    doctor_id = uuid4()
    mock_get_doctor.return_value = Doctor(doctor_id=doctor_id, doctor_login_id="doc1", name="doc1", email="doc1@h.com")
    mock_delete_doctor.return_value = Doctor(doctor_id=doctor_id)

    response = client.delete(f"/api/v1/doctors/{doctor_id}")

    assert response.status_code == 204
    mock_delete_doctor.assert_called_once_with(db=ANY, doctor_id=doctor_id)
    del app.dependency_overrides[get_current_active_admin]
