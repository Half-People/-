"""領域層：價目、模型與報價計算。

此套件不允許 import socket、sqlite3、webui 或任何框架，以維持純計算與可測試性。
"""

from .catalog import (
    ADDONS,
    CONTENT_LEVELS,
    PLANS,
    QUANTITIES,
    SITE_TYPES,
    STYLES,
)
from .engine import build_quote, format_money, parse_request
from .errors import QuoteError
from .models import Quote, QuoteLine, QuoteRequest

__all__ = [
    "ADDONS",
    "CONTENT_LEVELS",
    "PLANS",
    "QUANTITIES",
    "SITE_TYPES",
    "STYLES",
    "Quote",
    "QuoteError",
    "QuoteLine",
    "QuoteRequest",
    "build_quote",
    "format_money",
    "parse_request",
]
