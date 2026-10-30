import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from uuid import uuid4
from datetime import date, datetime

from app.services.queue_service import QueueService
from app.models.appointment import Appointment
from app.models.room_day import RoomDay
from app.models.checkin import Checkin
from fastapi import HTTPException

# Use pytest-asyncio for async tests
pytestmark = pytest.mark.asyncio

@pytest.fixture
def mock_db_session():
    """Fixture for a mock database session."""
    return MagicMock()

@pytest.fixture
def queue_service(mock_db_session, mocker):
    """
    Fixture to instantiate the QueueService, patching its internal service and CRUD dependencies.
    """
    mocker.patch('app.services.queue_service.QueueCRUD', return_value=MagicMock())
    mocker.patch('app.services.queue_service.appointment_crud')
    mocker.patch('app.services.queue_service.VisitCallCRUD', return_value=MagicMock())

    mock_notification_service = MagicMock()
    mock_notification_service.send_queue_reminder = AsyncMock()
    mocker.patch('app.services.queue_service.NotificationService', return_value=mock_notification_service)

    mock_infraction_service = MagicMock()
    mock_infraction_service.create_infraction = AsyncMock()
    mocker.patch('app.services.queue_service.InfractionService', return_value=mock_infraction_service)
    
    service = QueueService(db=mock_db_session)
    return service

class TestGetPatientQueueStatus:
    """Tests for the get_patient_queue_status method."""

    async def test_status_when_checked_in(self, queue_service, mock_db_session):
        patient_id, appointment_id, schedule_id = uuid4(), uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id, schedule_id=schedule_id)
        mock_room_day = RoomDay(schedule_id=schedule_id, current_called_sequence=5)
        mock_checkin = Checkin(appointment_id=appointment_id, patient_id=patient_id, ticket_sequence=8)

        def query_side_effect(model):
            if model == Appointment: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_appointment))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            if model == Checkin: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        result = await queue_service.get_patient_queue_status(appointment_id, patient_id)

        assert result["current_number"] == "A005"
        assert result["my_position"] == "A008"
        assert result["waiting_count"] == 2
        assert result["estimated_wait_time"] == 20

    async def test_status_when_not_checked_in(self, queue_service, mock_db_session):
        patient_id, appointment_id, schedule_id = uuid4(), uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id, schedule_id=schedule_id)
        mock_room_day = RoomDay(schedule_id=schedule_id, current_called_sequence=5)

        def query_side_effect(model):
            if model == Appointment: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_appointment))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            if model == Checkin: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=None))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        result = await queue_service.get_patient_queue_status(appointment_id, patient_id)

        assert result["my_position"] == "尚未報到"

    async def test_status_when_current_called_sequence_is_none(self, queue_service, mock_db_session):
        patient_id, appointment_id, schedule_id = uuid4(), uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id, schedule_id=schedule_id)
        mock_room_day = RoomDay(schedule_id=schedule_id, current_called_sequence=None)
        mock_checkin = Checkin(appointment_id=appointment_id, patient_id=patient_id, ticket_sequence=3)

        def query_side_effect(model):
            if model == Appointment: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_appointment))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            if model == Checkin: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        result = await queue_service.get_patient_queue_status(appointment_id, patient_id)

        assert result["current_number"] == "A000"
        assert result["my_position"] == "A003"
        assert result["waiting_count"] == 2
        assert result["estimated_wait_time"] == 20

    async def test_status_when_patient_already_called(self, queue_service, mock_db_session):
        patient_id, appointment_id, schedule_id = uuid4(), uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id, schedule_id=schedule_id)
        mock_room_day = RoomDay(schedule_id=schedule_id, current_called_sequence=5)
        mock_checkin = Checkin(appointment_id=appointment_id, patient_id=patient_id, ticket_sequence=3) # Patient's ticket is less than current

        def query_side_effect(model):
            if model == Appointment: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_appointment))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            if model == Checkin: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        result = await queue_service.get_patient_queue_status(appointment_id, patient_id)

        assert result["current_number"] == "A005"
        assert result["my_position"] == "A003"
        assert result["waiting_count"] == 0 # Patient has already been called
        assert result["estimated_wait_time"] == 0

    async def test_status_when_it_is_patients_turn(self, queue_service, mock_db_session):
        patient_id, appointment_id, schedule_id = uuid4(), uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id, schedule_id=schedule_id)
        mock_room_day = RoomDay(schedule_id=schedule_id, current_called_sequence=5)
        mock_checkin = Checkin(appointment_id=appointment_id, patient_id=patient_id, ticket_sequence=6) # Patient's ticket is next

        def query_side_effect(model):
            if model == Appointment: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_appointment))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            if model == Checkin: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        result = await queue_service.get_patient_queue_status(appointment_id, patient_id)

        assert result["current_number"] == "A005"
        assert result["my_position"] == "A006"
        assert result["waiting_count"] == 0 # It's their turn next, so no one waiting before them
        assert result["estimated_wait_time"] == 0

    async def test_appointment_not_found(self, queue_service, mock_db_session):
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        with pytest.raises(HTTPException) as excinfo:
            await queue_service.get_patient_queue_status(uuid4(), uuid4())
        assert excinfo.value.status_code == 404

    async def test_room_day_not_found(self, queue_service, mock_db_session):
        mock_appointment = Appointment(appointment_id=uuid4(), patient_id=uuid4(), schedule_id=uuid4())
        def query_side_effect(model):
            if model == Appointment: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_appointment))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=None))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect
        
        with pytest.raises(HTTPException) as excinfo:
            await queue_service.get_patient_queue_status(uuid4(), uuid4())
        assert excinfo.value.status_code == 404

