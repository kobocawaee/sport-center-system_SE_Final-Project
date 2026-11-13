"""payments 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "ALREADY_PAID": ErrorSpec(409, "此項目已付款"),
        "IDEMPOTENCY_KEY_REQUIRED": ErrorSpec(400, "缺少 Idempotency-Key 標頭"),
        "IDEMPOTENCY_KEY_REUSED": ErrorSpec(409, "此 Idempotency-Key 已用於不同的付款請求"),
    }
)
