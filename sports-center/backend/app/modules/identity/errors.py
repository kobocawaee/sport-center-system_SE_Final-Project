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
        "USERNAME_TAKEN": ErrorSpec(409, "此員工帳號已存在"),
        "LAST_ADMIN": ErrorSpec(422, "至少需保留一位啟用中的系統管理員"),
        "FILE_TOO_LARGE": ErrorSpec(422, "檔案超過 5 MB"),
        "FILE_TYPE_NOT_ALLOWED": ErrorSpec(422, "僅接受 JPG、PNG 或 PDF 檔"),
        "APPLICATION_PENDING": ErrorSpec(409, "您已有一筆審核中的申請"),
        "REASON_REQUIRED": ErrorSpec(422, "駁回時須填寫原因"),
        "ALREADY_REVIEWED": ErrorSpec(409, "此申請已被審核過"),
        "INVALID_TARGET_CATEGORY": ErrorSpec(422, "不能申請目前的身分別或一般身分別"),
    }
)
