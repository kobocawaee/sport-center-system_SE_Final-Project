from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.modules.rules import service
from app.modules.rules.schemas import RuleParameterIn, RuleParameterOut
from app.platform.auth import Principal
from app.platform.errors import ErrorResponse
from app.platform.permissions import require

router = APIRouter(prefix="/rule-parameters", tags=["rule-parameters"])

_ERRORS = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 manage_rule_params 權限"},
}


@router.get("", response_model=list[RuleParameterOut], responses=_ERRORS)
def list_rule_parameters(request: Request, _: Principal = Depends(require("manage_rule_params"))):
    """可調規則參數清單，含說明、允許範圍與生效方式。"""
    return service.list_parameters(request.app.state.engine, request.app.state.clock)


@router.put(
    "/{key}",
    response_model=RuleParameterOut,
    responses={
        **_ERRORS,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：value 不是數字"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：參數不存在"},
        422: {"model": ErrorResponse, "description": "RULE_PARAMETER_OUT_OF_RANGE：超出允許範圍"},
    },
)
def update_rule_parameter(
    key: str, body: RuleParameterIn, request: Request, principal: Annotated[Principal, Depends(require("manage_rule_params"))]
):
    """修改規則參數；生效方式見回傳的 `effect`（只影響之後建立的交易，或立即生效）。寫入與異動紀錄同一交易。"""
    return service.update_parameter(request.app.state.engine, request.app.state.clock, key, body.value, principal.id)