class TestCallNext:
    """Tests for the call_next method."""

    async def test_call_next_sends_notification(self, queue_service):
        schedule_id, called_ticket_sequence = uuid4(), 5
        mock_room_day = RoomDay()
        mock_checkin = Checkin(patient_id=uuid4(), appointment_id=uuid4(), ticket_number="A007")
        
        queue_service.queue_crud.update_current_called_sequence.return_value = mock_room_day
        queue_service.queue_crud.get_checkin_by_ticket_sequence.return_value = mock_checkin
        
        await queue_service.call_next(schedule_id, called_ticket_sequence)

        queue_service.notification_service.send_queue_reminder.assert_called_once()
        call_args, call_kwargs = queue_service.notification_service.send_queue_reminder.call_args
        assert call_kwargs['patient_id'] == mock_checkin.patient_id

    async def test_call_next_no_patient_to_notify(self, queue_service):
        schedule_id, called_ticket_sequence = uuid4(), 10
        mock_room_day = RoomDay()
        queue_service.queue_crud.update_current_called_sequence.return_value = mock_room_day
        queue_service.queue_crud.get_checkin_by_ticket_sequence.return_value = None

        await queue_service.call_next(schedule_id, called_ticket_sequence)

        queue_service.notification_service.send_queue_reminder.assert_not_called()

    async def test_call_next_no_room_day_update(self, queue_service):
        schedule_id, called_ticket_sequence = uuid4(), 5
        queue_service.queue_crud.update_current_called_sequence.return_value = None
        
        await queue_service.call_next(schedule_id, called_ticket_sequence)

        queue_service.queue_crud.get_checkin_by_ticket_sequence.assert_not_called()
        queue_service.notification_service.send_queue_reminder.assert_not_called()

class TestHandleNoShows:
    """Tests for the handle_no_shows batch job method."""

    @pytest.fixture
    def patch_datetime_now(self, mocker):
        mock_now = datetime(2025, 12, 1, 14, 30, 0)
        mocker.patch('app.services.queue_service.datetime', now=MagicMock(return_value=mock_now))
        return mock_now

    async def test_processes_potential_no_shows(self, queue_service, patch_datetime_now):
        appointment_id_1, appointment_id_2 = uuid4(), uuid4()
        mock_calls = [MagicMock(appointment_id=appointment_id_1), MagicMock(appointment_id=appointment_id_2)]
        queue_service.visit_call_crud.get_potential_no_shows.return_value = mock_calls

        mock_appointment_1 = Appointment(appointment_id=appointment_id_1, patient_id=uuid4(), status="checked_in")
        mock_appointment_2 = Appointment(appointment_id=appointment_id_2, patient_id=uuid4(), status="waiting")
        queue_service.appointment_crud.get.side_effect = [mock_appointment_1, mock_appointment_2]
        
        await queue_service.handle_no_shows()

        assert queue_service.visit_call_crud.get_potential_no_shows.call_count == 1
        assert queue_service.appointment_crud.update_status.call_count == 2
        assert queue_service.appointment_crud.update_status.call_count == 2
        assert queue_service.infraction_service.create_infraction.call_count == 2

    async def test_handles_appointment_not_found(self, queue_service, patch_datetime_now):
        appointment_id = uuid4()
        mock_calls = [MagicMock(appointment_id=appointment_id)]
        queue_service.visit_call_crud.get_potential_no_shows.return_value = mock_calls
        queue_service.appointment_crud.get.return_value = None # Simulate appointment not found

        await queue_service.handle_no_shows()

        queue_service.appointment_crud.update_status.assert_not_called()
        queue_service.infraction_service.create_infraction.assert_not_called()

    async def test_handles_appointment_not_in_waiting_status(self, queue_service, patch_datetime_now):
        appointment_id = uuid4()
        mock_calls = [MagicMock(appointment_id=appointment_id)]
        queue_service.visit_call_crud.get_potential_no_shows.return_value = mock_calls
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=uuid4(), status="completed")
        queue_service.appointment_crud.get.return_value = mock_appointment

        await queue_service.handle_no_shows()

        queue_service.appointment_crud.update_status.assert_not_called()
        queue_service.infraction_service.create_infraction.assert_not_called()

    async def test_no_potential_no_shows_found(self, queue_service, patch_datetime_now):
        queue_service.visit_call_crud.get_potential_no_shows.return_value = []
        await queue_service.handle_no_shows()
        queue_service.appointment_crud.get.assert_not_called()

