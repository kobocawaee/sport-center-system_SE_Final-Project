"""compliance 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "SUSPENDED": ErrorSpec(422, "您目前被停權，期間無法預約與報名"),
    }
)
