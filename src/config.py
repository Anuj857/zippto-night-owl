import json
from pathlib import Path

DATA_DIR = Path("data")
OUT_DIR = Path("outputs")
OUT_DIR.mkdir(exist_ok=True)

LAUNCH_TS_IST = "2026-09-28 00:00:00"
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4  # [0, 4) -> 00:00 to 03:59:59 IST

with open(DATA_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
    COST_SHEET = json.load(f)

GROSS_MARGIN_ON_GOODS = float(COST_SHEET["gross_margin_on_goods"])          # 0.22
PACKAGING_COST_PER_ORDER = float(COST_SHEET["packaging_cost_per_order"]) # 7.0
NIGHT_STORE_COST_PER_NIGHT = float(
    COST_SHEET["night_store_cost_per_store_per_night_inr"]
)  # 2300.0