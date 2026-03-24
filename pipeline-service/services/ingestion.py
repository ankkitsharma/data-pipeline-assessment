import os
from typing import Dict, Any, List

import httpx
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from models.customer import Customer

MOCK_SERVER_URL = os.environ.get("MOCK_SERVER_URL", "http://localhost:5000")


def fetch_all_customers_from_mock() -> List[Dict[str, Any]]:
    """Fetch every page from the Flask mock server and return a flat list of all customers."""
    all_customers: List[Dict[str, Any]] = []
    page = 1
    limit = 100

    with httpx.Client(timeout=30.0) as client:
        while True:
            response = client.get(
                f"{MOCK_SERVER_URL}/api/customers",
                params={"page": page, "limit": limit},
            )
            response.raise_for_status()
            payload = response.json()

            batch: List[Dict[str, Any]] = payload.get("data", [])
            all_customers.extend(batch)

            total = payload.get("total", 0)
            fetched_so_far = (page - 1) * limit + len(batch)

            if fetched_so_far >= total or len(batch) == 0:
                break

            page += 1

    return all_customers


def run_ingestion_pipeline(db: Session) -> int:
    """
    Fetch all customers from the mock server and upsert them into PostgreSQL.
    Returns the number of records processed.
    """
    raw_records = fetch_all_customers_from_mock()

    if not raw_records:
        return 0

    _upsert_customers(db, raw_records)
    return len(raw_records)


def _upsert_customers(db: Session, records: List[Dict[str, Any]]) -> None:
    """
    Bulk-upsert customer records into the customers table.
    Uses PostgreSQL INSERT ... ON CONFLICT (customer_id) DO UPDATE.
    """
    stmt = pg_insert(Customer).values(records)

    update_columns = {
        col.name: col for col in stmt.excluded if col.name != "customer_id"
    }

    upsert_stmt = stmt.on_conflict_do_update(
        index_elements=["customer_id"],
        set_=update_columns,
    )

    db.execute(upsert_stmt)
    db.commit()
