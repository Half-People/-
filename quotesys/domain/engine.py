"""報價引擎：把需求規格轉成報價單。

本模組是純計算，不讀檔、不連網、不碰資料庫，因此可以直接用單元測試鎖住每一條
金額規則。對外只有兩個入口：

- `parse_request(spec)`：驗證並正規化輸入，問題一次收集後丟 `QuoteError`。
- `build_quote(spec)`：回傳可直接序列化成 JSON 的報價單 dict。
"""

from datetime import datetime

from . import catalog
from .errors import QuoteError
from .models import Quote, QuoteLine, QuoteRequest

WARNING_ESTIMATE = "此為估算起價，實際金額依需求、內容與工期調整。"
WARNING_STARTING_PRICE = "標示「起」的項目為起價，需洽談後確認。"
WARNING_SOLO_IGNORED = "單獨服務不含切版與上線，其他加購已忽略。"
WARNING_TRANSLATION = "多語系僅含頁面與切換，翻譯費另計。"
WARNING_SOURCE_CODE = "加購源代碼後，不再贈送方案內含的主機年數。"
WARNING_SENSITIVE = "敏感內容的主機與維護費用加倍，且不保證網站能長久穩定運作。"


def format_money(amount) -> str:
    return f"NT$ {int(amount):,}"


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- 輸入驗證


def _as_int(value, field, default, problems, low, high):
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        problems.append(f"{field} 必須是整數")
        return default
    if value < low or value > high:
        problems.append(f"{field} 必須介於 {low} 到 {high} 之間")
        return default
    return value


def _as_bool(value, field, problems):
    if value is None:
        return False
    if not isinstance(value, bool):
        problems.append(f"{field} 必須是 true 或 false")
        return False
    return value


def _as_codes(value, field, table, problems):
    """字串或字串陣列 → 去重後的代碼清單，同時檢查未知代碼。"""
    if value is None:
        return ()
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        problems.append(f"{field} 必須是字串或字串陣列")
        return ()
    codes: list[str] = []
    for code in value:
        if code not in table:
            problems.append(f"{field} 含未知項目：{code}")
        elif code not in codes:
            codes.append(code)
    return tuple(codes)


def parse_request(spec) -> QuoteRequest:
    """驗證 spec 並回傳正規化後的 `QuoteRequest`；有問題時丟 `QuoteError`。"""
    if not isinstance(spec, dict):
        raise QuoteError(["spec 必須是 JSON 物件"])

    problems: list[str] = []
    base_code = spec.get("base")
    if base_code not in catalog.PLANS:
        raise QuoteError([f"base 必須是以下之一：{'、'.join(catalog.PLANS)}"])
    plan = catalog.PLANS[base_code]

    types = _as_codes(spec.get("types"), "types", catalog.SITE_TYPES, problems)
    options = _as_codes(spec.get("options"), "options", catalog.ADDONS, problems)

    style = spec.get("style", "minimal")
    if style not in catalog.STYLES:
        problems.append(f"style 含未知項目：{style}")

    content = spec.get("content", "self")
    if content not in catalog.CONTENT_LEVELS:
        problems.append(f"content 含未知項目：{content}")

    extra_areas = _as_int(spec.get("extra_areas"), "extra_areas", 0, problems, 0, catalog.MAX_EXTRA_AREAS)
    languages = _as_int(spec.get("languages"), "languages", 1, problems, 1, catalog.MAX_LANGUAGES)
    host_years = _as_int(
        spec.get("host_years"), "host_years", plan.min_host_years, problems, 0, catalog.MAX_HOST_YEARS
    )
    domain_years = _as_int(spec.get("domain_years"), "domain_years", 0, problems, 0, catalog.MAX_DOMAIN_YEARS)
    pre_changes = _as_int(
        spec.get("extra_pre_changes"), "extra_pre_changes", 0, problems, 0, catalog.MAX_EXTRA_CHANGES
    )
    post_changes = _as_int(
        spec.get("extra_post_changes"), "extra_post_changes", 0, problems, 0, catalog.MAX_EXTRA_CHANGES
    )
    source_code = _as_bool(spec.get("source_code"), "source_code", problems)
    sensitive = _as_bool(spec.get("sensitive"), "sensitive", problems)

    if plan.solo:
        # 單獨服務不切版、不上線，其他選項一律忽略，因此不驗證。
        request = QuoteRequest(base=base_code, host_years=0)
        if problems:
            raise QuoteError(problems)
        return request

    if not types:
        problems.append("請至少選擇一種網站類型（types）")

    if base_code == "basic":
        if "ecommerce" in types:
            problems.append("電商／購物網站僅適用標準版或進階版")
        for code in options:
            if catalog.ADDONS[code].get("requires") == "std_adv":
                problems.append(f"「{catalog.ADDONS[code]['name']}」僅適用標準版或進階版")
        if source_code:
            problems.append("源代碼加購僅適用標準版或進階版")
    for code in options:
        if catalog.ADDONS[code].get("requires") == "host" and host_years < 1:
            problems.append(f"「{catalog.ADDONS[code]['name']}」必須搭配主機代理")

    if problems:
        raise QuoteError(problems)

    return QuoteRequest(
        base=base_code,
        types=types,
        style=style,
        content=content,
        options=options,
        extra_areas=extra_areas,
        languages=languages,
        host_years=host_years,
        domain_years=domain_years,
        extra_pre_changes=pre_changes,
        extra_post_changes=post_changes,
        source_code=source_code,
        sensitive=sensitive,
    )


