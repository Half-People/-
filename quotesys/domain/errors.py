"""領域錯誤。

`QuoteError` 會一次收集所有驗證問題，讓使用者不必修一項送一次。
"""

from typing import Iterable


class QuoteError(Exception):
    """需求規格不合法；`problems` 內含所有可修正的問題。"""

    def __init__(self, problems: Iterable[str]):
        self.problems = list(problems)
        super().__init__("；".join(self.problems))

    def to_dict(self) -> dict:
        return {"error": "quote_invalid", "problems": self.problems}
