import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"
OUT_DIR.mkdir(exist_ok=True)

LAUNCH_TS_IST = "2026-09-28 00:00:00"

with open(DATA_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
    COST_SHEET = json.load(f)

GROSS_MARGIN_ON_GOODS = float(COST_SHEET["gross_margin_on_goods"])
PACKAGING_COST_PER_ORDER = float(COST_SHEET["packaging_cost_per_order"])
NIGHT_STORE_COST_PER_NIGHT = float(COST_SHEET["night_store_cost_per_store_per_night_inr"])