from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
import uuid
from datetime import date
import logging

from app.db.session import get_db
from app.models.admin import Admin
from app.models.doctor import Doctor
from app.crud import crud_schedule, crud_doctor
from app.schemas.schedule import (
    ScheduleCreate,
    ScheduleUpdate,
    SchedulePublic,
    ScheduleRecurringCreate,
    ScheduleRecurringUpdate,
    ScheduleDoctorPublic, # Added
)
from app.models.schedule import Schedule
from app.api.dependencies import get_current_active_admin

router = APIRouter()
logger = logging.getLogger(__name__)

def _verify_doctor_department(db: Session, doctor_id: uuid.UUID, admin: Admin):
    """Helper to verify if a doctor belongs to the admin's department."""
    if admin.is_system_admin:
        return
    doctor = crud_doctor.get_doctor(db, doctor_id)
    if not doctor or doctor.specialty != admin.department:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied: You can only manage schedules for doctors in your department."
        )

def _verify_schedule_department(db: Session, schedule_id: uuid.UUID, admin: Admin):
    """Helper to verify if a schedule belongs to the admin's department."""
    schedule = crud_schedule.get_schedule(db, schedule_id) # Fetch schedule first
    if not schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")

    # For department admin, verify doctor's department
    _verify_doctor_department(db, schedule.doctor_id, admin)
    return schedule


