from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from typing import List, Tuple

from app.db import Database, db as default_db

REGIONS = ["North America", "Europe", "APAC", "LATAM"]
CATEGORIES = ["Diagnostics", "Clinical Analytics", "Data Services", "Compliance Suite"]
CHANNELS = ["Direct", "Partner", "Self-Serve", "Enterprise"]
STATUSES = ["Completed", "Pending", "Verified"]


def generate_rows(total_rows: int, seed: int = 42) -> List[Tuple]:
    rng = random.Random(seed)
    start = date(2025, 1, 1)
    rows: List[Tuple] = []
    for _ in range(total_rows):
        metric_date = (start + timedelta(days=rng.randint(0, 450))).isoformat()
        region = rng.choice(REGIONS)
        category = rng.choice(CATEGORIES)
        channel = rng.choice(CHANNELS)
        status = rng.choices(STATUSES, weights=[0.7, 0.15, 0.15], k=1)[0]
        units = rng.randint(1, 50)
        unit_price = rng.uniform(25.0, 400.0)
        revenue = round(units * unit_price, 2)
        cost = round(revenue * rng.uniform(0.35, 0.72), 2)
        rows.append((metric_date, region, category, channel, status, revenue, cost, units))
    return rows


def seed_database(target_db: Database, total_rows: int = 100000, batch_size: int = 5000, seed: int = 42) -> int:
    target_db.init_schema()
    rows = generate_rows(total_rows=total_rows, seed=seed)

    with target_db.connect() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM analytics_records")
        if target_db.is_postgres:
            from psycopg2.extras import execute_values

            sql = (
                "INSERT INTO analytics_records "
                "(metric_date, region, category, channel, status, revenue, cost, units_sold) VALUES %s"
            )
            for i in range(0, len(rows), batch_size):
                execute_values(cur, sql, rows[i : i + batch_size])
        else:
            sql = (
                "INSERT INTO analytics_records "
                "(metric_date, region, category, channel, status, revenue, cost, units_sold) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            )
            for i in range(0, len(rows), batch_size):
                cur.executemany(sql, rows[i : i + batch_size])

    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed analytics_records with 100K+ rows.")
    parser.add_argument("--rows", type=int, default=100000, help="Number of rows to insert (default: 100000)")
    args = parser.parse_args()
    inserted = seed_database(default_db, total_rows=args.rows)
    print(f"Seeded {inserted:,} records successfully into {default_db.database_url}.")
