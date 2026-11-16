"""payments 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "ALREADY_PAID": ErrorSpec(409, "此項目已付款"),
        "INVALID_REFUND_AMOUNT": ErrorSpec(422, "退款金額必須大於 0"),
        "NO_PAYMENT_TO_REFUND": ErrorSpec(422, "此項目沒有可退款的付款紀錄"),
        "REFUND_EXCEEDS_PAYMENT": ErrorSpec(422, "退款金額超過已付金額"),
        "IDEMPOTENCY_KEY_REQUIRED": ErrorSpec(400, "缺少 Idempotency-Key 標頭"),
        "IDEMPOTENCY_KEY_REUSED": ErrorSpec(409, "此 Idempotency-Key 已用於不同的付款請求"),
    }
)
