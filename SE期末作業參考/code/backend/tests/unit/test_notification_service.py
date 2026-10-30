import pytest
from unittest.mock import AsyncMock, patch
import uuid

from app.services.notification_service import NotificationService

@pytest.fixture
def notification_service():
    return NotificationService()

@pytest.mark.asyncio
async def test_send_queue_reminder(notification_service):
    patient_id = uuid.uuid4()
    appointment_id = uuid.uuid4()
    message = "Your turn is coming up soon!"

    # Patch 'print' to capture its output and ensure it's called
    with patch('builtins.print') as mock_print:
        await notification_service.send_queue_reminder(patient_id, appointment_id, message)
        
        # Assert that print was called with the expected output
        mock_print.assert_any_call("--- NotificationService: Sending queue reminder ---")
        mock_print.assert_any_call(f"Patient ID: {patient_id}")
        mock_print.assert_any_call(f"Appointment ID: {appointment_id}")
        mock_print.assert_any_call(f"Message: {message}")
        mock_print.assert_any_call("--------------------------------------------------")

@pytest.mark.asyncio
async def test_send_admin_notification(notification_service):
    admin_id = uuid.uuid4()
    message = "A doctor has requested leave."

    # Patch 'print' to capture its output and ensure it's called
    with patch('builtins.print') as mock_print:
        await notification_service.send_admin_notification(admin_id, message)
        
        # Assert that print was called with the expected output
        mock_print.assert_any_call("--- NotificationService: Sending admin notification ---")
        mock_print.assert_any_call(f"Admin ID: {admin_id}")
        mock_print.assert_any_call(f"Message: {message}")
        mock_print.assert_any_call("--------------------------------------------------")