@router.post("/", response_model=ScheduleDoctorPublic, status_code=status.HTTP_201_CREATED)
def create_schedule_endpoint(
    schedule_in: ScheduleCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    _verify_doctor_department(db, schedule_in.doctor_id, current_admin)
    try:
        schedule = crud_schedule.create_schedule(db=db, schedule_in=schedule_in)
        doctor = crud_doctor.get_doctor(db, schedule.doctor_id)
        if not doctor:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Associated doctor not found for newly created schedule.")
        
        return {
            "schedule_id": schedule.schedule_id,
            "doctor_id": schedule.doctor_id,
            "date": schedule.date,
            "time_period": schedule.time_period,
            "status": schedule.status,
            "max_patients": schedule.max_patients,
            "booked_patients": schedule.booked_patients,
            "recurring_group_id": schedule.recurring_group_id,
            "created_at": schedule.created_at,
            "doctor_name": doctor.name,
            "specialty": doctor.specialty,
        }
    except HTTPException as e:
        logger.error(f"Error creating schedule: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"An unexpected error occurred while creating schedule: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.post("/recurring", response_model=List[ScheduleDoctorPublic], status_code=status.HTTP_201_CREATED)
def create_recurring_schedules_endpoint(
    schedule_in: ScheduleRecurringCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    _verify_doctor_department(db, schedule_in.doctor_id, current_admin)
    try:
        schedules = crud_schedule.create_recurring_schedules(db=db, schedule_in=schedule_in)
        
        enriched_schedules = []
        for schedule in schedules:
            doctor = crud_doctor.get_doctor(db, schedule.doctor_id)
            if not doctor:
                # This case should ideally not happen if data integrity is maintained
                logger.warning(f"Doctor {schedule.doctor_id} not found for schedule {schedule.schedule_id} during recurring creation enrichment.")
                continue # Skip enriching this specific schedule if doctor not found
            enriched_schedules.append({
                "schedule_id": schedule.schedule_id,
                "doctor_id": schedule.doctor_id,
                "date": schedule.date,
                "time_period": schedule.time_period,
                "status": schedule.status,
                "max_patients": schedule.max_patients,
                "booked_patients": schedule.booked_patients,
                "recurring_group_id": schedule.recurring_group_id,
                "created_at": schedule.created_at,
                "doctor_name": doctor.name,
                "specialty": doctor.specialty,
            })
        return enriched_schedules
    except HTTPException as e:
        logger.error(f"Error creating recurring schedules: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"An unexpected error occurred while creating recurring schedules: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.get("/", response_model=List[ScheduleDoctorPublic])
def list_schedules_endpoint(
    doctor_ids_str: Optional[str] = Query(None, alias="doctor_ids"),
    specialty: Optional[str] = None,
    month: Optional[int] = None,
    year: Optional[int] = None,
    time_period: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    doctor_ids: Optional[List[uuid.UUID]] = None
    if doctor_ids_str:
        try:
            doctor_ids = [uuid.UUID(id_str.strip()) for id_str in doctor_ids_str.split(',')]
        except ValueError:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid UUID format for doctor_ids")

    allowed_doctor_ids = doctor_ids
    if not current_admin.is_system_admin:
        department_doctors = db.query(Doctor).filter(Doctor.specialty == current_admin.department).all()
        department_doctor_ids = {doc.doctor_id for doc in department_doctors}
        
        if not department_doctor_ids:
            return []

        if allowed_doctor_ids:
            # Filter the requested doctor_ids to what the admin is allowed to see
            allowed_doctor_ids = [doc_id for doc_id in allowed_doctor_ids if doc_id in department_doctor_ids]
            if not allowed_doctor_ids:
                return []
        else:
            # If no specific doctors are requested, list all for the department
            allowed_doctor_ids = list(department_doctor_ids)

    raw_schedules = crud_schedule.list_schedules(
        db=db, doctor_ids=allowed_doctor_ids, specialty=specialty, month=month, year=year, time_period=time_period, skip=skip, limit=limit
    )

    enriched_schedules = []
    for schedule in raw_schedules:
        doctor = crud_doctor.get_doctor(db, schedule.doctor_id)
        if doctor:
            enriched_schedules.append({
                "schedule_id": schedule.schedule_id,
                "doctor_id": schedule.doctor_id,
                "date": schedule.date,
                "time_period": schedule.time_period,
                "status": schedule.status,
                "max_patients": schedule.max_patients,
                "booked_patients": schedule.booked_patients,
                "recurring_group_id": schedule.recurring_group_id,
                "created_at": schedule.created_at,
                "doctor_name": doctor.name,
                "specialty": doctor.specialty,
            })
    return enriched_schedules


@router.get("/{schedule_id}", response_model=ScheduleDoctorPublic)
def get_schedule_endpoint(
    schedule_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    db_schedule = _verify_schedule_department(db, schedule_id, current_admin)
    if not db_schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    
    doctor = crud_doctor.get_doctor(db, db_schedule.doctor_id)
    if not doctor:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Associated doctor not found for schedule.")
    
    return {
        "schedule_id": db_schedule.schedule_id,
        "doctor_id": db_schedule.doctor_id,
        "date": db_schedule.date,
        "time_period": db_schedule.time_period,
        "status": db_schedule.status,
        "max_patients": db_schedule.max_patients,
        "booked_patients": db_schedule.booked_patients,
        "recurring_group_id": db_schedule.recurring_group_id,
        "created_at": db_schedule.created_at,
        "doctor_name": doctor.name,
        "specialty": doctor.specialty,
    }


@router.put("/{schedule_id}", response_model=ScheduleDoctorPublic)
def update_schedule_endpoint(
    schedule_id: uuid.UUID,
    schedule_in: ScheduleUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    _verify_schedule_department(db, schedule_id, current_admin)
    try:
        db_schedule = crud_schedule.update_schedule(db=db, schedule_id=schedule_id, schedule_in=schedule_in)
        if not db_schedule:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
        
        doctor = crud_doctor.get_doctor(db, db_schedule.doctor_id)
        if not doctor:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Associated doctor not found for updated schedule.")

        return {
            "schedule_id": db_schedule.schedule_id,
            "doctor_id": db_schedule.doctor_id,
            "date": db_schedule.date,
            "time_period": db_schedule.time_period,
            "status": db_schedule.status,
            "max_patients": db_schedule.max_patients,
            "booked_patients": db_schedule.booked_patients,
            "recurring_group_id": db_schedule.recurring_group_id,
            "created_at": db_schedule.created_at,
            "doctor_name": doctor.name,
            "specialty": doctor.specialty,
        }
    except HTTPException as e:
        logger.error(f"Error updating schedule {schedule_id}: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"An unexpected error occurred while updating schedule {schedule_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")




# ... (other code)

from sqlalchemy import func

...

@router.put("/recurring/{recurring_group_id}", response_model=List[ScheduleDoctorPublic])
def update_recurring_schedules_endpoint(
    recurring_group_id: uuid.UUID,
    schedule_in: ScheduleRecurringUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    """
    Update properties (like time_period, max_patients) for all schedules in a recurring group.
    If day_of_week is provided, the entire recurring schedule will be recreated.
    """
    # We need to find one schedule in the group to verify department access
    first_schedule = db.query(Schedule).filter(Schedule.recurring_group_id == str(recurring_group_id)).first()
    if not first_schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recurring group not found")
    
    _verify_schedule_department(db, first_schedule.schedule_id, current_admin)

    try:
        if schedule_in.day_of_week is not None:
            # Recreate the recurring schedules
            if schedule_in.time_period is None or schedule_in.max_patients is None:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="time_period and max_patients are required when changing the day_of_week")

            # Calculate months_to_create from existing schedules
            dates = db.query(func.min(Schedule.date), func.max(Schedule.date)).filter(Schedule.recurring_group_id == str(recurring_group_id)).first()
            
            if not dates or dates[0] is None or dates[1] is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Could not determine date range for recurring group.")

            min_date, max_date = dates
            months_to_create = (max_date.year - min_date.year) * 12 + (max_date.month - min_date.month) + 1


            recreate_input = ScheduleRecurringCreate(
                doctor_id=first_schedule.doctor_id,
                start_date=min_date,
                months_to_create=months_to_create,
                day_of_week=schedule_in.day_of_week,
                time_period=schedule_in.time_period,
                max_patients=schedule_in.max_patients,
            )
            recreated_schedules = crud_schedule.recreate_recurring_schedules(
                db=db, recurring_group_id=recurring_group_id, schedule_in=recreate_input
            )

            enriched_recreated_schedules = []
            for schedule in recreated_schedules:
                doctor = crud_doctor.get_doctor(db, schedule.doctor_id)
                if not doctor:
                    logger.warning(f"Doctor {schedule.doctor_id} not found for schedule {schedule.schedule_id} during recurring recreation enrichment.")
                    continue
                enriched_recreated_schedules.append({
                    "schedule_id": schedule.schedule_id,
                    "doctor_id": schedule.doctor_id,
                    "date": schedule.date,
                    "time_period": schedule.time_period,
                    "status": schedule.status,
                    "max_patients": schedule.max_patients,
                    "booked_patients": schedule.booked_patients,
                    "recurring_group_id": schedule.recurring_group_id,
                    "created_at": schedule.created_at,
                    "doctor_name": doctor.name,
                    "specialty": doctor.specialty,
                })
            return enriched_recreated_schedules
        else:
            # Update existing recurring schedules
            updated_schedules = crud_schedule.update_recurring_schedules(
                db=db, recurring_group_id=recurring_group_id, schedule_in=schedule_in
            )

            enriched_updated_schedules = []
            for schedule in updated_schedules:
                doctor = crud_doctor.get_doctor(db, schedule.doctor_id)
                if not doctor:
                    logger.warning(f"Doctor {schedule.doctor_id} not found for schedule {schedule.schedule_id} during recurring update enrichment.")
                    continue
                enriched_updated_schedules.append({
                    "schedule_id": schedule.schedule_id,
                    "doctor_id": schedule.doctor_id,
                    "date": schedule.date,
                    "time_period": schedule.time_period,
                    "status": schedule.status,
                    "max_patients": schedule.max_patients,
                    "booked_patients": schedule.booked_patients,
                    "recurring_group_id": schedule.recurring_group_id,
                    "created_at": schedule.created_at,
                    "doctor_name": doctor.name,
                    "specialty": doctor.specialty,
                })
            return enriched_updated_schedules
    except HTTPException as e:
        logger.error(f"Error updating recurring schedules for group {recurring_group_id}: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"An unexpected error occurred while updating recurring schedules for group {recurring_group_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule_endpoint(
    schedule_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    try:
        schedule_to_delete = _verify_schedule_department(db, schedule_id, current_admin)
        
        if schedule_to_delete.booked_patients > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete schedule with active bookings."
            )

        db_schedule = crud_schedule.delete_schedule(db=db, schedule_id=schedule_id)
        if not db_schedule:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
        return
    except HTTPException as e:
        logger.error(f"Error deleting schedule {schedule_id}: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"An unexpected error occurred while deleting schedule {schedule_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.delete("/recurring/{recurring_group_id}", status_code=status.HTTP_200_OK)
def delete_recurring_schedules_endpoint(
    recurring_group_id: uuid.UUID,
    start_date: date,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    try:
        # We need to find one schedule in the group to verify department
        first_schedule = db.query(Schedule).filter(Schedule.recurring_group_id == str(recurring_group_id)).first()
        if first_schedule:
            _verify_schedule_department(db, first_schedule.schedule_id, current_admin)

        deleted_count = crud_schedule.delete_recurring_schedules(
            db=db, recurring_group_id=recurring_group_id, start_date=start_date
        )
        if deleted_count == 0:
            return {"message": "No future recurring schedules found to delete."}
        return {"message": f"Successfully deleted {deleted_count} future recurring schedules."}
    except HTTPException as e:
        logger.error(f"Error deleting recurring schedules for group {recurring_group_id}: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"An unexpected error occurred while deleting recurring schedules for group {recurring_group_id}: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")
