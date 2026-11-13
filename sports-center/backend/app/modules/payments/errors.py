"""payments 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "ALREADY_PAID": ErrorSpec(409, "此項目已付款"),
    }
)
