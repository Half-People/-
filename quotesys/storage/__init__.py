"""儲存層：SQLite 存取。

只處理三張表（qa / quotes / chat）與統計查詢，不含業務規則。
"""

from .database import Database

__all__ = ["Database"]