class TestMarkNoShow:
    """Tests for the mark_no_show method."""

    async def test_mark_no_show_happy_path(self, queue_service, mock_db_session):
        checkin_id, appointment_id, patient_id = uuid4(), uuid4(), uuid4()
        mock_checkin = Checkin(checkin_id=checkin_id, appointment_id=appointment_id)
        mock_appointment = Appointment(appointment_id=appointment_id, patient_id=patient_id)
        
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_checkin
        queue_service.appointment_crud.get.return_value = mock_appointment

        result = await queue_service.mark_no_show(checkin_id)

        assert mock_checkin.status == "no_show"
        mock_db_session.add.assert_called_with(mock_checkin)
        queue_service.appointment_crud.update_status.assert_called_once()
        queue_service.infraction_service.create_infraction.assert_called_once()
        assert result["message"] == "病患已標記為未到。"

    async def test_mark_no_show_appointment_not_found(self, queue_service, mock_db_session):
        checkin_id, appointment_id = uuid4(), uuid4()
        mock_checkin = Checkin(checkin_id=checkin_id, appointment_id=appointment_id)
        
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_checkin
        queue_service.appointment_crud.get.return_value = None # Simulate appointment not found

        result = await queue_service.mark_no_show(checkin_id)

        assert mock_checkin.status == "no_show" # Checkin status should still be updated
        mock_db_session.add.assert_called_with(mock_checkin)
        queue_service.appointment_crud.update_status.assert_not_called() # No appointment to update
        queue_service.infraction_service.create_infraction.assert_not_called() # No appointment for infraction
        assert result["message"] == "病患已標記為未到。"

    async def test_mark_no_show_checkin_not_found(self, queue_service, mock_db_session):
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        with pytest.raises(HTTPException) as excinfo:
            await queue_service.mark_no_show(uuid4())
        assert excinfo.value.status_code == 404

