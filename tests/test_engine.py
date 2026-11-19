"""報價引擎測試：每一條金額規則都對應一個案例。"""

import unittest

from quotesys.domain import QuoteError, build_quote, format_money, parse_request
from quotesys.domain import catalog


def quote(spec):
    return build_quote(spec)


def line(quote_dict, name):
    for item in quote_dict["items"]:
        if item["name"] == name:
            return item
    return None


def recurring(quote_dict, name):
    for item in quote_dict["recurring_items"]:
        if item["name"] == name:
            return item
    return None


class BasicPlanTest(unittest.TestCase):
    def test_basic_minimal(self):
        result = quote({"base": "basic", "types": ["personal"]})
        self.assertEqual(result["base"]["price"], 3000)
        self.assertEqual(result["one_time_total"], 3000)
        self.assertEqual(result["first_period_total"], 6600)

    def test_basic_includes_free_host_year(self):
        result = quote({"base": "basic", "types": ["personal"]})
        host = recurring(result, "主機代理")
        self.assertEqual(host["qty"], 0)
        self.assertIn("1 年", host["note"])

    def test_basic_maintenance_is_300_per_month(self):
        result = quote({"base": "basic", "types": ["personal"]})
        maintenance = recurring(result, "每月維護")
        self.assertEqual(maintenance["unit_price"], 300)
        self.assertEqual(maintenance["qty"], 12)
        self.assertEqual(maintenance["amount"], 3600)

    def test_basic_corporate_adds_5000(self):
        result = quote({"base": "basic", "types": ["corporate"]})
        self.assertEqual(line(result, "企業 / 品牌官網")["amount"], 5000)

    def test_basic_is_full_price(self):
        result = quote({"base": "basic", "types": ["corporate"]})
        self.assertEqual(line(result, "企業 / 品牌官網")["unit_price"], 5000)
        self.assertEqual(line(result, "企業 / 品牌官網")["note"], "進階版 75 折")

    def test_personal_type_is_free(self):
        result = quote({"base": "basic", "types": ["personal"]})
        personal = line(result, "個人 / 作品集")
        self.assertEqual(personal["amount"], 0)
        self.assertIn("免費", personal["note"])

    def test_multiple_types_accumulate(self):
        result = quote({"base": "std", "types": ["corporate", "landing"]})
        self.assertEqual(line(result, "企業 / 品牌官網")["amount"], 5000)
        self.assertEqual(line(result, "品牌形象 / Landing Page")["amount"], 2000)


class DiscountTest(unittest.TestCase):
    def test_std_discount_on_corporate(self):
        result = quote({"base": "std", "types": ["corporate"]})
        item = line(result, "企業 / 品牌官網")
        self.assertEqual(item["unit_price"], 5000)
        self.assertEqual(item["note"], "進階版 75 折")

    def test_adv_discounts_corporate_to_75_percent(self):
        result = quote({"base": "adv", "types": ["corporate"]})
        self.assertEqual(line(result, "企業 / 品牌官網")["unit_price"], 3750)

    def test_std_discount_on_product_management(self):
        result = quote({"base": "std", "types": ["personal"], "options": ["product_mgmt"]})
        self.assertEqual(line(result, "商品管理")["unit_price"], 5225)

    def test_adv_discount_on_product_management(self):
        result = quote({"base": "adv", "types": ["personal"], "options": ["product_mgmt"]})
        self.assertEqual(line(result, "商品管理")["unit_price"], 4125)

    def test_addon_without_discount_keeps_price(self):
        result = quote({"base": "adv", "types": ["personal"], "options": ["logo"]})
        self.assertEqual(line(result, "LOGO / ICON 設計")["unit_price"], 8000)

    def test_language_discount_for_std(self):
        result = quote({"base": "std", "types": ["personal"], "languages": 2})
        self.assertEqual(line(result, "多語系（每多一種語言）")["unit_price"], 2850)

    def test_extra_post_change_discount_for_adv(self):
        result = quote({"base": "adv", "types": ["personal"], "extra_post_changes": 2})
        self.assertEqual(line(result, "額外部署後修改")["amount"], 3000)

    def test_discount_helper_returns_note(self):
        price, note = catalog.discounted_price("adv", catalog.ADDONS["seo"])
        self.assertEqual(price, 6750)
        self.assertIn("75", note)


