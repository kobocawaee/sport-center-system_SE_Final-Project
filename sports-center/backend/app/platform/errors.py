"""統一錯誤格式（AD-12）：`{"error": {"code", "message", "details"}}`。

慣例：
- Service 層只丟 `DomainError(code, details)`，不碰 HTTP；狀態碼與繁中訊息由註冊表依 `code` 查出。
- 各模組在 `modules/<name>/errors.py` 以 `register_errors({...})` 註冊自己的 code，
  並由 `app/main.py` 匯入該檔（匯入即註冊）。`code` 為 UPPER_SNAKE，前端依 `code` 分支，不比對 `message`。
- 狀態碼：400 格式錯誤、401 未登入、403 無權限、404 不存在、409 衝突、422 違反商業規則。

範例（modules/booking/errors.py）::

    register_errors({
        "RESERVATION_OVERLAP": ErrorSpec(409, "該時段已被預約"),
    })
"""
import logging
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


@dataclass(frozen=True)
class ErrorSpec:
    status: int
    message: str


_REGISTRY: dict[str, ErrorSpec] = {}


def register_errors(specs: dict[str, ErrorSpec]) -> None:
    """註冊錯誤碼。重複註冊相同內容視為無動作；內容不同則拋錯，避免兩個模組搶同一個 code。"""
    for code, spec in specs.items():
        existing = _REGISTRY.get(code)
        if existing is not None and existing != spec:
            raise ValueError(f"錯誤碼 {code} 已以不同內容註冊")
        _REGISTRY[code] = spec


register_errors(
    {
        "VALIDATION_ERROR": ErrorSpec(400, "請求格式不正確"),
        "UNAUTHENTICATED": ErrorSpec(401, "請先登入"),
        "INVALID_CREDENTIALS": ErrorSpec(401, "帳號或密碼錯誤"),
        "FORBIDDEN": ErrorSpec(403, "沒有權限執行此操作"),
        "NOT_FOUND": ErrorSpec(404, "找不到指定的資源"),
        "METHOD_NOT_ALLOWED": ErrorSpec(405, "不支援此請求方法"),
        # 其他 Starlette 4xx（如 413、429）：狀態碼取自原例外，此處的 400 僅為預設值
        "HTTP_ERROR": ErrorSpec(400, "請求無法處理"),
        "INTERNAL_ERROR": ErrorSpec(500, "系統發生錯誤，請稍後再試"),
    }
)


class DomainError(Exception):
    """領域錯誤。`details` 一律為物件（無內容時 `{}`）。"""

    def __init__(
        self, code: str, details: dict[str, Any] | None = None, headers: dict[str, str] | None = None
    ):
        super().__init__(code)
        self.code = code
        self.details = details or {}
        self.headers = headers  # 例如 429 的 Retry-After


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any]


class ErrorResponse(BaseModel):
    """所有錯誤回應的格式（出現在 OpenAPI，供前端產生型別）。"""

    error: ErrorBody


def _response(
    code: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    status: int | None = None,
):
    spec = _REGISTRY[code]
    body = {"error": {"code": code, "message": spec.message, "details": details or {}}}
    return JSONResponse(status_code=status or spec.status, content=body, headers=headers)


async def _domain_error(request: Request, exc: DomainError):
    if exc.code not in _REGISTRY:
        logger.error("未註冊的錯誤碼：%s", exc.code)
        return _response("INTERNAL_ERROR")
    return _response(exc.code, exc.details, headers=exc.headers)


async def _validation_error(request: Request, exc: RequestValidationError):
    # 只回欄位名稱與原因，不回輸入值（可能含密碼）
    fields = [
        {"field": ".".join(str(p) for p in err["loc"][1:]) or str(err["loc"][0]), "reason": err["msg"]}
        for err in exc.errors()
    ]
    return _response("VALIDATION_ERROR", {"fields": fields})


_HTTP_CODES = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
_PASSTHROUGH_HEADERS = ("Allow", "Retry-After")


async def _http_error(request: Request, exc: StarletteHTTPException):
    """對應表內的狀態碼用專屬 code；其餘 4xx 回 HTTP_ERROR、5xx 回 INTERNAL_ERROR，皆保留原狀態碼。"""
    status = exc.status_code
    if status in _HTTP_CODES:
        code, out_status = _HTTP_CODES[status], None
    elif 400 <= status < 500:
        code, out_status = "HTTP_ERROR", status
    elif 500 <= status < 600:
        code, out_status = "INTERNAL_ERROR", status
    else:
        code, out_status = "INTERNAL_ERROR", None
    headers = {k: exc.headers[k] for k in _PASSTHROUGH_HEADERS if exc.headers and k in exc.headers} or None
    return _response(code, headers=headers, status=out_status)


def unhandled_response(exc: BaseException) -> JSONResponse:
    """記錄未處理例外並回統一格式 500（不洩漏例外內容）。須在 request_id 仍有效時呼叫，日誌才帶得到。"""
    logger.error("未處理例外", exc_info=exc)
    return _response("INTERNAL_ERROR")


async def _unhandled(request: Request, exc: Exception):
    # 後備：中介層之外（如中介層本身出錯）的未處理例外
    return unhandled_response(exc)


def _is_auto_validation_422(resp: dict | None) -> bool:
    content = (resp or {}).get("content") or {}
    ref = (content.get("application/json") or {}).get("schema", {}).get("$ref", "")
    return ref.endswith("/HTTPValidationError")


def _patch_openapi(app: FastAPI) -> None:
    """FastAPI 自動產生的驗證 422（引用 HTTPValidationError）改成 400 ErrorResponse；
    模組以 `responses=` 明確宣告的 422（商業規則）原樣保留。"""
    original = app.openapi

    def custom() -> dict:
        if app.openapi_schema:
            return app.openapi_schema
        schema = original()
        schemas = schema.setdefault("components", {}).setdefault("schemas", {})
        for name in ("HTTPValidationError", "ValidationError"):
            schemas.pop(name, None)
        err_ref = {"$ref": "#/components/schemas/ErrorResponse"}
        for methods in schema.get("paths", {}).values():
            for op in methods.values():
                responses = op.get("responses", {})
                if _is_auto_validation_422(responses.get("422")):
                    del responses["422"]
                    responses["400"] = {
                        "description": "請求格式錯誤（VALIDATION_ERROR）",
                        "content": {"application/json": {"schema": err_ref}},
                    }
        schemas["ErrorResponse"] = ErrorResponse.model_json_schema(ref_template="#/components/schemas/{model}")
        body_schema = schemas["ErrorResponse"].pop("$defs", {})
        schemas.update(body_schema)
        return schema

    app.openapi = custom


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unhandled)
    _patch_openapi(app)