class TestReCheckIn:
    """Tests for the re_check_in method."""

    async def test_re_check_in_inserts_in_middle(self, queue_service, mock_db_session):
        """Test re-check-in when queue is long, inserting patient after 3rd position."""
        checkin_id, schedule_id = uuid4(), uuid4()
        
        mock_checkin = Checkin(checkin_id=checkin_id, status="no_show", ticket_sequence=99)
        mock_checkin.appointment = Appointment(schedule_id=schedule_id)
        
        mock_room_day = RoomDay(current_called_sequence=5)
        
        patient_4 = Checkin(ticket_sequence=10)
        patient_5 = Checkin(ticket_sequence=11)
        active_patients = [ Checkin(ticket_sequence=6), Checkin(ticket_sequence=7), Checkin(ticket_sequence=8), patient_4, patient_5 ]
        
        def query_side_effect(model):
            if model == Checkin:
                if mock_db_session.query.call_count == 1: return MagicMock(options=MagicMock(return_value=MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))))
                else: return MagicMock(filter=MagicMock(return_value=MagicMock(order_by=MagicMock(return_value=MagicMock(all=MagicMock(return_value=active_patients))))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect
        
        queue_service.appointment_crud.get.return_value = MagicMock()

        result = await queue_service.re_check_in(checkin_id)

        assert mock_checkin.status == "checked_in"
        assert mock_checkin.ticket_sequence == 9
        assert patient_4.ticket_sequence == 11
        assert patient_5.ticket_sequence == 12
        assert "成功補報到" in result["message"]

    @pytest.mark.parametrize("active_patients_count, expected_new_ticket_sequence, initial_next_sequence", [
        (0, 10, 10),
        (1, 10, 10),
        (2, 10, 10),
        (3, 10, 10),
    ])
    async def test_re_check_in_inserts_at_end_for_small_queues(
        self, queue_service, mock_db_session, active_patients_count, expected_new_ticket_sequence, initial_next_sequence
    ):
        checkin_id, schedule_id = uuid4(), uuid4()
        mock_checkin = Checkin(checkin_id=checkin_id, status="no_show")
        mock_checkin.appointment = Appointment(schedule_id=schedule_id)
        mock_room_day = RoomDay(next_sequence=initial_next_sequence, current_called_sequence=5)
        
        active_patients = [Checkin(ticket_sequence=i+6) for i in range(active_patients_count)] # Create some active patients
        
        def query_side_effect(model):
            if model == Checkin:
                if mock_db_session.query.call_count == 1: return MagicMock(options=MagicMock(return_value=MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))))
                else: return MagicMock(filter=MagicMock(return_value=MagicMock(order_by=MagicMock(return_value=MagicMock(all=MagicMock(return_value=active_patients))))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect
        
        queue_service.appointment_crud.get.return_value = MagicMock()

        result = await queue_service.re_check_in(checkin_id)

        assert mock_checkin.ticket_sequence == expected_new_ticket_sequence
        assert mock_room_day.next_sequence == initial_next_sequence + 1 # next_sequence should increment
        assert "成功補報到" in result["message"]

    async def test_re_check_in_inserts_at_end(self, queue_service, mock_db_session):
        checkin_id, schedule_id = uuid4(), uuid4()
        mock_checkin = Checkin(checkin_id=checkin_id, status="no_show")
        mock_checkin.appointment = Appointment(schedule_id=schedule_id)
        mock_room_day = RoomDay(next_sequence=10, current_called_sequence=5)
        active_patients = [Checkin(), Checkin()]

        def query_side_effect(model):
            if model == Checkin:
                if mock_db_session.query.call_count == 1: return MagicMock(options=MagicMock(return_value=MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))))
                else: return MagicMock(filter=MagicMock(return_value=MagicMock(order_by=MagicMock(return_value=MagicMock(all=MagicMock(return_value=active_patients))))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day))))
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect
        queue_service.appointment_crud.get.return_value = MagicMock()

        result = await queue_service.re_check_in(checkin_id)

        assert mock_checkin.ticket_sequence == 10
        assert mock_room_day.next_sequence == 11

    async def test_re_check_in_not_a_no_show(self, queue_service, mock_db_session):
        checkin_id = uuid4() # Define checkin_id
        mock_checkin = Checkin(status="checked_in", checkin_id=checkin_id)
        mock_checkin.appointment = Appointment()
        mock_db_session.query.return_value.options.return_value.filter.return_value.first.return_value = mock_checkin

        with pytest.raises(HTTPException) as excinfo:
            await queue_service.re_check_in(checkin_id)
            assert excinfo.value.status_code == 400

    async def test_re_check_in_appointment_not_loaded(self, queue_service, mock_db_session):
        checkin_id = uuid4()
        mock_checkin = Checkin(checkin_id=checkin_id, status="no_show")
        mock_checkin.appointment = None # Simulate appointment not loaded
        mock_db_session.query.return_value.options.return_value.filter.return_value.first.return_value = mock_checkin

        with pytest.raises(HTTPException) as excinfo:
            await queue_service.re_check_in(checkin_id)
        assert excinfo.value.status_code == 500

    async def test_re_check_in_room_day_not_found(self, queue_service, mock_db_session):
        checkin_id, schedule_id = uuid4(), uuid4()
        mock_checkin = Checkin(checkin_id=checkin_id, status="no_show")
        mock_checkin.appointment = Appointment(schedule_id=schedule_id)
        
        def query_side_effect(model):
            if model == Checkin: return MagicMock(options=MagicMock(return_value=MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_checkin))))))
            if model == RoomDay: return MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=None)))) # RoomDay not found
            return MagicMock()
        mock_db_session.query.side_effect = query_side_effect

        with pytest.raises(HTTPException) as excinfo:
            await queue_service.re_check_in(checkin_id)
        assert excinfo.value.status_code == 404

