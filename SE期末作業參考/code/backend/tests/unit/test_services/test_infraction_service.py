import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from datetime import date, timedelta

from app.services.infraction_service import InfractionService
from app.schemas.infraction import InfractionCreate
from app.models.infraction import Infraction

# Use pytest-asyncio for async tests
pytestmark = pytest.mark.asyncio

@pytest.fixture
def mock_db_session():
    """Fixture for a mock database session."""
    return MagicMock()

@pytest.fixture
def infraction_service(mock_db_session):
    """Fixture to instantiate the InfractionService with a mock DB."""
    return InfractionService(db=mock_db_session)

@pytest.fixture(autouse=True)
def patch_infraction_crud(mocker):
    """Auto-patch the InfractionCRUD to avoid real DB operations in __init__."""
    return mocker.patch('app.services.infraction_service.InfractionCRUD', return_value=MagicMock())

@pytest.fixture
def patch_update_patient(mocker):
    """Patch the update_patient_suspended_until function."""
    return mocker.patch('app.services.infraction_service.update_patient_suspended_until')

@pytest.fixture
def patch_get_date(mocker):
    """Patch the _get_taiwan_current_date helper."""
    today = date(2025, 12, 1)
    mocker.patch.object(InfractionService, '_get_taiwan_current_date', return_value=today)
    return today


class TestInfractionService:

    async def test_create_infraction_non_no_show(self, infraction_service, patch_infraction_crud, patch_update_patient):
        """
        Test creating an infraction that is not a 'no_show'.
        It should create the infraction but not check counts or apply penalties.
        """
        # --- Arrange ---
        patient_id = uuid4()
        appointment_id = uuid4()
        infraction_type = "late_cancellation"

        mock_infraction = Infraction(infraction_id=uuid4(), patient_id=patient_id)
        infraction_service.infraction_crud.create.return_value = mock_infraction

        # --- Act ---
        result = await infraction_service.create_infraction(
            patient_id=patient_id,
            appointment_id=appointment_id,
            infraction_type=infraction_type
        )

        # --- Assert ---
        # Assert that create was called once
        infraction_service.infraction_crud.create.assert_called_once()
        # Assert that count and update were NOT called
        infraction_service.infraction_crud.count_infractions_in_period.assert_not_called()
        patch_update_patient.assert_not_called()
        assert result == mock_infraction

    async def test_create_no_show_infraction_below_threshold(self, infraction_service, patch_infraction_crud, patch_update_patient, patch_get_date):
        """
        Test creating a 'no_show' infraction when the count is below the penalty threshold.
        It should check the count but not apply a penalty.
        """
        # --- Arrange ---
        patient_id = uuid4()
        threshold = InfractionService.NO_SHOW_PENALTY_THRESHOLD

        # Mock the count to be less than the threshold
        infraction_service.infraction_crud.count_infractions_in_period.return_value = threshold - 1

        mock_infraction = Infraction(infraction_id=uuid4(), patient_id=patient_id)
        infraction_service.infraction_crud.create.return_value = mock_infraction

        # --- Act ---
        await infraction_service.create_infraction(
            patient_id=patient_id,
            appointment_id=uuid4(),
            infraction_type="no_show"
        )

        # --- Assert ---
        # Assert create and count were called
        infraction_service.infraction_crud.create.assert_called_once()
        infraction_service.infraction_crud.count_infractions_in_period.assert_called_once()
        # Assert that the penalty was NOT applied
        patch_update_patient.assert_not_called()

    async def test_create_no_show_infraction_meets_threshold(self, infraction_service, mock_db_session, patch_infraction_crud, patch_update_patient, patch_get_date):
        """
        Test creating a 'no_show' infraction that meets the penalty threshold.
        It should apply the penalty by updating the patient's suspension date.
        """
        # --- Arrange ---
        patient_id = uuid4()
        threshold = InfractionService.NO_SHOW_PENALTY_THRESHOLD
        today = patch_get_date
        expected_penalty_until = today + timedelta(days=InfractionService.PENALTY_DURATION_DAYS)

        # Mock the count to meet the threshold
        infraction_service.infraction_crud.count_infractions_in_period.return_value = threshold

        mock_infraction = Infraction(infraction_id=uuid4(), patient_id=patient_id)
        infraction_service.infraction_crud.create.return_value = mock_infraction

        # --- Act ---
        await infraction_service.create_infraction(
            patient_id=patient_id,
            appointment_id=uuid4(),
            infraction_type="no_show"
        )

        # --- Assert ---
        # Assert create and count were called
        infraction_service.infraction_crud.create.assert_called_once()
        infraction_service.infraction_crud.count_infractions_in_period.assert_called_once()
        
        # Assert that the penalty WAS applied with the correct arguments
        patch_update_patient.assert_called_once_with(
            mock_db_session,
            patient_id=patient_id,
            suspended_until=expected_penalty_until
        )
