"""identity 模組的錯誤碼。"""
from app.platform.errors import ErrorSpec, register_errors

register_errors(
    {
        "FIELD_NOT_EDITABLE": ErrorSpec(422, "姓名與生日不可自行修改，請洽櫃檯"),
        "EMAIL_TAKEN": ErrorSpec(409, "此 Email 已被註冊"),
        "WEAK_PASSWORD": ErrorSpec(422, "密碼須為 8～128 碼，且須包含英文字母與數字"),
        "WRONG_OLD_PASSWORD": ErrorSpec(422, "目前的密碼不正確"),
        "ACCOUNT_DISABLED": ErrorSpec(403, "此帳號已停用"),
        "TOO_MANY_ATTEMPTS": ErrorSpec(429, "嘗試次數過多，請稍後再試"),
    }
)
