from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app.modules.courses import service
from app.modules.courses.schemas import CourseCreate, CourseOut, CourseUpdate
from app.platform.auth import Principal
from app.platform.errors import ErrorResponse
from app.platform.permissions import require

router = APIRouter(prefix="/courses", tags=["courses"])

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 manage_course 權限"},
}
_RULES = {
    422: {
        "model": ErrorResponse,
        "description": "INVALID_COACH／COURSE_VENUE_NOT_CLASSROOM／SEAT_LIMIT_EXCEEDS_CAPACITY",
    },
}


@router.get("", response_model=list[CourseOut], responses=_AUTH)
def list_courses(request: Request, _: Principal = Depends(require("manage_course"))):
    """全部課程（含下架），依 id 排序。"""
    return service.list_courses(request.app.state.engine, request.app.state.clock)


@router.post(
    "",
    status_code=201,
    response_model=CourseOut,
    responses={
        **_AUTH,
        **_RULES,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏、格式不正確或教室不存在"},
    },
)
def create_course(body: CourseCreate, request: Request, _: Principal = Depends(require("manage_course"))):
    """新增課程（上架狀態）。"""
    return service.create_course(request.app.state.engine, request.app.state.clock, body)


@router.patch(
    "/{course_id}",
    response_model=CourseOut,
    responses={
        **_AUTH,
        **_RULES,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位格式不正確或教室不存在"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：課程不存在"},
        409: {"model": ErrorResponse, "description": "COURSE_SCHEDULE_CONFLICT：改教練或教室造成場次衝突（details.sessions）"},
    },
)
def update_course(
    course_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: CourseUpdate,
    request: Request,
    _: Principal = Depends(require("manage_course")),
):
    """修改欄位或上下架（`status`）；改教練或教室會同步未來 open 場次。不刪除課程。"""
    return service.update_course(request.app.state.engine, request.app.state.clock, course_id, body)
