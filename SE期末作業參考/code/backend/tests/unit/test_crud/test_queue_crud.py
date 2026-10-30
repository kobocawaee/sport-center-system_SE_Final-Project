import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from datetime import date, datetime

from app.crud.queue_crud import QueueCRUD
from app.models.room_day import RoomDay
from app.models.checkin import Checkin
from app.models.appointment import Appointment # Needed for join

@pytest.fixture
def mock_db_session():
    return MagicMock()

@pytest.fixture
def queue_crud(mock_db_session):
    return QueueCRUD(mock_db_session)

class TestQueueCRUD:
    """Tests for QueueCRUD operations."""

    def test_update_current_called_sequence_existing_room_day(self, queue_crud, mock_db_session):
        schedule_id = uuid4()
        existing_room_day = RoomDay(schedule_id=schedule_id, current_called_sequence=5, next_sequence=10)
        
        mock_db_session.query.return_value.filter.return_value.first.return_value = existing_room_day

        updated_room_day = queue_crud.update_current_called_sequence(schedule_id, 7)

        assert updated_room_day.current_called_sequence == 7
        mock_db_session.add.assert_not_called()
        mock_db_session.commit.assert_called_once()
        mock_db_session.refresh.assert_called_once_with(existing_room_day)

    def test_update_current_called_sequence_new_room_day(self, queue_crud, mock_db_session):
        schedule_id = uuid4()
        
        mock_db_session.query.return_value.filter.return_value.first.return_value = None # RoomDay does not exist

        # Mock the add operation to capture the new RoomDay object
        mock_db_session.add.side_effect = lambda obj: setattr(obj, 'schedule_id', schedule_id) # Assign ID for refresh

        updated_room_day = queue_crud.update_current_called_sequence(schedule_id, 3)

        assert updated_room_day.schedule_id == schedule_id # Check if ID was assigned by mock
        assert updated_room_day.current_called_sequence == 3
        assert updated_room_day.next_sequence == 1
        mock_db_session.add.assert_called_once() # Should be called with a new RoomDay instance
        mock_db_session.commit.assert_called_once()
        mock_db_session.refresh.assert_called_once_with(updated_room_day)

    def test_get_checkin_by_ticket_sequence_found(self, queue_crud, mock_db_session):
        schedule_id = uuid4()
        ticket_sequence = 5
        mock_checkin = Checkin(ticket_sequence=ticket_sequence)
        
        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.filter.return_value.first.return_value = mock_checkin
        mock_db_session.query.return_value = mock_query_chain

        checkin = queue_crud.get_checkin_by_ticket_sequence(schedule_id, ticket_sequence)

        assert checkin == mock_checkin
        mock_query_chain.join.assert_called_once_with(Appointment)
        mock_query_chain.join.return_value.filter.assert_called_once()

    def test_get_checkin_by_ticket_sequence_not_found(self, queue_crud, mock_db_session):
        schedule_id = uuid4()
        ticket_sequence = 5
        
        mock_query_chain = MagicMock()
        mock_query_chain.join.return_value.filter.return_value.first.return_value = None
        mock_db_session.query.return_value = mock_query_chain

        checkin = queue_crud.get_checkin_by_ticket_sequence(schedule_id, ticket_sequence)

        assert checkin is None
        mock_query_chain.join.assert_called_once_with(Appointment)
        mock_query_chain.join.return_value.filter.assert_called_once()
