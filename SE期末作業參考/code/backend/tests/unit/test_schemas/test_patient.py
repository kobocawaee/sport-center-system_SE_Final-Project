import pytest
from pydantic import ValidationError
from datetime import date
import uuid

from app.schemas.patient import PatientCreate, PatientUpdate

# --- Test Data ---
VALID_PATIENT_DATA = {
    "name": "John Doe",
    "password": "securepassword123",
    "dob": date(1990, 5, 15),
    "phone": "0912345678",
    "email": "john.doe@example.com",
    "card_number": "CARD12345"
}

# --- Tests for PatientCreate ---

def test_patient_create_valid_phone():
    data = VALID_PATIENT_DATA.copy()
    patient = PatientCreate(**data)
    assert patient.phone == "0912345678"

def test_patient_create_invalid_phone_format():
    data = VALID_PATIENT_DATA.copy()
    data["phone"] = "1234567890" # Invalid format
    with pytest.raises(ValidationError) as excinfo:
        PatientCreate(**data)
    assert "Phone number must be in the format 09xxxxxxxx" in str(excinfo.value)

def test_patient_create_invalid_phone_length():
    data = VALID_PATIENT_DATA.copy()
    data["phone"] = "09123" # Too short
    with pytest.raises(ValidationError) as excinfo:
        PatientCreate(**data)
    assert "Phone number must be in the format 09xxxxxxxx" in str(excinfo.value)

def test_patient_create_invalid_phone_non_numeric():
    data = VALID_PATIENT_DATA.copy()
    data["phone"] = "09123abcde" # Non-numeric
    with pytest.raises(ValidationError) as excinfo:
        PatientCreate(**data)
    assert "Phone number must be in the format 09xxxxxxxx" in str(excinfo.value)

# --- Tests for PatientUpdate ---

def test_patient_update_valid_phone():
    data = {"phone": "0987654321"}
    patient_update = PatientUpdate(**data)
    assert patient_update.phone == "0987654321"

def test_patient_update_invalid_phone_format():
    data = {"phone": "12345"} # Invalid format
    with pytest.raises(ValidationError) as excinfo:
        PatientUpdate(**data)
    assert "Phone number must be in the format 09xxxxxxxx" in str(excinfo.value)

def test_patient_update_no_phone_provided():
    data = {"name": "Updated Name"} # Phone is optional
    patient_update = PatientUpdate(**data)
    assert patient_update.name == "Updated Name"
    assert patient_update.phone is None
