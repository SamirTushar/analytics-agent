"""Central configuration. Loads .env from the project root and exposes constants.

Models: per the user's decision, the agent and the judges all run on the same model
(claude-sonnet-4-6). They are separate constants so a judge swap is a one-line change.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> parents[2] is the project root
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

# --- models ---
MODEL_AGENT = os.getenv("MODEL_AGENT", "claude-sonnet-4-6")  # NL->SQL + narration
MODEL_JUDGE = os.getenv("MODEL_JUDGE", "claude-sonnet-4-6")  # outcome + specialized judges
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# --- token budget (a DEMO constant that drives the Context tab's excluded rows;
#     NOT the model's real context window, which is ~1M) ---
TOKEN_BUDGET = int(os.getenv("TOKEN_BUDGET", "8000"))

# --- data / storage paths ---
DATA_DIR = ROOT / "data"
CSV_PATH = DATA_DIR / "dataco_orders.csv"
DUCKDB_PATH = DATA_DIR / "analytics.duckdb"
APP_DB_PATH = DATA_DIR / "app.db"
SCHEMA_MD = Path(__file__).resolve().parents[1] / "data_layer" / "schema.md"

# --- dataset / query conventions ---
TABLE = "orders"
DATE_COLUMN = "order_date"
# Last day present in the synthesized dataset; used as the as-of when a question
# names no explicit date.
DEFAULT_ASOF = os.getenv("DEFAULT_ASOF", "2018-03-31")

REGIONS = ["Europe", "LATAM", "Pacific Asia", "USCA", "Africa"]
CATEGORIES = ["Apparel", "Electronics", "Fan Shop", "Golf", "Outdoors"]
