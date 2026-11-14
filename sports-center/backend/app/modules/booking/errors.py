"""booking 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "NO_PRICE_RULE": ErrorSpec(422, "此場地尚未設定價格"),
    }
)
