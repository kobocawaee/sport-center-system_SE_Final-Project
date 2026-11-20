"""rules 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "RULE_PARAMETER_OUT_OF_RANGE": ErrorSpec(422, "數值超出允許範圍"),
    }
)
