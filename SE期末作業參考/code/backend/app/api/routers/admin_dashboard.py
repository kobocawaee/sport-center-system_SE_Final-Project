# backend/app/api/routers/admin_dashboard.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.admin import Admin
from app.schemas.dashboard import DashboardStats
from app.services.dashboard_service import get_admin_dashboard_stats
from app.api.dependencies import get_current_active_admin

router = APIRouter()

@router.get("/dashboard-stats", response_model=DashboardStats)
def get_dashboard_stats_endpoint(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_active_admin),
):
    """
    Retrieve administrative dashboard statistics.
    - System admins see all departments.
    - Department admins see only their own department.
    """
    department = None
    if not current_admin.is_system_admin:
        department = current_admin.department

    stats = get_admin_dashboard_stats(db=db, department=department)
    return stats
