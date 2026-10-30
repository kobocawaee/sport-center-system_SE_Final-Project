import pytest
from unittest.mock import patch, MagicMock
import smtplib
import os

from app.utils.email_sender import EmailSender

@pytest.fixture
def mock_env_vars(mocker):
    """Fixture to mock environment variables for email configuration."""
    env_vars = {
        "EMAIL_HOST": "smtp.test.com",
        "EMAIL_PORT": "587",
        "EMAIL_USERNAME": "testuser",
        "EMAIL_PASSWORD": "testpassword",
        "EMAIL_FROM_ADDRESS": "noreply@test.com",
        "EMAIL_USE_TLS": "True",
    }
    mocker.patch.dict(os.environ, env_vars)

@pytest.fixture
def mock_smtp(mocker):
    """Fixture to mock the smtplib.SMTP class."""
    return mocker.patch('smtplib.SMTP', autospec=True)

class TestEmailSender:
    """Test suite for the EmailSender class."""

    def test_send_verification_email(self, mock_env_vars, mock_smtp):
        # --- Arrange ---
        sender = EmailSender()
        recipient = "test@recipient.com"
        otp = "123456"

        mock_server = mock_smtp.return_value.__enter__.return_value

        # --- Act ---
        sender.send_verification_email(recipient, otp)

        # --- Assert ---
        mock_smtp.assert_called_once_with("smtp.test.com", 587)
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once_with("testuser", "testpassword")
        mock_server.send_message.assert_called_once()
        
        # Inspect the sent message
        sent_msg = mock_server.send_message.call_args[0][0]
        assert sent_msg['To'] == recipient
        assert sent_msg['From'] == "noreply@test.com"
        assert "您的帳戶驗證碼" in sent_msg['Subject']
        assert f"<strong>{otp}</strong>" in sent_msg.get_payload()[0].get_payload(decode=True).decode('utf-8')

    def test_send_password_reset_email(self, mock_env_vars, mock_smtp):
        # --- Arrange ---
        sender = EmailSender()
        recipient = "forgot@password.com"
        token = "a-very-secret-token"
        expected_url = f"http://localhost:5173/reset-password?token={token}"

        mock_server = mock_smtp.return_value.__enter__.return_value

        # --- Act ---
        sender.send_password_reset_email(recipient, token)

        # --- Assert ---
        mock_server.login.assert_called_once()
        mock_server.send_message.assert_called_once()
        sent_msg = mock_server.send_message.call_args[0][0]
        assert sent_msg['To'] == recipient
        assert "重設您的密碼" in sent_msg['Subject']
        assert f'<a href="{expected_url}">{expected_url}</a>' in sent_msg.get_payload()[0].get_payload(decode=True).decode('utf-8')
        
    def test_send_appointment_confirmation_with_special_chars(self, mock_env_vars, mock_smtp):
        # --- Arrange ---
        sender = EmailSender()
        recipient = "oconnor@test.com"
        appointment_details = {
            'patient_name': "Brian O'Connor",
            'department': "心臟科",
            'doctor_name': "Dr. Müller",
            'date': "2025-12-25",
            'time_period': "上午診",
        }
        mock_server = mock_smtp.return_value.__enter__.return_value

        # --- Act ---
        sender.send_appointment_confirmation(recipient, appointment_details)
        
        # --- Assert ---
        mock_server.send_message.assert_called_once()
        sent_msg = mock_server.send_message.call_args[0][0]
        body = sent_msg.get_payload()[0].get_payload(decode=True).decode('utf-8')
        
        # The email library should handle encoding, we just check for presence
        # This is not a perfect check for encoding, but good enough for a unit test
        assert "Brian O'Connor" in body
        assert "Dr. Müller" in body
        assert "心臟科" in body
        assert sent_msg['To'] == recipient

    def test_send_email_handles_exception(self, mock_env_vars, mock_smtp, mocker):
        # --- Arrange ---
        sender = EmailSender()
        mock_server = mock_smtp.return_value.__enter__.return_value
        mock_server.send_message.side_effect = smtplib.SMTPException("Test Error")
        
        # Mock logger to check if it's called
        mock_logger = mocker.patch('app.utils.email_sender.logger')

        # --- Act & Assert ---
        with pytest.raises(smtplib.SMTPException):
            sender._send_email("test@test.com", "subject", "body")
        
        mock_logger.error.assert_called_once()
        assert "Failed to send email" in mock_logger.error.call_args[0][0]