class StyleAndContentTest(unittest.TestCase):
    def test_default_style_adds_no_line(self):
        result = quote({"base": "std", "types": ["personal"]})
        self.assertIsNone(line(result, "極簡 / 包豪斯"))

    def test_custom_style_costs_2000(self):
        result = quote({"base": "std", "types": ["personal"], "style": "custom"})
        self.assertEqual(line(result, "客制化風格")["amount"], 2000)

    def test_light_content_costs_9000(self):
        result = quote({"base": "std", "types": ["personal"], "content": "light"})
        self.assertEqual(line(result, "輕量級內容製作代理")["amount"], 9000)

    def test_heavy_content_costs_15000(self):
        result = quote({"base": "adv", "types": ["personal"], "content": "heavy"})
        self.assertEqual(line(result, "重量級內容製作代理")["amount"], 15000)

    def test_unknown_style_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "style": "nope"})

    def test_unknown_content_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "content": "nope"})


class QuantityTest(unittest.TestCase):
    def test_extra_area_costs_1000(self):
        result = quote({"base": "std", "types": ["personal"], "extra_areas": 3})
        self.assertEqual(line(result, "多加一個功能區域")["amount"], 3000)

    def test_extra_pre_change_costs_200(self):
        result = quote({"base": "basic", "types": ["personal"], "extra_pre_changes": 4})
        self.assertEqual(line(result, "額外部署前修改")["amount"], 800)

    def test_extra_post_change_costs_2000(self):
        result = quote({"base": "basic", "types": ["personal"], "extra_post_changes": 1})
        self.assertEqual(line(result, "額外部署後修改")["amount"], 2000)

    def test_languages_count_extra_only(self):
        result = quote({"base": "basic", "types": ["personal"], "languages": 3})
        self.assertEqual(line(result, "多語系（每多一種語言）")["qty"], 2)
        self.assertEqual(line(result, "多語系（每多一種語言）")["amount"], 6000)

    def test_single_language_adds_no_line(self):
        result = quote({"base": "basic", "types": ["personal"], "languages": 1})
        self.assertIsNone(line(result, "多語系（每多一種語言）"))

    def test_too_many_areas_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "extra_areas": 101})

    def test_too_many_host_years_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "host_years": 11})

    def test_zero_languages_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "languages": 0})


class HostAndDomainTest(unittest.TestCase):
    def test_std_paid_host_year(self):
        result = quote({"base": "std", "types": ["personal"], "host_years": 2})
        self.assertEqual(recurring(result, "主機代理")["qty"], 1)
        self.assertEqual(recurring(result, "主機代理")["amount"], 1000)

    def test_adv_free_two_host_years(self):
        result = quote({"base": "adv", "types": ["personal"], "host_years": 2})
        self.assertEqual(recurring(result, "主機代理")["qty"], 0)
        self.assertIn("2 年", recurring(result, "主機代理")["note"])

    def test_host_years_below_minimum_is_adjusted(self):
        result = quote({"base": "adv", "types": ["personal"], "host_years": 1})
        self.assertEqual(result["spec"]["host_years"], 2)
        self.assertTrue(any("下限" in warning for warning in result["warnings"]))

    def test_adv_gift_two_years_at_eight(self):
        result = quote({"base": "adv", "types": ["personal"], "host_years": 8})
        self.assertEqual(recurring(result, "主機代理")["qty"], 4)
        self.assertTrue(any("贈送 2 年" in warning for warning in result["warnings"]))

    def test_adv_gift_not_given_below_threshold(self):
        result = quote({"base": "adv", "types": ["personal"], "host_years": 7})
        self.assertEqual(recurring(result, "主機代理")["qty"], 5)

    def test_domain_costs_700_per_year(self):
        result = quote({"base": "std", "types": ["personal"], "domain_years": 2})
        self.assertEqual(recurring(result, "自訂網域")["amount"], 1400)

    def test_adv_includes_two_free_domain_years(self):
        result = quote({"base": "adv", "types": ["personal"], "domain_years": 3})
        self.assertEqual(recurring(result, "自訂網域")["qty"], 1)

    def test_no_domain_line_when_not_requested(self):
        result = quote({"base": "std", "types": ["personal"]})
        self.assertIsNone(recurring(result, "自訂網域"))

    def test_maintenance_months_follow_host_years(self):
        result = quote({"base": "std", "types": ["personal"], "host_years": 3})
        self.assertEqual(recurring(result, "每月維護")["qty"], 36)
        self.assertEqual(result["period_months"], 36)