class TestManualCheckIn:
    """Tests for the manual_check_in method."""

    @pytest.fixture
    def patch_manual_checkin_datetime(self, mocker):
        mock_now = datetime(2025, 12, 1, 10, 0, 0)
        mock_tz = MagicMock()
        mock_tz.date.return_value = mock_now.date()
        mocker.patch('app.services.queue_service.datetime', now=MagicMock(return_value=mock_now))
        mocker.patch('app.services.queue_service.pytz.timezone', return_value=mock_tz)

    async def test_manual_check_in_new_patient(self, queue_service, mock_db_session, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=schedule_id, date=date(2025, 12, 1), patient_id=uuid4())
        mock_room_day = RoomDay(next_sequence=12)

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.side_effect = [
            MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day)))),
            MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=None))))
        ]
        
        with patch('app.services.queue_service.crud_checkin.checkin.create') as mock_create_checkin:
            mock_create_checkin.return_value = MagicMock(ticket_number="A012", ticket_sequence=12)
            result = await queue_service.manual_check_in(schedule_id, appointment_id)

        assert mock_room_day.next_sequence == 13
        mock_create_checkin.assert_called_once()
        assert result["ticket_sequence"] == 12

    async def test_manual_check_in_appointment_schedule_id_mismatch(self, queue_service, mock_db_session, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=uuid4(), date=date(2025, 12, 1), patient_id=uuid4()) # Mismatched schedule_id

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.return_value.filter.return_value.first.return_value = RoomDay() # RoomDay exists

        with pytest.raises(HTTPException) as excinfo:
            await queue_service.manual_check_in(schedule_id, appointment_id)
        assert excinfo.value.status_code == 404

    async def test_manual_check_in_appointment_date_not_today(self, queue_service, mock_db_session, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=schedule_id, date=date(2025, 12, 2), patient_id=uuid4()) # Date not today

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.return_value.filter.return_value.first.return_value = RoomDay() # RoomDay exists

        with pytest.raises(HTTPException) as excinfo:
            await queue_service.manual_check_in(schedule_id, appointment_id)
        assert excinfo.value.status_code == 400

    async def test_manual_check_in_room_day_not_found(self, queue_service, mock_db_session, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=schedule_id, date=date(2025, 12, 1), patient_id=uuid4())

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [None] # RoomDay not found

        with pytest.raises(HTTPException) as excinfo:
            await queue_service.manual_check_in(schedule_id, appointment_id)
        assert excinfo.value.status_code == 400

    async def test_manual_check_in_patient_status_pending(self, queue_service, mock_db_session, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=schedule_id, date=date(2025, 12, 1))
        mock_room_day = RoomDay()
        mock_existing_checkin = Checkin(status="pending", checkin_id=uuid4(), ticket_number="A005", ticket_sequence=5)

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [mock_room_day, mock_existing_checkin]
        
        result = await queue_service.manual_check_in(schedule_id, appointment_id)

        assert mock_existing_checkin.status == "checked_in"
        mock_db_session.add.assert_called_with(mock_existing_checkin)
        mock_db_session.commit.assert_called_once()
        mock_db_session.refresh.assert_called_with(mock_existing_checkin)
        assert result["message"] == "病患已成功報到。"
        assert result["ticket_number"] == "A005"
        assert result["ticket_sequence"] == 5

    async def test_manual_check_in_for_no_show_patient(self, queue_service, mock_db_session, mocker, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=schedule_id, date=date(2025, 12, 1))
        mock_room_day = RoomDay()
        mock_existing_checkin = Checkin(status="no_show", checkin_id=uuid4())

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.side_effect = [
            MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_room_day)))),
            MagicMock(filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_existing_checkin))))
        ]
        mock_re_check_in = mocker.patch.object(queue_service, 're_check_in', new_callable=AsyncMock)
        
        await queue_service.manual_check_in(schedule_id, appointment_id)

        mock_re_check_in.assert_called_once_with(mock_existing_checkin.checkin_id)

    async def test_manual_check_in_already_checked_in(self, queue_service, mock_db_session, patch_manual_checkin_datetime):
        schedule_id, appointment_id = uuid4(), uuid4()
        mock_appointment = Appointment(appointment_id=appointment_id, schedule_id=schedule_id, date=date(2025, 12, 1))
        mock_existing_checkin = Checkin(status="checked_in")

        queue_service.appointment_crud.get.return_value = mock_appointment
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [RoomDay(), mock_existing_checkin]
        
        with pytest.raises(HTTPException) as excinfo:
            await queue_service.manual_check_in(schedule_id, appointment_id)
        
        assert excinfo.value.status_code == 400
