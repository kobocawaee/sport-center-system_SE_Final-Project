import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import HTTPException, status
from jose import JWTError
import uuid
from datetime import datetime, timedelta

from app.api.dependencies import get_current_user, get_current_patient, get_current_doctor, get_current_admin, get_current_active_doctor, get_current_active_admin, oauth2_scheme
from app.db.session import get_db
from app.models import Admin, Doctor, Patient
from app.crud.crud_user import get_patient
from app.crud.crud_doctor import get_doctor
from app.crud.crud_admin import get_admin_by_id as get_admin
from app.core.security import ALGORITHM, SECRET_KEY, verify_token, create_access_token

# --- Fixtures for Mocking ---
@pytest.fixture
def mock_db_session():
    return MagicMock()

@pytest.fixture
def mock_token():
    # A valid token payload for a patient
    patient_id = str(uuid.uuid4())
    return create_access_token(data={"sub": patient_id, "role": "patient", "exp": datetime.utcnow() + timedelta(minutes=30)})

@pytest.fixture
def mock_doctor_token():
    doctor_id = str(uuid.uuid4())
    return create_access_token(data={"sub": doctor_id, "role": "doctor", "exp": datetime.utcnow() + timedelta(minutes=30)})

@pytest.fixture
def mock_admin_token():
    admin_id = str(uuid.uuid4())
    return create_access_token(data={"sub": admin_id, "role": "admin", "exp": datetime.utcnow() + timedelta(minutes=30)})

@pytest.fixture
def mock_invalid_token():
    return "invalid_token_string"

@pytest.fixture
def mock_token_missing_sub():
    return create_access_token(data={"role": "patient", "exp": datetime.utcnow() + timedelta(minutes=30)})

@pytest.fixture
def mock_token_missing_role():
    patient_id = str(uuid.uuid4())
    return create_access_token(data={"sub": patient_id, "exp": datetime.utcnow() + timedelta(minutes=30)})

@pytest.fixture
def mock_patient_obj():
    return MagicMock(spec=Patient, patient_id=str(uuid.uuid4()), name="Test Patient")

@pytest.fixture
def mock_doctor_obj():
    return MagicMock(spec=Doctor, doctor_id=str(uuid.uuid4()), name="Test Doctor", specialty="General")

@pytest.fixture
def mock_admin_obj():
    return MagicMock(spec=Admin, admin_id=str(uuid.uuid4()), username="admin_user")

# --- Test for get_db ---
@patch('app.db.session.SessionLocal')
def test_get_db_finally_block(mock_SessionLocal):
    mock_db = MagicMock()
    mock_SessionLocal.return_value = mock_db

    # Call the generator and iterate once to execute the yield
    db_generator = get_db()
    next(db_generator)

    # Now, try to close the generator to execute the finally block
    try:
        next(db_generator)
    except StopIteration:
        pass # Expected
    
    mock_SessionLocal.assert_called_once()
    mock_db.close.assert_called_once()


# --- Tests for get_current_user ---
@patch('jose.jwt.decode')
@patch('app.api.dependencies.get_patient')
async def test_get_current_user_patient_success(mock_get_patient, mock_jwt_decode, mock_db_session, mock_token, mock_patient_obj):
    mock_jwt_decode.return_value = {"sub": mock_patient_obj.patient_id, "role": "patient"}
    mock_get_patient.return_value = mock_patient_obj

    result = await get_current_user(db=mock_db_session, token=mock_token)
    assert result["user_id"] == mock_patient_obj.patient_id
    assert result["role"] == "patient"
    assert result["user_obj"].patient_id == mock_patient_obj.patient_id
    mock_get_patient.assert_called_once_with(mock_db_session, patient_id=mock_patient_obj.patient_id)

@patch('jose.jwt.decode')
@patch('app.api.dependencies.get_doctor')
async def test_get_current_user_doctor_success(mock_get_doctor, mock_jwt_decode, mock_db_session, mock_doctor_token, mock_doctor_obj):
    mock_jwt_decode.return_value = {"sub": mock_doctor_obj.doctor_id, "role": "doctor"}
    mock_get_doctor.return_value = mock_doctor_obj

    result = await get_current_user(db=mock_db_session, token=mock_doctor_token)
    assert result["user_id"] == mock_doctor_obj.doctor_id
    assert result["role"] == "doctor"
    assert result["user_obj"].doctor_id == mock_doctor_obj.doctor_id
    mock_get_doctor.assert_called_once_with(mock_db_session, doctor_id=mock_doctor_obj.doctor_id)

