class CliError(Exception):
    """命令列的規則錯誤（非 DomainError）：訊息直接給操作者看，不得含密碼。"""
