"""領域模型。

`QuoteRequest` 是「輸入」，`Quote` 是「輸出」，兩者都只做資料搬運與序列化，
不含任何規則；規則集中在 `engine`。
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class QuoteRequest:
    """一份正規化後的需求規格。"""

    base: str
    types: tuple[str, ...] = ()
    style: str = "minimal"
    content: str = "self"
    options: tuple[str, ...] = ()
    extra_areas: int = 0
    languages: int = 1
    host_years: int = 1
    domain_years: int = 0
    extra_pre_changes: int = 0
    extra_post_changes: int = 0
    source_code: bool = False
    sensitive: bool = False

    def to_dict(self) -> dict:
        return {
            "base": self.base,
            "types": list(self.types),
            "style": self.style,
            "content": self.content,
            "options": list(self.options),
            "extra_areas": self.extra_areas,
            "languages": self.languages,
            "host_years": self.host_years,
            "domain_years": self.domain_years,
            "extra_pre_changes": self.extra_pre_changes,
            "extra_post_changes": self.extra_post_changes,
            "source_code": self.source_code,
            "sensitive": self.sensitive,
        }


@dataclass(frozen=True)
class QuoteLine:
    """報價單的一列。一次性與經常性費用共用這個結構。"""

    name: str
    qty: float
    unit: str
    unit_price: int
    detail: str = ""
    note: str = ""

    @property
    def amount(self) -> int:
        return int(round(self.qty * self.unit_price))

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "detail": self.detail,
            "qty": self.qty,
            "unit": self.unit,
            "unit_price": self.unit_price,
            "amount": self.amount,
            "note": self.note,
        }


@dataclass
class Quote:
    """一張完整的報價單。"""

    currency: str
    created_at: str
    base: dict
    items: list[QuoteLine] = field(default_factory=list)
    recurring_items: list[QuoteLine] = field(default_factory=list)
    period_months: int = 0
    warnings: list[str] = field(default_factory=list)
    request: QuoteRequest | None = None
    quote_id: int | None = None

    @property
    def one_time_total(self) -> int:
        return sum(line.amount for line in self.items)

    @property
    def recurring_total(self) -> int:
        return sum(line.amount for line in self.recurring_items)

    @property
    def first_period_total(self) -> int:
        return self.one_time_total + self.recurring_total

    def to_dict(self) -> dict:
        payload: dict[str, Any] = {
            "currency": self.currency,
            "created_at": self.created_at,
            "base": self.base,
            "items": [line.to_dict() for line in self.items],
            "recurring_items": [line.to_dict() for line in self.recurring_items],
            "one_time_total": self.one_time_total,
            "recurring_total": self.recurring_total,
            "first_period_total": self.first_period_total,
            "period_months": self.period_months,
            "warnings": list(self.warnings),
            "spec": self.request.to_dict() if self.request else {},
        }
        if self.quote_id is not None:
            payload["quote_id"] = self.quote_id
        return payload
