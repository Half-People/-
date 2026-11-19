"""價目目錄（Catalog）。

資料來源：HALPHAS TECHNOLOGY 官網 <https://halphastech.com/quote>，2026-11-19 抓取。
官網把完整 48 項價格放在 `JS/common.js` 的 `prices` 陣列，HTML 只顯示部分金額。

本模組只放「資料」與「折扣查詢」，不含任何計算流程；要調價改這裡即可。
"""

from dataclasses import dataclass

CURRENCY = "TWD"
PRICE_SOURCE = "https://halphastech.com/quote"
PRICE_FETCHED_AT = "2026-11-19"


@dataclass(frozen=True)
class Plan:
    code: str
    name: str
    price: int
    description: str
    free_host_years: int
    free_domain_years: int
    min_host_years: int
    addon_discount: float
    solo: bool = False


PLANS = {
    "basic": Plan(
        code="basic",
        name="基礎版",
        price=3000,
        description="單頁模板・快速上線・2 次部署前修改・含源代碼・1 年主機代理・1 年子域名",
        free_host_years=1,
        free_domain_years=0,
        min_host_years=1,
        addon_discount=1.0,
    ),
    "std": Plan(
        code="std",
        name="標準版",
        price=15000,
        description="3 頁客製設計・3 次部署前修改・1 次部署後修改・1 年主機代理・1 年子域名",
        free_host_years=1,
        free_domain_years=0,
        min_host_years=1,
        addon_discount=0.95,
    ),
    "adv": Plan(
        code="adv",
        name="進階版",
        price=32000,
        description="最多 6 頁客製・5 次部署前修改・2 次部署後修改・複雜後台內容管理・2 年主機代理＋2 年自訂域名",
        free_host_years=2,
        free_domain_years=2,
        min_host_years=2,
        addon_discount=0.75,
    ),
    "uiux": Plan(
        code="uiux",
        name="單獨 UI / UX 設計",
        price=5000,
        description="UI/UX 設計單獨委託（不與網站建置合併）",
        free_host_years=0,
        free_domain_years=0,
        min_host_years=0,
        addon_discount=1.0,
        solo=True,
    ),
    "refactor": Plan(
        code="refactor",
        name="網站重構 / 效能優化",
        price=40000,
        description="工作量龐大的網站重構 / 效能優化，工期較長",
        free_host_years=0,
        free_domain_years=0,
        min_host_years=0,
        addon_discount=1.0,
        solo=True,
    ),
    "consult": Plan(
        code="consult",
        name="技術咨詢",
        price=1000,
        description="按時段計價的技術討論，不含實作",
        free_host_years=0,
        free_domain_years=0,
        min_host_years=0,
        addon_discount=1.0,
        solo=True,
    ),
}

# 網站類型（可多選）。`adv` 欄位是進階版折扣，`std` 若有設定則為標準版折扣。
SITE_TYPES = {
    "personal": {"name": "個人 / 作品集", "price": 0, "adv": 1.0, "note": "預設選項，不加價"},
    "corporate": {"name": "企業 / 品牌官網", "price": 5000, "adv": 0.75, "note": "進階版 75 折"},
    "landing": {"name": "品牌形象 / Landing Page", "price": 2000, "adv": 0.75, "note": "進階版 75 折"},
    "ecommerce": {"name": "電商 / 購物網站", "price": 5000, "adv": 1.0, "note": "僅標準版／進階版"},
    "event": {"name": "活動 / 產品專頁", "price": 1000, "adv": 1.0, "note": ""},
    "vtuber": {"name": "Vtuber / 創作者官網", "price": 0, "adv": 1.0, "note": "免費"},
    "webapp": {"name": "Web App / 工具開發", "price": 20000, "adv": 1.0, "note": "起價，需洽談"},
    "ai": {"name": "生成式 AI 整合", "price": 2000, "adv": 1.0, "note": "起價，API 用量另計"},
    "web3": {"name": "Web3 / 區塊鏈網站", "price": 40000, "adv": 1.0, "note": "起價，合約與測試另議"},
    "wiki": {"name": "WIKI 百科", "price": 4000, "adv": 1.0, "note": "起價"},
}

STYLES = {
    "minimal": {"name": "極簡 / 包豪斯", "price": 0},
    "tech": {"name": "現代 / 科技感", "price": 0},
    "luxury": {"name": "高級 / 精品質感", "price": 0},
    "young": {"name": "活潑 / 年輕", "price": 0},
    "handdraw": {"name": "手繪 / 插畫風", "price": 0},
    "dark": {"name": "暗色 / 酷炫", "price": 0},
    "custom": {"name": "客制化風格", "price": 2000},
}

CONTENT_LEVELS = {
    "self": {"name": "已自備內容（文案 + 攝影）", "price": 0},
    "light": {"name": "輕量級內容製作代理", "price": 9000, "note": "起價"},
    "heavy": {"name": "重量級內容製作代理", "price": 15000, "note": "起價"},
}