@patch('jose.jwt.decode')
@patch('app.api.dependencies.get_admin')
async def test_get_current_user_admin_success(mock_get_admin, mock_jwt_decode, mock_db_session, mock_admin_token, mock_admin_obj):
    mock_jwt_decode.return_value = {"sub": mock_admin_obj.admin_id, "role": "admin"}
    mock_get_admin.return_value = mock_admin_obj

    result = await get_current_user(db=mock_db_session, token=mock_admin_token)
    assert result["user_id"] == mock_admin_obj.admin_id
    assert result["role"] == "admin"
    assert result["user_obj"].admin_id == mock_admin_obj.admin_id
    mock_get_admin.assert_called_once_with(mock_db_session, admin_id=mock_admin_obj.admin_id)

@patch('jose.jwt.decode')
async def test_get_current_user_invalid_token(mock_jwt_decode, mock_db_session, mock_invalid_token):
    mock_jwt_decode.side_effect = JWTError("Invalid token")

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token=mock_invalid_token)
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

@patch('jose.jwt.decode')
async def test_get_current_user_token_missing_sub(mock_jwt_decode, mock_db_session, mock_token_missing_sub):
    mock_jwt_decode.return_value = {"role": "patient"} # Missing "sub"

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token=mock_token_missing_sub)
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

@patch('jose.jwt.decode')
async def test_get_current_user_token_missing_role(mock_jwt_decode, mock_db_session, mock_token_missing_role):
    mock_jwt_decode.return_value = {"sub": str(uuid.uuid4())} # Missing "role"

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token=mock_token_missing_role)
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

@patch('jose.jwt.decode')
@patch('app.api.dependencies.get_patient')
async def test_get_current_user_patient_not_found(mock_get_patient, mock_jwt_decode, mock_db_session, mock_token):
    mock_jwt_decode.return_value = {"sub": str(uuid.uuid4()), "role": "patient"}
    mock_get_patient.return_value = None # User not found

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token=mock_token)
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

# --- Tests for get_current_patient ---
async def test_get_current_patient_success(mock_patient_obj):
    current_user_mock = {"role": "patient", "user_id": mock_patient_obj.patient_id, "user_obj": mock_patient_obj}
    result = await get_current_patient(current_user=current_user_mock)
    assert result["patient_id"] == mock_patient_obj.patient_id
    assert result["patient_obj"] == mock_patient_obj

