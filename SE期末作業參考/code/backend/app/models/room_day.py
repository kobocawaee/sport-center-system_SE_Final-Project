import uuid
from sqlalchemy import Column, Date, Integer, ForeignKey, String
from sqlalchemy.orm import relationship
from ..db.base import Base


class RoomDay(Base):
    __tablename__ = "ROOM_DAY"

    room_day_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    schedule_id = Column(String, ForeignKey("SCHEDULE.schedule_id"), nullable=False, unique=True)
    next_sequence = Column(Integer, nullable=False, default=1)
    current_called_sequence = Column(Integer, nullable=True)

    schedule = relationship("Schedule")

    def __repr__(self):
        return f"<RoomDay {self.room_day_id} schedule={self.schedule_id} next={self.next_sequence}>"