class SensitiveAndSourceCodeTest(unittest.TestCase):
    def test_sensitive_adds_30000(self):
        result = quote({"base": "std", "types": ["personal"], "sensitive": True})
        self.assertEqual(line(result, "含敏感訊息內容")["amount"], 30000)

    def test_sensitive_doubles_host_rate(self):
        result = quote({"base": "std", "types": ["personal"], "host_years": 2, "sensitive": True})
        self.assertEqual(recurring(result, "主機代理")["unit_price"], 2000)

    def test_sensitive_doubles_maintenance(self):
        result = quote({"base": "basic", "types": ["personal"], "sensitive": True})
        self.assertEqual(recurring(result, "每月維護")["unit_price"], 600)

    def test_sensitive_doubles_maintenance_for_std(self):
        result = quote({"base": "std", "types": ["personal"], "sensitive": True})
        self.assertEqual(recurring(result, "每月維護")["unit_price"], 2400)

    def test_source_code_costs_100000(self):
        result = quote({"base": "std", "types": ["personal"], "source_code": True})
        self.assertEqual(line(result, "源代碼")["amount"], 100000)

    def test_source_code_removes_free_host_year(self):
        result = quote({"base": "std", "types": ["personal"], "source_code": True})
        self.assertEqual(recurring(result, "主機代理")["qty"], 1)

    def test_source_code_on_basic_is_rejected(self):
        with self.assertRaises(QuoteError) as ctx:
            quote({"base": "basic", "types": ["personal"], "source_code": True})
        self.assertIn("源代碼", str(ctx.exception))

    def test_source_code_warning(self):
        result = quote({"base": "std", "types": ["personal"], "source_code": True})
        self.assertTrue(any("源代碼" in warning for warning in result["warnings"]))


class RestrictionTest(unittest.TestCase):
    def test_ecommerce_on_basic_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "basic", "types": ["ecommerce"]})

    def test_ecommerce_on_std_is_allowed(self):
        result = quote({"base": "std", "types": ["ecommerce"]})
        self.assertEqual(line(result, "電商 / 購物網站")["amount"], 5000)

    def test_payment_on_basic_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "basic", "types": ["personal"], "options": ["payment"]})

    def test_member_on_basic_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "basic", "types": ["personal"], "options": ["member"]})

    def test_payment_on_adv_is_discounted(self):
        result = quote({"base": "adv", "types": ["personal"], "options": ["payment"]})
        self.assertEqual(line(result, "金流串接")["unit_price"], 11250)

    def test_cms_requires_host_proxy(self):
        with self.assertRaises(QuoteError) as ctx:
            quote({"base": "std", "types": ["personal"], "host_years": 0, "options": ["cms_simple"]})
        self.assertIn("主機", str(ctx.exception))

    def test_cms_allowed_with_host(self):
        result = quote({"base": "std", "types": ["personal"], "host_years": 1, "options": ["cms_simple"]})
        self.assertEqual(line(result, "簡易後台內容管理")["amount"], 8000)

    def test_all_problems_are_collected(self):
        with self.assertRaises(QuoteError) as ctx:
            quote({"base": "basic", "types": ["ecommerce"], "options": ["payment", "member"]})
        self.assertGreaterEqual(len(ctx.exception.problems), 3)


class SoloPlanTest(unittest.TestCase):
    def test_uiux_is_solo(self):
        result = quote({"base": "uiux"})
        self.assertEqual(result["one_time_total"], 5000)
        self.assertEqual(result["recurring_items"], [])

    def test_refactor_is_solo(self):
        result = quote({"base": "refactor"})
        self.assertEqual(result["one_time_total"], 40000)

    def test_consult_is_solo(self):
        result = quote({"base": "consult"})
        self.assertEqual(result["one_time_total"], 1000)

    def test_solo_ignores_other_options(self):
        result = quote({"base": "uiux", "types": ["corporate"], "options": ["logo"]})
        self.assertEqual(result["one_time_total"], 5000)
        self.assertTrue(any("忽略" in warning for warning in result["warnings"]))

    def test_solo_needs_no_types(self):
        result = quote({"base": "consult"})
        self.assertEqual(result["spec"]["types"], [])


