"""身分別申請：上傳與下載證明文件（Story 2.6）、待審清單與審核（Story 2.7）。"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.modules.identity import service
from app.modules.identity.schemas import ApplicationReview, CategoryApplicationOut, PendingApplicationOut
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows, require
from app.platform.storage import HEAD_BYTES, MAX_FILE_BYTES, detect_extension

router = APIRouter(tags=["category-applications"])

# 整個請求本文的上限：檔案上限加上 multipart 欄位與分隔線的額外空間。超過就停止讀取，不信任 Content-Length。
_BODY_LIMIT = MAX_FILE_BYTES + 64 * 1024
# 證明文件以 inline 提供（圖片內嵌預覽、PDF 於新分頁開啟，EXPERIENCE.md「證明文件預覽」）。
# 安全標頭已在真實 Chrome 157 驗證：PDF 新分頁能開、`<img>` 能內嵌。
# 刻意不加 `Content-Security-Policy: sandbox`：它對 inline PDF 的相容性在各瀏覽器版本間不一致（歷史上 Chrome 會擋下
# 內建 PDF 檢視器），而 Content-Type 已依驗證過的副檔名決定且有 nosniff，不會被當 HTML 執行，收益有限。
_NO_STORE = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def _invalid(field: str, reason: str) -> DomainError:
    return DomainError("VALIDATION_ERROR", {"fields": [{"field": field, "reason": reason}]})


async def _parse_upload(request: Request) -> tuple[str, str, bytes]:
    """邊讀邊計算本文大小，超過上限立即停止並回 FILE_TOO_LARGE；回傳 (category, 副檔名, 檔案內容)。"""
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise _invalid("file", "須以 multipart/form-data 上傳")

    async def limited():
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > _BODY_LIMIT:
                raise DomainError("FILE_TOO_LARGE")
            yield chunk

    try:
        form = await MultiPartParser(request.headers, limited(), max_files=1, max_fields=2, max_part_size=1024).parse()
    except MultiPartException:
        raise _invalid("file", "上傳格式不正確") from None
    try:
        category, upload = form.get("category"), form.get("file")
        if not isinstance(category, str):
            raise _invalid("category", "必填")
        if not isinstance(upload, UploadFile):
            raise _invalid("file", "必填")
        if (upload.size or 0) > MAX_FILE_BYTES:
            raise DomainError("FILE_TOO_LARGE")
        await upload.seek(0)
        ext = detect_extension(upload.filename, await upload.read(HEAD_BYTES))
        await upload.seek(0)
        return category, ext, await upload.read()
    finally:
        await form.close()


@router.post(
    "/category-applications",
    status_code=201,
    response_model=CategoryApplicationOut,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["category", "file"],
                        "properties": {
                            "category": {"type": "string", "enum": ["senior", "disabled", "local_resident"]},
                            "file": {"type": "string", "format": "binary"},
                        },
                    }
                }
            },
        }
    },
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：缺欄位或不是 multipart"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員"},
        409: {"model": ErrorResponse, "description": "APPLICATION_PENDING：已有審核中的申請"},
        422: {"model": ErrorResponse, "description": "FILE_TOO_LARGE／FILE_TYPE_NOT_ALLOWED／INVALID_TARGET_CATEGORY"},
    },
)
async def create_application(request: Request, principal: Principal = Depends(require("edit_profile"))):
    """會員申請長者、身心障礙或在地居民身分別（multipart：`category`、`file`）。審核前身分別不變。"""
    category, ext, data = await _parse_upload(request)
    row = await run_in_threadpool(
        service.create_application,
        request.app.state.engine,
        request.app.state.clock,
        principal,
        request.app.state.settings.storage_root,
        category,
        ext,
        data,
    )
    return row


@router.get(
    "/category-applications/{application_id}/certificate",
    response_class=FileResponse,
    responses={
        200: {"content": {"application/pdf": {}, "image/png": {}, "image/jpeg": {}}, "description": "證明文件（不可快取）"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：員工但無 review_category 權限"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：不存在，或不是自己的申請"},
    },
)
def download_certificate(
    application_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    request: Request,
    principal: Principal = Depends(require_principal),
):
    """會員下載自己的證明文件；具 `review_category` 的工作人員可下載全部。回應不可被快取。"""
    if principal.kind == "staff" and not allows(principal, "review_category"):
        raise DomainError("FORBIDDEN")
    path, media_type = service.get_certificate(
        request.app.state.engine,
        request.app.state.clock,
        principal,
        request.app.state.settings.storage_root,
        application_id,
    )
    # inline 並帶檔名（另存時有副檔名）；副檔名取自儲存時驗證過的檔案
    return FileResponse(
        path,
        media_type=media_type,
        filename=f"certificate-{application_id}{path.suffix}",
        content_disposition_type="inline",
        headers=_NO_STORE,
    )


@router.get(
    "/category-applications",
    response_model=list[PendingApplicationOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 review_category 權限"},
    },
)
def list_applications(
    request: Request,
    status: Annotated[Literal["pending"], Query()] = "pending",
    _: Principal = Depends(require("review_category")),
):
    """待審清單（目前只支援 `status=pending`）：會員編號、姓名、目前身分別、申請身分別、申請時間，由舊到新。"""
    return service.list_pending_applications(request.app.state.engine, request.app.state.clock)


@router.post(
    "/category-applications/{application_id}/review",
    response_model=CategoryApplicationOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 review_category 權限"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：申請不存在"},
        409: {"model": ErrorResponse, "description": "ALREADY_REVIEWED：已被審核過（含並行時輸給另一位）"},
        422: {"model": ErrorResponse, "description": "REASON_REQUIRED：駁回但原因為空"},
    },
)
def review_application(
    application_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: ApplicationReview,
    request: Request,
    principal: Principal = Depends(require("review_category")),
):
    """核准（會員身分別立即更新）或駁回（`reason` 必填）。記錄審核員工與時間。"""
    return service.review_application(
        request.app.state.engine, request.app.state.clock, principal, application_id, body
    )
