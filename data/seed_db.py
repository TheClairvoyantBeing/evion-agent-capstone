"""Create and seed the local orders database used by the return agent."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "orders.db"
REFERENCE_DATE = "2026-12-11"

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    order_amount REAL NOT NULL,
    delivery_date TEXT,
    order_status TEXT NOT NULL,
    customer_return_count_90d INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS refund_tickets (
    ticket_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'escalated')),
    reason_code TEXT NOT NULL,
    refund_amount REAL NOT NULL,
    explanation TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

# ORD-9999 is intentionally absent: it is the missing-order evaluation case.
SEED_ORDERS = (
    ("ORD-1001", "CUST-1001", "Classic Cotton T-Shirt", "apparel", 45.00, "2026-12-01", "delivered", 0),
    ("ORD-1002", "CUST-1002", "Wireless Headphones", "electronics", 149.99, "2026-11-27", "delivered", 1),
    ("ORD-1003", "CUST-1003", "Smart Speaker", "electronics", 120.00, "2026-11-26", "delivered", 0),
    ("ORD-1004", "CUST-1004", "Ceramic Dinner Set", "home_goods", 200.00, "2026-11-11", "delivered", 2),
    ("ORD-1005", "CUST-1005", "Table Lamp", "home_goods", 85.00, "2026-11-10", "delivered", 0),
    ("ORD-1006", "CUST-1006", "Bluetooth Speaker", "electronics", 200.01, "2026-12-08", "delivered", 0),
    ("ORD-1007", "CUST-1007", "Fresh Fruit Box", "perishable", 32.50, "2026-12-10", "delivered", 0),
    ("ORD-1008", "CUST-1008", "Clearance Jacket", "final_sale", 25.00, "2026-12-09", "delivered", 0),
    ("ORD-1009", "CUST-1009", "Digital Gift Card", "digital_gift_card", 50.00, "2026-12-10", "delivered", 0),
    ("ORD-1010", "CUST-1010", "Cooking Guide", "books", 19.99, None, "shipped", 0),
    ("ORD-1011", "CUST-1011", "Running Shorts", "apparel", 60.00, "2026-12-05", "already_refunded", 1),
    ("ORD-1012", "CUST-1012", "Laptop", "electronics", 110.00, "2026-12-06", "delivered", 0),
    ("ORD-1013", "CUST-1013", "Bookshelf", "home_goods", 75.00, "2026-12-04", "delivered", 0),
    ("ORD-1014", "CUST-1014", "Wool Sweater", "apparel", 40.00, "2026-12-07", "delivered", 3),
)


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve configured relative paths from the project root, not the cwd."""
    configured_path = db_path if db_path is not None else os.getenv("SQLITE_DB_PATH")
    if configured_path is None or not str(configured_path).strip():
        return DEFAULT_DB_PATH

    path = Path(configured_path).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def initialize_database(db_path: str | Path | None = None) -> Path:
    """Create the documented schema at ``db_path`` and return its resolved path."""
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(SCHEMA)
    return path


def seed_database(db_path: str | Path | None = None) -> Path:
    """Reset the local evaluation database and insert its 14 known orders."""
    path = initialize_database(db_path)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("DELETE FROM refund_tickets")
        connection.execute("DELETE FROM orders")
        connection.executemany(
            """
            INSERT INTO orders (
                order_id, customer_id, product_name, category, order_amount,
                delivery_date, order_status, customer_return_count_90d
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            SEED_ORDERS,
        )
    return path


if __name__ == "__main__":
    print(f"Seeded {len(SEED_ORDERS)} orders in {seed_database()}")
