import uuid
from sqlalchemy.orm import Session
from app.models.leave_request import LeaveRequest

def delete_leave_request_by_schedule_id(db: Session, *, schedule_id: str) -> LeaveRequest:
    leave_request = db.query(LeaveRequest).filter(LeaveRequest.schedule_id == schedule_id).first()
    if leave_request:
        db.delete(leave_request)
        db.commit()
    return leave_request