async def test_get_current_patient_forbidden(mock_doctor_obj):
    current_user_mock = {"role": "doctor", "user_id": mock_doctor_obj.doctor_id, "user_obj": mock_doctor_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_patient(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

# --- Tests for get_current_active_doctor ---
async def test_get_current_active_doctor_success(mock_doctor_obj):
    current_user_mock = {"role": "doctor", "user_id": mock_doctor_obj.doctor_id, "user_obj": mock_doctor_obj}
    result = await get_current_active_doctor(current_user=current_user_mock)
    assert result == mock_doctor_obj

async def test_get_current_active_doctor_forbidden(mock_patient_obj):
    current_user_mock = {"role": "patient", "user_id": mock_patient_obj.patient_id, "user_obj": mock_patient_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_active_doctor(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

# --- Tests for get_current_active_admin ---
async def test_get_current_active_admin_success(mock_admin_obj):
    current_user_mock = {"role": "admin", "user_id": mock_admin_obj.admin_id, "user_obj": mock_admin_obj}
    result = await get_current_active_admin(current_user=current_user_mock)
    assert result == mock_admin_obj

async def test_get_current_active_admin_forbidden(mock_patient_obj):
    current_user_mock = {"role": "patient", "user_id": mock_patient_obj.patient_id, "user_obj": mock_patient_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_active_admin(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

# --- Tests for get_current_user (additional scenarios) ---
@patch('jose.jwt.decode')
@patch('app.api.dependencies.get_doctor')
async def test_get_current_user_doctor_not_found(mock_get_doctor, mock_jwt_decode, mock_db_session, mock_doctor_token):
    mock_jwt_decode.return_value = {"sub": str(uuid.uuid4()), "role": "doctor"}
    mock_get_doctor.return_value = None # Doctor not found

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token=mock_doctor_token)
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

@patch('jose.jwt.decode')
@patch('app.api.dependencies.get_admin')
async def test_get_current_user_admin_not_found(mock_get_admin, mock_jwt_decode, mock_db_session, mock_admin_token):
    mock_jwt_decode.return_value = {"sub": str(uuid.uuid4()), "role": "admin"}
    mock_get_admin.return_value = None # Admin not found

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token=mock_admin_token)
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

@patch('jose.jwt.decode')
async def test_get_current_user_unknown_role(mock_jwt_decode, mock_db_session):
    mock_jwt_decode.return_value = {"sub": str(uuid.uuid4()), "role": "unknown"}
    # No user crud functions will be called for an unknown role path

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(db=mock_db_session, token="some_token")
    assert excinfo.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Could not validate credentials" in excinfo.value.detail

# --- Tests for get_current_doctor ---
async def test_get_current_doctor_success(mock_doctor_obj):
    current_user_mock = {"role": "doctor", "user_id": mock_doctor_obj.doctor_id, "user_obj": mock_doctor_obj}
    result = await get_current_doctor(current_user=current_user_mock)
    assert result["doctor_id"] == mock_doctor_obj.doctor_id
    assert result["doctor_obj"] == mock_doctor_obj

async def test_get_current_doctor_forbidden_patient_role(mock_patient_obj):
    current_user_mock = {"role": "patient", "user_id": mock_patient_obj.patient_id, "user_obj": mock_patient_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_doctor(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

async def test_get_current_doctor_forbidden_admin_role(mock_admin_obj):
    current_user_mock = {"role": "admin", "user_id": mock_admin_obj.admin_id, "user_obj": mock_admin_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_doctor(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

# --- Tests for get_current_admin ---
async def test_get_current_admin_success(mock_admin_obj):
    current_user_mock = {"role": "admin", "user_id": mock_admin_obj.admin_id, "user_obj": mock_admin_obj}
    result = await get_current_admin(current_user=current_user_mock)
    assert result["admin_id"] == mock_admin_obj.admin_id
    assert result["admin_obj"] == mock_admin_obj

async def test_get_current_admin_forbidden_patient_role(mock_patient_obj):
    current_user_mock = {"role": "patient", "user_id": mock_patient_obj.patient_id, "user_obj": mock_patient_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_admin(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

async def test_get_current_admin_forbidden_doctor_role(mock_doctor_obj):
    current_user_mock = {"role": "doctor", "user_id": mock_doctor_obj.doctor_id, "user_obj": mock_doctor_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_admin(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions" in excinfo.value.detail

# --- Tests for get_current_doctor_or_admin ---
from app.api.dependencies import get_current_doctor_or_admin

async def test_get_current_doctor_or_admin_success_doctor_role(mock_doctor_obj):
    current_user_mock = {"role": "doctor", "user_id": mock_doctor_obj.doctor_id, "user_obj": mock_doctor_obj}
    result = await get_current_doctor_or_admin(current_user=current_user_mock)
    assert result == current_user_mock

async def test_get_current_doctor_or_admin_success_admin_role(mock_admin_obj):
    current_user_mock = {"role": "admin", "user_id": mock_admin_obj.admin_id, "user_obj": mock_admin_obj}
    result = await get_current_doctor_or_admin(current_user=current_user_mock)
    assert result == current_user_mock

async def test_get_current_doctor_or_admin_forbidden_patient_role(mock_patient_obj):
    current_user_mock = {"role": "patient", "user_id": mock_patient_obj.patient_id, "user_obj": mock_patient_obj}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_doctor_or_admin(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions. Only doctors or admins can access this resource." in excinfo.value.detail

async def test_get_current_doctor_or_admin_forbidden_unknown_role():
    current_user_mock = {"role": "unknown", "user_id": str(uuid.uuid4()), "user_obj": MagicMock()}
    with pytest.raises(HTTPException) as excinfo:
        await get_current_doctor_or_admin(current_user=current_user_mock)
    assert excinfo.value.status_code == status.HTTP_403_FORBIDDEN
    assert "Not enough permissions. Only doctors or admins can access this resource." in excinfo.value.detail