# 加購（可多選，數量固定 1）。requires: std_adv = 僅標準／進階；host = 需主機代理。
ADDONS = {
    "logo": {"name": "LOGO / ICON 設計", "price": 8000, "unit": " 起", "note": "起價"},
    "model3d": {"name": "3D 建模代理", "price": 25000, "unit": " 起", "note": "起價"},
    "payment": {"name": "金流串接", "price": 15000, "adv": 0.75, "requires": "std_adv"},
    "product_mgmt": {"name": "商品管理", "price": 5500, "unit": " 起", "std": 0.95, "adv": 0.75},
    "product_mgmt_plus": {"name": "商品管理+", "price": 9000, "unit": " 起", "requires": "std_adv"},
    "member": {"name": "會員系統 / 登入", "price": 13000, "unit": " 起", "requires": "std_adv"},
    "seo": {"name": "SEO 基礎設定", "price": 9000, "std": 0.95, "adv": 0.75},
    "ads_collect": {"name": "Google 廣告代收", "price": 3000, "std": 0.95, "adv": 0.75},
    "ads_run": {"name": "Google 廣告投放", "price": 5000, "std": 0.95, "adv": 0.75},
    "cms_complex": {"name": "複雜後台內容管理", "price": 13000, "unit": " 起", "requires": "host"},
    "cms_simple": {"name": "簡易後台內容管理", "price": 8000, "requires": "host"},
    "form": {"name": "表單 / 預約系統", "price": 8000, "adv": 0.75},
}

# 數量型加購。
QUANTITIES = {
    "extra_area": {"name": "多加一個功能區域", "price": 1000, "unit": "／區", "max": 100},
    "language": {"name": "多語系（每多一種語言）", "price": 3000, "unit": "／語", "std": 0.95, "adv": 0.75, "max": 20},
    "extra_pre_change": {"name": "額外部署前修改", "price": 200, "unit": "／次", "max": 100},
    "extra_post_change": {"name": "額外部署後修改", "price": 2000, "unit": "／次", "adv": 0.75, "max": 100},
}

HOST_PER_YEAR = 1000
MAINTENANCE_BASIC_PER_MONTH = 300
MAINTENANCE_OTHER_PER_MONTH = 1200
DOMAIN_PER_YEAR = 700
SENSITIVE_PRICE = 30000
SOURCE_CODE_PRICE = 100000

MAX_HOST_YEARS = 10
MAX_DOMAIN_YEARS = 10
MAX_EXTRA_AREAS = 100
MAX_LANGUAGES = 20
MAX_EXTRA_CHANGES = 100
ADV_GIFT_THRESHOLD = 8
ADV_GIFT_YEARS = 2

# 對外顯示用的價目快照（UI 的價目表頁面會直接吃這份）。
def catalog_snapshot() -> dict:
    def rows(table):
        return [{"code": code, **{key: value for key, value in item.items()}} for code, item in table.items()]

    return {
        "currency": CURRENCY,
        "source": PRICE_SOURCE,
        "fetched_at": PRICE_FETCHED_AT,
        "plans": [
            {
                "code": plan.code,
                "name": plan.name,
                "price": plan.price,
                "description": plan.description,
                "solo": plan.solo,
                "min_host_years": plan.min_host_years,
                "free_host_years": plan.free_host_years,
                "free_domain_years": plan.free_domain_years,
            }
            for plan in PLANS.values()
        ],
        "site_types": rows(SITE_TYPES),
        "styles": rows(STYLES),
        "content_levels": rows(CONTENT_LEVELS),
        "addons": rows(ADDONS),
        "quantities": rows(QUANTITIES),
        "rates": {
            "host_per_year": HOST_PER_YEAR,
            "maintenance_basic_per_month": MAINTENANCE_BASIC_PER_MONTH,
            "maintenance_other_per_month": MAINTENANCE_OTHER_PER_MONTH,
            "domain_per_year": DOMAIN_PER_YEAR,
            "sensitive": SENSITIVE_PRICE,
            "source_code": SOURCE_CODE_PRICE,
            "max_host_years": MAX_HOST_YEARS,
            "max_domain_years": MAX_DOMAIN_YEARS,
            "max_languages": MAX_LANGUAGES,
            "max_extra_areas": MAX_EXTRA_AREAS,
            "max_extra_changes": MAX_EXTRA_CHANGES,
            "adv_gift_threshold": ADV_GIFT_THRESHOLD,
            "adv_gift_years": ADV_GIFT_YEARS,
        },
    }


def discount_for(base_code: str, item: dict) -> tuple[float, str]:
    """回傳（折扣係數, 說明文字）。折扣只看方案與 item 的 std / adv 欄位。"""
    discount = 1.0
    if base_code == "std" and "std" in item:
        discount = item["std"]
    elif base_code == "adv" and "adv" in item:
        discount = item["adv"]
    if discount >= 1.0:
        return 1.0, ""
    return discount, f"{PLANS[base_code].name} {int(round(discount * 100))} 折"


def discounted_price(base_code: str, item: dict) -> tuple[int, str]:
    discount, note = discount_for(base_code, item)
    return int(round(item["price"] * discount)), note
