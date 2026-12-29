"""Real-world Food Demand Forecasting dataset loader and operational CSV parser."""
import csv
from datetime import date
from functools import lru_cache
import io
import json
from pathlib import Path
import sys

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
REAL_DATA_PATH = ROOT / "data" / "food_demand_real.csv"
META_PATH = ROOT / "data" / "dataset_meta.json"

OP_CSV_COLUMNS = (
    "date", "menu_item", "category", "expected_attendance", "actual_attendance",
    "prepared_meals", "consumed_meals", "discarded_meals", "cost_per_meal",
)
MAX_ROWS = 1500
MAX_BYTES = 1024 * 1024

COLUMN_DESCRIPTIONS = [
    ("id", "Unique weekly order entry ID from the Analytics Vidhya / Genpact dataset."),
    ("week", "Sequential operating week number (1 to 145)."),
    ("center_id", "Fulfillment center identifier."),
    ("meal_id", "Meal identifier."),
    ("category", "Meal category (e.g., Beverages, Rice Bowl, Sandwich, Salad)."),
    ("cuisine", "Cuisine group (Indian, Italian, Thai, Continental)."),
    ("center_type", "Center classification (TYPE_A, TYPE_B, TYPE_C)."),
    ("op_area", "Operational catchment area (km^2)."),
    ("base_price", "Base listed meal price."),
    ("checkout_price", "Final checkout price after discount/taxes."),
    ("discount_pct", "Percentage discount relative to base_price."),
    ("emailer_for_promotion", "1 if an email promotion was sent for this week/meal, else 0."),
    ("homepage_featured", "1 if meal was featured on homepage, else 0."),
    ("num_orders", "Target variable: actual weekly meal order demand (not waste weight)."),
]


@lru_cache(maxsize=1)
def load_metadata() -> dict:
    return json.loads(META_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_real_records() -> tuple[dict, ...]:
    records = []
    with REAL_DATA_PATH.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            records.append(
                {
                    "id": int(row["id"]),
                    "week": int(row["week"]),
                    "center_id": int(row["center_id"]),
                    "meal_id": int(row["meal_id"]),
                    "category": row["category"],
                    "cuisine": row["cuisine"],
                    "center_type": row["center_type"],
                    "city_code": int(row["city_code"]),
                    "region_code": int(row["region_code"]),
                    "op_area": float(row["op_area"]),
                    "base_price": float(row["base_price"]),
                    "checkout_price": float(row["checkout_price"]),
                    "discount_pct": float(row["discount_pct"]),
                    "emailer_for_promotion": int(row["emailer_for_promotion"]),
                    "homepage_featured": int(row["homepage_featured"]),
                    "num_orders": int(row["num_orders"]),
                }
            )
    return tuple(records)


def query_real_records(search: str = "", category: str = "all", page: int = 1, per_page: int = 20) -> dict:
    records = load_real_records()
    q = search.strip().lower()
    filtered = []
    for r in records:
        if category != "all" and r["category"] != category:
            continue
        if q and q not in f"{r['week']} {r['center_id']} {r['meal_id']} {r['category']} {r['cuisine']}".lower():
            continue
        filtered.append(r)
    total = len(filtered)
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, pages))
    start = (page - 1) * per_page
    return {
        "items": filtered[start : start + per_page],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "categories": sorted({r["category"] for r in records}),
    }


def parse_operational_csv(raw: bytes) -> list[dict]:
    if len(raw) > MAX_BYTES:
        raise ValueError("CSV must be at most 1 MB.")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not reader.fieldnames or set(reader.fieldnames) != set(OP_CSV_COLUMNS):
            raise ValueError("CSV columns must match: " + ", ".join(OP_CSV_COLUMNS))
        rows = []
        for line, row in enumerate(reader, start=2):
            if line > MAX_ROWS + 1:
                raise ValueError(f"CSV may contain at most {MAX_ROWS} rows.")
            try:
                day = date.fromisoformat(row["date"].strip())
                prepared = int(row["prepared_meals"])
                consumed = int(row["consumed_meals"])
                discarded = int(row["discarded_meals"])
                expected_att = int(row["expected_attendance"])
                actual_att = int(row["actual_attendance"])
                cost = float(row["cost_per_meal"])
                if prepared < 0 or consumed < 0 or discarded < 0 or expected_att < 0 or actual_att < 0 or cost <= 0:
                    raise ValueError()
                if consumed > prepared:
                    raise ValueError()
                if discarded > (prepared - consumed):
                    raise ValueError()
                rows.append(
                    {
                        "record_date": day,
                        "menu_item": row["menu_item"].strip()[:80],
                        "category": row["category"].strip()[:50],
                        "expected_attendance": expected_att,
                        "actual_attendance": actual_att,
                        "prepared_meals": prepared,
                        "consumed_meals": consumed,
                        "discarded_meals": discarded,
                        "cost_per_meal": round(cost, 2),
                    }
                )
            except (TypeError, ValueError):
                raise ValueError(f"Invalid operational record on CSV line {line}.") from None
    except (UnicodeDecodeError, csv.Error):
        raise ValueError("Upload a valid UTF-8 CSV file.") from None
    if not rows:
        raise ValueError("CSV contains zero records.")
    return rows