# --------------------------------------------------------------------------- 計算


def _addon_line(base_code: str, code: str, item: dict) -> QuoteLine:
    price, discount_note = catalog.discounted_price(base_code, item)
    notes = [discount_note] if discount_note else []
    if item.get("note"):
        notes.append(item["note"])
    if price == 0:
        notes.append("免費")
    return QuoteLine(
        name=item["name"],
        qty=1,
        unit=item.get("unit", ""),
        unit_price=price,
        detail=code,
        note="；".join(notes),
    )


def _quantity_line(base_code: str, key: str, qty: int) -> QuoteLine:
    item = catalog.QUANTITIES[key]
    price, discount_note = catalog.discounted_price(base_code, item)
    return QuoteLine(
        name=item["name"],
        qty=qty,
        unit=item["unit"],
        unit_price=price,
        detail=f"qty:{key}",
        note=discount_note,
    )


def _build_solo(request: QuoteRequest, warnings: list[str]) -> Quote:
    plan = catalog.PLANS[request.base]
    return Quote(
        currency=catalog.CURRENCY,
        created_at=timestamp(),
        base={"code": plan.code, "name": plan.name, "price": plan.price, "desc": plan.description},
        items=[QuoteLine(name=plan.name, qty=1, unit="", unit_price=plan.price, detail="solo", note=plan.description)],
        recurring_items=[],
        period_months=0,
        warnings=warnings,
        request=QuoteRequest(base=plan.code, types=(), options=()),
    )


