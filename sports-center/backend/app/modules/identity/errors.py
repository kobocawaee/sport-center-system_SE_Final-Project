"""identity 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "EMAIL_TAKEN": ErrorSpec(409, "此 Email 已被註冊"),
        "WEAK_PASSWORD": ErrorSpec(422, "密碼須為 8～128 碼，且須包含英文字母與數字"),
    }
)
