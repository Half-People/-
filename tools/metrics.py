"""把畫圖要用的數字收集成 tools/metrics.json。

跑法：python tools/metrics.py
接著：node tools/charts.js  → docs/images/charts/*.svg
"""

import json
import unittest
from datetime import datetime
from pathlib import Path

from quotesys.domain import PLANS, build_quote
from quotesys.domain.catalog import ADDONS, QUANTITIES, discounted_price
from quotesys.storage import Database
from tools.benchmark import run_benchmark

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "metrics.json"

DEMO_SPECS = {
    1: {
        "base": "std",
        "types": ["corporate"],
        "style": "tech",
        "content": "light",
        "options": ["seo", "form"],
        "extra_areas": 1,
        "languages": 1,
        "host_years": 2,
        "domain_years": 2,
    },
    2: {
        "base": "adv",
        "types": ["ecommerce"],
        "style": "luxury",
        "content": "self",
        "options": ["payment", "product_mgmt", "member", "seo"],
        "host_years": 2,
        "domain_years": 2,
    },
}

LOC_GROUPS = {
    "domain": ["quotesys/domain"],
    "storage": ["quotesys/storage"],
    "transport": ["quotesys/transport"],
    "ui-python": ["quotesys/ui"],
    "ui-frontend": ["quotesys/ui/pages", "quotesys/ui/static"],
    "cli": ["quotesys/cli.py", "quotesys/config.py"],
    "tests": ["tests"],
    "tools": ["tools"],
}


def _count(path: Path, suffixes) -> int:
    if path.is_dir():
        files = [p for p in path.rglob("*") if p.is_file() and p.suffix in suffixes]
    elif path.is_file():
        files = [path]
    else:
        files = []
    return sum(len(p.read_text(encoding="utf-8").splitlines()) for p in files)


def test_counts():
    loader = unittest.TestLoader()
    counts = {}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        counts[path.stem] = loader.loadTestsFromName(f"tests.{path.stem}").countTestCases()
    return counts


def line_counts():
    result = {}
    for name, paths in LOC_GROUPS.items():
        suffixes = {".css", ".js", ".html"} if name == "ui-frontend" else {".py"}
        result[name] = sum(_count(ROOT / p, suffixes) for p in paths)
    result["total"] = sum(result.values())
    return result


def demo_quotes():
    db = Database()
    quotes = {}
    for quote_id, spec in DEMO_SPECS.items():
        stored = db.get_quote(quote_id)
        quotes[str(quote_id)] = stored if stored else build_quote(spec)
    return quotes


def main():
    plans = [{"name": plan.name, "price": plan.price, "code": code} for code, plan in PLANS.items()]
    discount_items = ["seo", "product_mgmt", "form", "ads_run", "language"]
    discounts = []
    for code in discount_items:
        item = ADDONS.get(code) or QUANTITIES.get(code)
        row = {"name": item["name"], "list": item["price"]}
        for base in ("basic", "std", "adv"):
            row[base] = discounted_price(base, item)[0]
        discounts.append(row)

    db = Database()
    metrics = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "tests": test_counts(),
        "loc": line_counts(),
        "plans": plans,
        "discounts": discounts,
        "quotes": demo_quotes(),
        "db": {key: value for key, value in db.stats().items() if key != "top"},
        "perf": run_benchmark(),
    }
    OUT.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"寫出 {OUT.relative_to(ROOT)}")
    print(f"測試 {sum(metrics['tests'].values())} 個，循序查詢 {metrics['perf']['sequential']['ms_each']} ms/次")


if __name__ == "__main__":
    main()
