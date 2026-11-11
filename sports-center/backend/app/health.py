from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.platform.db import check_connection

router = APIRouter()


@router.get("/health")
def health(request: Request):
    if check_connection(request.app.state.engine):
        return {"status": "ok", "db": "ok"}
    return JSONResponse(status_code=503, content={"status": "error", "db": "unavailable"})