class ValidationTest(unittest.TestCase):
    def test_missing_base_raises(self):
        with self.assertRaises(QuoteError):
            quote({"types": ["personal"]})

    def test_unknown_base_raises(self):
        with self.assertRaises(QuoteError):
            quote({"base": "gold", "types": ["personal"]})

    def test_spec_must_be_dict(self):
        with self.assertRaises(QuoteError):
            quote(["basic"])

    def test_types_required(self):
        with self.assertRaises(QuoteError) as ctx:
            quote({"base": "std"})
        self.assertIn("網站類型", str(ctx.exception))

    def test_single_type_string_is_accepted(self):
        result = quote({"base": "std", "types": "corporate"})
        self.assertEqual(result["spec"]["types"], ["corporate"])

    def test_duplicate_types_are_collapsed(self):
        result = quote({"base": "std", "types": ["corporate", "corporate"]})
        self.assertEqual(result["spec"]["types"], ["corporate"])

    def test_unknown_type_is_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["spaceship"]})

    def test_negative_numbers_are_rejected(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "extra_areas": -1})

    def test_boolean_is_not_a_number(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "host_years": True})

    def test_source_code_must_be_bool(self):
        with self.assertRaises(QuoteError):
            quote({"base": "std", "types": ["personal"], "source_code": "yes"})

    def test_parse_request_returns_model(self):
        request = parse_request({"base": "std", "types": ["corporate"], "languages": 2})
        self.assertEqual(request.base, "std")
        self.assertEqual(request.languages, 2)
        self.assertEqual(request.to_dict()["types"], ["corporate"])

    def test_quote_error_serializes(self):
        with self.assertRaises(QuoteError) as ctx:
            quote({"base": "std"})
        payload = ctx.exception.to_dict()
        self.assertEqual(payload["error"], "quote_invalid")
        self.assertTrue(payload["problems"])


class QuoteShapeTest(unittest.TestCase):
    def test_quote_contains_expected_keys(self):
        result = quote({"base": "std", "types": ["personal"]})
        for key in (
            "currency",
            "created_at",
            "base",
            "items",
            "recurring_items",
            "one_time_total",
            "recurring_total",
            "first_period_total",
            "period_months",
            "warnings",
            "spec",
        ):
            self.assertIn(key, result)

    def test_currency_is_twd(self):
        self.assertEqual(quote({"base": "std", "types": ["personal"]})["currency"], "TWD")

    def test_totals_are_integers(self):
        result = quote({"base": "adv", "types": ["corporate"], "languages": 2})
        self.assertIsInstance(result["one_time_total"], int)
        self.assertIsInstance(result["first_period_total"], int)

    def test_first_period_equals_sum(self):
        result = quote({"base": "adv", "types": ["corporate"], "host_years": 3, "domain_years": 3})
        self.assertEqual(
            result["first_period_total"], result["one_time_total"] + result["recurring_total"]
        )

    def test_line_amount_matches_quantity(self):
        result = quote({"base": "std", "types": ["personal"], "extra_areas": 3})
        for item in result["items"]:
            self.assertEqual(item["amount"], round(item["qty"] * item["unit_price"]))

    def test_estimate_warning_always_present(self):
        result = quote({"base": "std", "types": ["personal"]})
        self.assertTrue(any("估算" in warning for warning in result["warnings"]))

    def test_starting_price_warning(self):
        result = quote({"base": "std", "types": ["personal"], "options": ["logo"]})
        self.assertTrue(any("起" in warning for warning in result["warnings"]))

    def test_translation_warning(self):
        result = quote({"base": "std", "types": ["personal"], "languages": 2})
        self.assertTrue(any("翻譯" in warning for warning in result["warnings"]))

    def test_format_money(self):
        self.assertEqual(format_money(77750), "NT$ 77,750")
        self.assertEqual(format_money(0), "NT$ 0")


if __name__ == "__main__":
    unittest.main()
