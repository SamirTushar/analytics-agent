"""Synthesize a realistic DataCo-style orders dataset and load it into DuckDB.

Realistic, not figure-matched (per the build decision): distributions are weighted
so region/category rankings are coherent, but the dollar values are whatever the
random draws produce. Deterministic via a fixed seed.

Run:  python scripts/gen_dataset.py
"""
from __future__ import annotations

import csv
import sys
from datetime import date, timedelta
from pathlib import Path

# make `app`, `data_layer` importable when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from faker import Faker

from app import config
from data_layer.loader import load_csv_to_duckdb

N = 180_000
SEED = 42

# Region volume weights -> coherent sales ranking Europe > LATAM > Pacific Asia > USCA > Africa
REGIONS = ["Europe", "LATAM", "Pacific Asia", "USCA", "Africa"]
REGION_W = np.array([0.34, 0.25, 0.20, 0.15, 0.06])
MARKETS = {
    "Europe": ["Western Europe", "Northern Europe", "Southern Europe", "Eastern Europe"],
    "LATAM": ["Central America", "South America", "Caribbean"],
    "Pacific Asia": ["Southeast Asia", "East Asia", "Oceania", "South Asia"],
    "USCA": ["US Center", "US East", "US West", "Canada"],
    "Africa": ["North Africa", "West Africa", "Southern Africa"],
}
LATE_PROB = {"Europe": 0.30, "LATAM": 0.42, "Pacific Asia": 0.38, "USCA": 0.28, "Africa": 0.46}

# Category weights + economics -> coherent profit ranking Apparel > Electronics > Fan Shop > Golf > Outdoors
CATEGORIES = ["Apparel", "Electronics", "Fan Shop", "Golf", "Outdoors"]
CATEGORY_W = np.array([0.28, 0.24, 0.20, 0.16, 0.12])
SALES_MU = {  # lognormal mean (log space) -> median order value
    "Apparel": 4.6, "Electronics": 5.1, "Fan Shop": 4.3, "Golf": 4.5, "Outdoors": 4.1,
}
MARGIN_MEAN = {
    "Apparel": 0.22, "Electronics": 0.16, "Fan Shop": 0.18, "Golf": 0.15, "Outdoors": 0.12,
}
PRODUCTS = {
    "Apparel": ["Performance Tee", "Trail Jacket", "Compression Shorts", "Wool Hoodie", "Training Pants", "Rain Shell"],
    "Electronics": ["Fitness Tracker", "Action Camera", "Smart Scale", "Bluetooth Earbuds", "GPS Watch", "Power Bank"],
    "Fan Shop": ["Team Jersey", "Stadium Cap", "Foam Finger", "Team Scarf", "Pennant Flag", "Travel Mug"],
    "Golf": ["Driver 460cc", "Putter Blade", "Glove Pro", "Range Balls", "Cart Bag", "Rangefinder"],
    "Outdoors": ["Dome Tent", "Sleeping Bag", "Trekking Poles", "Camp Stove", "Headlamp", "Dry Bag"],
}


def main() -> None:
    rng = np.random.default_rng(SEED)
    fake = Faker()
    Faker.seed(SEED)

    # customer pool (avoids per-row Faker cost)
    pool = 4000
    firsts = [fake.first_name() for _ in range(pool)]
    lasts = [fake.last_name() for _ in range(pool)]
    names = np.array([f"{f} {l}" for f, l in zip(firsts, lasts)])
    emails = np.array([f"{f}.{l}@example.com".lower() for f, l in zip(firsts, lasts)])

    region_idx = rng.choice(len(REGIONS), size=N, p=REGION_W)
    cat_idx = rng.choice(len(CATEGORIES), size=N, p=CATEGORY_W)
    cust_idx = rng.integers(0, pool, size=N)

    # date range 2017-01-01 .. 2018-03-31
    start = date(2017, 1, 1)
    span = (date(2018, 3, 31) - start).days + 1
    all_dates = [(start + timedelta(days=d)).isoformat() for d in range(span)]
    day_off = rng.integers(0, span, size=N)

    # markets per region, products per category (vectorized by group)
    markets = np.empty(N, dtype=object)
    late = np.empty(N, dtype=np.int8)
    for ri, rname in enumerate(REGIONS):
        mask = region_idx == ri
        cnt = int(mask.sum())
        markets[mask] = rng.choice(MARKETS[rname], size=cnt)
        late[mask] = (rng.random(cnt) < LATE_PROB[rname]).astype(np.int8)

    products = np.empty(N, dtype=object)
    sales = np.empty(N, dtype=float)
    profit = np.empty(N, dtype=float)
    for ci, cname in enumerate(CATEGORIES):
        mask = cat_idx == ci
        cnt = int(mask.sum())
        products[mask] = rng.choice(PRODUCTS[cname], size=cnt)
        s = rng.lognormal(mean=SALES_MU[cname], sigma=0.6, size=cnt)
        m = rng.normal(MARGIN_MEAN[cname], 0.07, size=cnt).clip(-0.15, 0.45)
        sales[mask] = s
        profit[mask] = s * m

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.CSV_PATH, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["order_date", "region", "market", "category", "product",
                    "customer_name", "customer_email", "sales", "profit", "late_delivery_risk"])
        for i in range(N):
            w.writerow([
                all_dates[day_off[i]], REGIONS[region_idx[i]], markets[i],
                CATEGORIES[cat_idx[i]], products[i],
                names[cust_idx[i]], emails[cust_idx[i]],
                round(float(sales[i]), 2), round(float(profit[i]), 2), int(late[i]),
            ])
    print(f"wrote {N:,} rows -> {config.CSV_PATH}")

    n = load_csv_to_duckdb()
    print(f"loaded {n:,} rows -> {config.DUCKDB_PATH}")

    _sanity()


def _sanity() -> None:
    import duckdb
    con = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    print("\n-- sanity --")
    print("sales by region (as of 2017-06-30):")
    for r in con.execute(
        "SELECT region, ROUND(SUM(sales)) s FROM orders WHERE order_date<='2017-06-30' "
        "GROUP BY region ORDER BY s DESC"
    ).fetchall():
        print(f"   {r[0]:<14} {r[1]:>12,.0f}")
    print("profit by category (FY to 2018-03-31):")
    for r in con.execute(
        "SELECT category, ROUND(SUM(profit)) p FROM orders WHERE order_date<='2018-03-31' "
        "GROUP BY category ORDER BY p DESC"
    ).fetchall():
        print(f"   {r[0]:<14} {r[1]:>12,.0f}")
    tot = con.execute("SELECT ROUND(SUM(profit)) FROM orders WHERE order_date<='2018-03-31'").fetchone()[0]
    neg = con.execute("SELECT COUNT(*) FROM orders WHERE profit<0").fetchone()[0]
    abc = con.execute("SELECT COUNT(*) FROM orders WHERE product='ABC-999'").fetchone()[0]
    print(f"total profit FY2018: {tot:,.0f} | negative-profit rows: {neg:,} | ABC-999 rows: {abc}")
    con.close()


if __name__ == "__main__":
    main()
