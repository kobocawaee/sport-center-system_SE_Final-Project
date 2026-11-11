"""規則參數讀取層。每次呼叫都讀資料庫、不快取，參數改了同一呼叫即回新值。

只做讀取；寫入、範圍檢查與異動紀錄屬於 Story 9.2。
"""
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session


class RuleParameterNotFound(Exception):
    """key 不存在。屬程式錯誤（寫錯 key），不是 DomainError。"""

    def __init__(self, key: str):
        super().__init__(f"規則參數不存在：{key}")
        self.key = key


class RuleParams:
    def __init__(self, session: Session):
        self._session = session

    def get(self, key: str) -> int | Decimal | str:
        row = self._session.execute(
            text("SELECT param_value, value_type FROM rule_parameter WHERE param_key = :k"),
            {"k": key},
        ).one_or_none()
        if row is None:
            raise RuleParameterNotFound(key)
        value, value_type = row
        if value_type == "int":
            return int(value)
        if value_type == "decimal":
            return Decimal(value)
        if value_type == "text":
            return value
        raise ValueError(f"規則參數 {key} 的 value_type 未知：{value_type}")
