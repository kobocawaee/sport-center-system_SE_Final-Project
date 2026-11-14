"""booking 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "NO_PRICE_RULE": ErrorSpec(422, "此場地尚未設定價格"),
        "PRICE_RULE_EXISTS": ErrorSpec(409, "同場地、同時段類型、同生效日已有價格規則"),
        "OUT_OF_WINDOW": ErrorSpec(422, "使用日不在可預約的範圍內"),
        "PAST_EFFECTIVE_DATE": ErrorSpec(422, "生效日不可早於今天"),
    }
)