def build_quote(spec) -> dict:
    """依需求規格產生報價單（dict），不合法時丟 `QuoteError`。"""
    request = parse_request(spec)
    plan = catalog.PLANS[request.base]
    warnings = [WARNING_ESTIMATE]

    if plan.solo:
        if any(spec.get(key) for key in ("types", "options", "source_code", "sensitive")):
            warnings.append(WARNING_SOLO_IGNORED)
        return _build_solo(request, warnings).to_dict()

    host_years = request.host_years
    if host_years < plan.min_host_years:
        warnings.append(f"主機年數已依方案下限調整為 {plan.min_host_years} 年。")
        host_years = plan.min_host_years

    items = [QuoteLine(name=plan.name, qty=1, unit="", unit_price=plan.price, detail="base", note=plan.description)]

    for code in request.types:
        item = catalog.SITE_TYPES[code]
        price, discount_note = catalog.discounted_price(request.base, item)
        notes = [discount_note] if discount_note else []
        if item.get("note"):
            notes.append(item["note"])
        if price == 0:
            notes.append("免費")
        items.append(
            QuoteLine(
                name=item["name"],
                qty=1,
                unit="",
                unit_price=price,
                detail=f"type:{code}",
                note="；".join(notes),
            )
        )

    style_item = catalog.STYLES[request.style]
    if style_item["price"]:
        items.append(
            QuoteLine(name=style_item["name"], qty=1, unit="", unit_price=style_item["price"], detail="style", note="風格")
        )

    content_item = catalog.CONTENT_LEVELS[request.content]
    if content_item["price"]:
        items.append(
            QuoteLine(
                name=content_item["name"],
                qty=1,
                unit="",
                unit_price=content_item["price"],
                detail="content",
                note=content_item.get("note", ""),
            )
        )

    items.extend(_addon_line(request.base, code, catalog.ADDONS[code]) for code in request.options)

    if request.extra_areas:
        items.append(_quantity_line(request.base, "extra_area", request.extra_areas))

    extra_languages = max(0, request.languages - 1)
    if extra_languages:
        items.append(_quantity_line(request.base, "language", extra_languages))

    if request.extra_pre_changes:
        items.append(_quantity_line(request.base, "extra_pre_change", request.extra_pre_changes))

    if request.extra_post_changes:
        items.append(_quantity_line(request.base, "extra_post_change", request.extra_post_changes))

    if request.source_code:
        items.append(
            QuoteLine(
                name="源代碼",
                qty=1,
                unit="／整份",
                unit_price=catalog.SOURCE_CODE_PRICE,
                detail="source_code",
                note="僅標準版／進階版；不再贈送方案內含主機年數",
            )
        )
        warnings.append(WARNING_SOURCE_CODE)

    if request.sensitive:
        items.append(
            QuoteLine(
                name="含敏感訊息內容",
                qty=1,
                unit="",
                unit_price=catalog.SENSITIVE_PRICE,
                detail="sensitive",
                note="主機與維護費用加倍，不保證長期穩定",
            )
        )
        warnings.append(WARNING_SENSITIVE)

    # ---- 經常性費用 ----
    gift_years = (
        catalog.ADV_GIFT_YEARS
        if (request.base == "adv" and host_years >= catalog.ADV_GIFT_THRESHOLD)
        else 0
    )
    free_host_years = 0 if request.source_code else plan.free_host_years
    paid_host_years = max(0, host_years - free_host_years - gift_years)
    host_rate = catalog.HOST_PER_YEAR * (2 if request.sensitive else 1)
    maintenance_rate = (
        catalog.MAINTENANCE_BASIC_PER_MONTH if request.base == "basic" else catalog.MAINTENANCE_OTHER_PER_MONTH
    ) * (2 if request.sensitive else 1)
    maintenance_months = 12 * host_years
    free_domain_years = plan.free_domain_years
    paid_domain_years = max(0, request.domain_years - free_domain_years)

    host_note = f"方案含 {free_host_years} 年" + (f"，活動贈送 {gift_years} 年" if gift_years else "")
    recurring_items = [
        QuoteLine(name="主機代理", qty=paid_host_years, unit=" 年", unit_price=host_rate, detail="host", note=host_note),
        QuoteLine(
            name="每月維護",
            qty=maintenance_months,
            unit=" 個月",
            unit_price=maintenance_rate,
            detail="maintenance",
            note=f"{maintenance_rate:,}／月 × {maintenance_months} 個月",
        ),
    ]
    if request.domain_years:
        recurring_items.append(
            QuoteLine(
                name="自訂網域",
                qty=paid_domain_years,
                unit=" 年",
                unit_price=catalog.DOMAIN_PER_YEAR,
                detail="domain",
                note=f"方案含 {free_domain_years} 年" if free_domain_years else "",
            )
        )

    if gift_years:
        warnings.append(f"進階版主機滿 {catalog.ADV_GIFT_THRESHOLD} 年，贈送 {gift_years} 年。")
    if request.languages > 1:
        warnings.append(WARNING_TRANSLATION)
    if any("起" in (line.unit + line.note) for line in items):
        warnings.append(WARNING_STARTING_PRICE)

    quote = Quote(
        currency=catalog.CURRENCY,
        created_at=timestamp(),
        base={"code": plan.code, "name": plan.name, "price": plan.price, "desc": plan.description},
        items=items,
        recurring_items=recurring_items,
        period_months=maintenance_months,
        warnings=warnings,
        request=QuoteRequest(
            base=request.base,
            types=request.types,
            style=request.style,
            content=request.content,
            options=request.options,
            extra_areas=request.extra_areas,
            languages=request.languages,
            host_years=host_years,
            domain_years=request.domain_years,
            extra_pre_changes=request.extra_pre_changes,
            extra_post_changes=request.extra_post_changes,
            source_code=request.source_code,
            sensitive=request.sensitive,
        ),
    )
    return quote.to_dict()
