import os
from typing import List, Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import init_db, get_db
from models.customer import Customer
from services.ingestion import run_ingestion_pipeline

app = FastAPI(
    title="Pipeline Service",
    description="FastAPI service that ingests customer data from a mock server into PostgreSQL.",
    version="1.0.0",
)


# ---------------------------------------------------------------------------
# Pydantic response schemas
# ---------------------------------------------------------------------------

class CustomerSchema(BaseModel):
    customer_id: str
    first_name: str
    last_name: str
    email: str
    phone: Optional[str] = None
    address: Optional[str] = None
    date_of_birth: Optional[str] = None
    account_balance: Optional[float] = None
    created_at: Optional[str] = None

    model_config = {"from_attributes": True}


class PaginatedCustomersResponse(BaseModel):
    data: List[CustomerSchema]
    total: int
    page: int
    limit: int


class IngestResponse(BaseModel):
    status: str
    records_processed: int


# ---------------------------------------------------------------------------
# Startup / shutdown
# ---------------------------------------------------------------------------

@app.on_event("startup")
def on_startup():
    init_db()


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/api/health", summary="Health check")
def health_check():
    return {"status": "healthy", "service": "pipeline-service"}


# ---------------------------------------------------------------------------
# Ingestion endpoint
# ---------------------------------------------------------------------------

@app.post("/api/ingest", response_model=IngestResponse, summary="Ingest customers from mock server")
def ingest_customers(db: Session = Depends(get_db)):
    """
    Fetch all customer records from the Flask mock server (handling pagination
    automatically), then upsert them into PostgreSQL via dlt.
    """
    try:
        records_processed = run_ingestion_pipeline(db)
        return IngestResponse(status="success", records_processed=records_processed)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to reach mock server: {exc}",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Ingestion failed: {exc}",
        )


# ---------------------------------------------------------------------------
# Customer read endpoints
# ---------------------------------------------------------------------------

@app.get("/api/customers", response_model=PaginatedCustomersResponse, summary="List customers (paginated)")
def list_customers(
    page: int = Query(default=1, ge=1, description="Page number (1-based)"),
    limit: int = Query(default=10, ge=1, le=100, description="Records per page"),
    db: Session = Depends(get_db),
):
    total = db.query(Customer).count()
    offset = (page - 1) * limit
    rows = db.query(Customer).order_by(Customer.customer_id).offset(offset).limit(limit).all()

    return PaginatedCustomersResponse(
        data=[CustomerSchema(**row.to_dict()) for row in rows],
        total=total,
        page=page,
        limit=limit,
    )


@app.get("/api/customers/{customer_id}", response_model=CustomerSchema, summary="Get single customer")
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    row = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Customer '{customer_id}' not found")
    return CustomerSchema(**row.to_dict())


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
