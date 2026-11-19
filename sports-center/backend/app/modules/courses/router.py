from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from app.modules.courses import service
from app.modules.courses.schemas import (
    CancelEnrollmentOut,
    CoachSessionOut,
    CourseCreate,
    CourseOut,
    CourseUpdate,
    MyEnrollmentOut,
    RollCallIn,
    RollCallOut,
    RosterOut,
    SessionCreate,
    SessionFilter,
    SessionOut,
    WaitlistOut,
)
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows, require

router = APIRouter(prefix="/courses", tags=["courses"])
sessions_router = APIRouter(prefix="/sessions", tags=["courses"])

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


_SESSION_ERRORS = {
    422: {"model": ErrorResponse, "description": "OUTSIDE_OPENING_HOURS／SLOT_IN_PAST"},
    409: {"model": ErrorResponse, "description": "COURSE_SCHEDULE_CONFLICT：同教室或同教練時段重疊（details.sessions）"},
}


@router.post(
    "/{course_id}/sessions",
    status_code=201,
    response_model=SessionOut,
    responses={
        **_AUTH,
        **_SESSION_ERRORS,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：時間格式不正確或結束不晚於開始"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：課程不存在"},
    },
)
def create_session(
    course_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: SessionCreate,
    request: Request,
    _: Principal = Depends(require("manage_course")),
):
    """為課程排定場次（教室、教練取自課程）；時間沒帶時區視為台北時間。"""
    return service.create_session(request.app.state.engine, request.app.state.clock, course_id, body)


def require_session_viewer(principal: Principal = Depends(require_principal)) -> Principal:
    """場次清單的身分檢查：具 manage_course 或 enroll 才放行，否則 403（先於參數驗證）。
    不掛權限鍵（一個端點不掛多個權限鍵）；分支由 Service 用 `allows()` 決定。"""
    if not (allows(principal, "manage_course") or allows(principal, "enroll")):
        raise DomainError("FORBIDDEN")
    return principal


@sessions_router.get(
    "",
    response_model=list[SessionOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員也無 manage_course 權限"},
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：參數格式不正確"},
    },
)
def list_sessions(
    request: Request,
    principal: Principal = Depends(require_session_viewer),
    status: SessionFilter | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    course_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
):
    """場次清單。manage_course：全部場次（`status`：open＝開課且未結束、cancelled＝停課、ended＝已結束）並附報名、候補、待繳費人數；
    會員：只列課程上架、開課且尚未開始的場次，含剩餘名額與實付金額，篩選參數無效。"""
    return service.list_sessions(
        request.app.state.engine, request.app.state.clock, principal,
        status=status, date_from=date_from, date_to=date_to, course_id=course_id,
    )


@sessions_router.post(
    "/{session_id}/cancel",
    response_model=SessionOut,
    responses={
        **_AUTH,
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場次不存在"},
        409: {"model": ErrorResponse, "description": "SESSION_ALREADY_CANCELLED／SESSION_ENROLLMENT_CHANGED（停課過程中報名有變動）"},
        422: {"model": ErrorResponse, "description": "SESSION_STARTED：場次已開始，無法停課"},
    },
)
def cancel_session(
    session_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    request: Request,
    principal: Principal = Depends(require("manage_course")),
):
    """停課：場次改為 cancelled，同交易取消有效報名、已報名者全額退款並通知會員。"""
    return service.cancel_session(request.app.state.engine, request.app.state.clock, principal, session_id)


@sessions_router.post(
    "/{session_id}/waitlist",
    response_model=WaitlistOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場次不存在"},
        409: {"model": ErrorResponse, "description": "ALREADY_ENROLLED：已有有效報名"},
        422: {
            "model": ErrorResponse,
            "description": "SUSPENDED／COURSE_INACTIVE／SESSION_NOT_OPEN／SESSION_STARTED／SESSION_NOT_FULL（還有名額）／"
            "WAITLIST_CLOSED（距開始已在截止小時內，details.waitlist_cutoff_hours）",
        },
    },
)
def join_waitlist(
    session_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    request: Request,
    principal: Principal = Depends(require("enroll")),
):
    """額滿場次加入候補：不付款，建立 waitlisted 報名並回候補順位。"""
    return service.join_waitlist(request.app.state.engine, request.app.state.clock, principal, session_id)


