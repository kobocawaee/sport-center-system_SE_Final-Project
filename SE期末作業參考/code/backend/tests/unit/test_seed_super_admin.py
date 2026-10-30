import pytest
from unittest.mock import MagicMock, patch, ANY
from sqlalchemy.orm import Session
import os
import sys

# Ensure the backend directory is in the path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'app')))

from app.seed_super_admin import seed_super_admin # Import the function to test
from app.models.admin import Admin
from app.core.security import get_password_hash
from app.db.session import SessionLocal # Used in the function, needs mocking

@pytest.fixture
def mock_db_session():
    """Fixture for a mock database session."""
    return MagicMock(spec=Session)

@pytest.fixture
def mock_session_local(mock_db_session):
    """Fixture to mock SessionLocal constructor."""
    with patch('app.seed_super_admin.SessionLocal', return_value=mock_db_session) as mock_session_local_class:
        yield mock_session_local_class

@patch('app.seed_super_admin.get_password_hash')
def test_seed_super_admin_exists(mock_get_password_hash, mock_db_session, mock_session_local):
    # Arrange
    existing_admin = MagicMock(spec=Admin, account_username="admin")
    mock_db_session.query.return_value.filter.return_value.first.return_value = existing_admin

    # Act
    seed_super_admin()

    # Assert
    mock_db_session.query.assert_called_once_with(Admin)
    mock_query_result = mock_db_session.query.return_value
    mock_query_result.filter.assert_called_once_with(ANY)
    mock_query_result.filter.return_value.first.assert_called_once()
    mock_get_password_hash.assert_not_called()
    mock_db_session.add.assert_not_called()
    mock_db_session.commit.assert_not_called()
    mock_db_session.rollback.assert_not_called()
    mock_db_session.close.assert_called_once()


@patch('app.seed_super_admin.get_password_hash')
def test_seed_super_admin_creates_new(mock_get_password_hash, mock_db_session, mock_session_local):
    # Arrange
    mock_db_session.query.return_value.filter.return_value.first.return_value = None
    mock_get_password_hash.return_value = "hashed_admin_password"

    # Act
    seed_super_admin()

    # Assert
    mock_db_session.query.assert_called_once_with(Admin)
    mock_query_result = mock_db_session.query.return_value
    mock_query_result.filter.assert_called_once_with(ANY)
    mock_query_result.filter.return_value.first.assert_called_once()
    mock_get_password_hash.assert_called_once_with("admin123")
    mock_db_session.add.assert_called_once()
    # Verify the object passed to add is an Admin instance
    added_admin = mock_db_session.add.call_args[0][0]
    assert isinstance(added_admin, Admin)
    assert added_admin.account_username == "admin"
    assert added_admin.password_hash == "hashed_admin_password"
    assert added_admin.name == "Super Admin"
    assert added_admin.email == "sysadmin@hospital.dev"
    assert added_admin.is_system_admin is True

    mock_db_session.commit.assert_called_once()
    mock_db_session.refresh.assert_called_once_with(added_admin)
    mock_db_session.rollback.assert_not_called()
    mock_db_session.close.assert_called_once()


@patch('app.seed_super_admin.get_password_hash')
def test_seed_super_admin_handles_exception(mock_get_password_hash, mock_db_session, mock_session_local):
    # Arrange
    mock_db_session.query.side_effect = Exception("Database error")

    # Act
    seed_super_admin()

    # Assert
    mock_db_session.rollback.assert_called_once()
    mock_db_session.close.assert_called_once()
    mock_get_password_hash.assert_not_called()
    mock_db_session.add.assert_not_called()
    mock_db_session.commit.assert_not_called()
    mock_db_session.refresh.assert_not_called()
