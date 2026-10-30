import pytest
from pydantic import ValidationError
from datetime import date

from app.schemas.schedule import LeaveRequestRangeCreate

# --- Test Data ---
VALID_LEAVE_REQUEST_RANGE_DATA = {
    "start_date": date(2023, 1, 1),
    "end_date": date(2023, 1, 5),
    "time_periods": ["morning", "afternoon"],
    "reason": "Vacation leave"
}

# --- Tests for LeaveRequestRangeCreate ---

def test_leave_request_range_create_valid_dates():
    data = VALID_LEAVE_REQUEST_RANGE_DATA.copy()
    leave_request = LeaveRequestRangeCreate(**data)
    assert leave_request.start_date == date(2023, 1, 1)
    assert leave_request.end_date == date(2023, 1, 5)

def test_leave_request_range_create_end_date_equals_start_date():
    data = VALID_LEAVE_REQUEST_RANGE_DATA.copy()
    data["end_date"] = data["start_date"]
    leave_request = LeaveRequestRangeCreate(**data)
    assert leave_request.start_date == date(2023, 1, 1)
    assert leave_request.end_date == date(2023, 1, 1)

def test_leave_request_range_create_invalid_end_date_before_start_date():
    data = VALID_LEAVE_REQUEST_RANGE_DATA.copy()
    data["end_date"] = date(2022, 12, 31) # Before start_date
    with pytest.raises(ValidationError) as excinfo:
        LeaveRequestRangeCreate(**data)
    assert "End date cannot be before start date" in str(excinfo.value)