enrollments_router = APIRouter(prefix="/enrollments", tags=["enrollments"])


@enrollments_router.get(
    "/me",
    response_model=list[MyEnrollmentOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：員工（僅會員可查詢）"},
    },
)
def list_my_enrollments(request: Request, principal: Principal = Depends(require("enroll"))):
    """本人的報名紀錄，依場次開始時間由新到舊。候補附即時順位；待繳費附期限與 server_now；已報名附可退金額。"""
    return service.list_my_enrollments(request.app.state.engine, request.app.state.clock, principal)


@enrollments_router.post(
    "/{enrollment_id}/cancel",
    response_model=CancelEnrollmentOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：員工（僅會員可取消報名）"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：報名不存在，或取消他人的報名"},
        422: {
            "model": ErrorResponse,
            "description": "ENROLLMENT_NOT_CANCELLABLE（已取消、已出席、缺席；重複送出亦同）／SESSION_STARTED（場次已開始）",
        },
    },
)
def cancel_enrollment(
    enrollment_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    request: Request,
    principal: Principal = Depends(require("enroll")),
):
    """會員取消本人的報名。已報名者依「開始前 24 小時（含）」全額退款，否則取消但不退款；候補與待繳費無退款。
    不需 Idempotency-Key：重複送出時狀態已是 cancelled，回 ENROLLMENT_NOT_CANCELLABLE，不會重複退款。"""
    return service.cancel_enrollment(request.app.state.engine, request.app.state.clock, principal, enrollment_id)


coach_router = APIRouter(prefix="/coach", tags=["courses"])


@coach_router.get(
    "/sessions",
    response_model=list[CoachSessionOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 view_own_schedule 權限"},
    },
)
def coach_sessions(request: Request, principal: Principal = Depends(require("view_own_schedule"))):
    """教練本人的課表：未停課、今天（台北）起的授課場次，附已報名、名額、候補人數。"""
    return service.list_coach_sessions(request.app.state.engine, request.app.state.clock, principal)


@sessions_router.get(
    "/{session_id}/roster",
    response_model=RosterOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 view_roster 權限"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場次不存在，或不是本人授課"},
    },
)
def session_roster(
    session_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    request: Request,
    principal: Principal = Depends(require("view_roster")),
):
    """場次報名名單（已報名、已出席、缺席；會員編號、姓名）與人數摘要；僅授課教練本人。"""
    return service.get_roster(request.app.state.engine, request.app.state.clock, principal, session_id)


@sessions_router.post(
    "/{session_id}/roll-call",
    response_model=RollCallOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 take_attendance 權限"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場次不存在、不是本人授課，或報名不屬於此場次"},
        422: {
            "model": ErrorResponse,
            "description": "ROLL_CALL_NOT_OPEN（開始前 30 分鐘前）／ROLL_CALL_CLOSED（開始日當天之後）／"
            "SESSION_NOT_OPEN（已停課）／ENROLLMENT_NOT_ROLLCALLABLE（報名不是已報名、出席、缺席；整筆回滾）",
        },
    },
)
def roll_call(
    session_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: RollCallIn,
    request: Request,
    principal: Principal = Depends(require("take_attendance")),
):
    """教練點名：逐筆標出席或缺席；缺席同交易記違規，當日內缺席改出席則撤銷該筆違規（原因「點名更正」）。"""
    marks = [m.model_dump() for m in body.marks]
    return service.roll_call(request.app.state.engine, request.app.state.clock, principal, session_id, marks)
