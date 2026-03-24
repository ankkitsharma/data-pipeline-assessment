# Data Pipeline Assessment

A complete data pipeline project consisting of:

- **mock-server** – Flask REST API that serves 22 customer records from a JSON file (port 5000)
- **pipeline-service** – FastAPI service that ingests data from the mock server into PostgreSQL via [dlt](https://dlthub.com/) (port 8000)
- **postgres** – PostgreSQL 15 database (port 5432)

---

## Project Structure

```
project-root/
├── docker-compose.yml
├── README.md
├── mock-server/
│   ├── app.py
│   ├── data/customers.json
│   ├── Dockerfile
│   └── requirements.txt
└── pipeline-service/
    ├── main.py
    ├── models/
    │   ├── __init__.py
    │   └── customer.py
    ├── services/
    │   ├── __init__.py
    │   └── ingestion.py
    ├── database.py
    ├── Dockerfile
    └── requirements.txt
```

---

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) 20.10+
- [Docker Compose](https://docs.docker.com/compose/install/) v2+

---

## Quick Start

### 1. Clone / download the repository

```bash
cd data-pipeline-assessment
```

### 2. Build and start all services

```bash
docker compose up --build
```

Docker Compose will:

1. Start PostgreSQL and wait until it is healthy.
2. Build and start the mock server; wait until its `/api/health` endpoint responds.
3. Build and start the pipeline service.

### 3. Verify all services are running

```bash
docker compose ps
```

All three services (`postgres`, `mock-server`, `pipeline-service`) should show status **running**.

### 4. Trigger the ingestion pipeline

```bash
curl -X POST http://localhost:8000/api/ingest
```

Expected response:

```json
{ "status": "success", "records_processed": 22 }
```

### 5. Query the ingested data

```bash
curl "http://localhost:8000/api/customers?page=1&limit=5"
```

### 6. Stop all services

```bash
docker compose down
# To also remove the postgres volume:
docker compose down -v
```

---

## API Reference

### Mock Server (port 5000)

| Method | Path                  | Description             |
| ------ | --------------------- | ----------------------- |
| GET    | `/api/health`         | Health check            |
| GET    | `/api/customers`      | Paginated customer list |
| GET    | `/api/customers/{id}` | Single customer by ID   |

#### `GET /api/customers`

Query parameters:

| Parameter | Type    | Default | Description              |
| --------- | ------- | ------- | ------------------------ |
| `page`    | integer | `1`     | Page number (1-based)    |
| `limit`   | integer | `10`    | Records per page (1–100) |

Example response:

```json
{
  "data": [
    {
      "customer_id": "CUST-001",
      "first_name": "Alice",
      "last_name": "Johnson",
      "email": "alice.johnson@example.com",
      "phone": "+1-555-101-0001",
      "address": "123 Maple Street, Springfield, IL 62701",
      "date_of_birth": "1985-03-15",
      "account_balance": 12450.75,
      "created_at": "2022-01-10T08:30:00Z"
    }
  ],
  "total": 22,
  "page": 1,
  "limit": 10
}
```

#### `GET /api/customers/{id}`

Returns a single customer object or `404` if not found.

---

### Pipeline Service (port 8000)

| Method | Path                  | Description                                                |
| ------ | --------------------- | ---------------------------------------------------------- |
| GET    | `/api/health`         | Health check                                               |
| POST   | `/api/ingest`         | Fetch all data from mock server and upsert into PostgreSQL |
| GET    | `/api/customers`      | Paginated list from PostgreSQL                             |
| GET    | `/api/customers/{id}` | Single customer from PostgreSQL or 404                     |

Interactive API docs are available at:

- Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
- ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)

#### `POST /api/ingest`

No request body required. Fetches all pages from the mock server automatically, then upserts records into PostgreSQL using dlt (merge write disposition on `customer_id`).

Example response:

```json
{ "status": "success", "records_processed": 22 }
```

#### `GET /api/customers`

Query parameters:

| Parameter | Type    | Default | Description              |
| --------- | ------- | ------- | ------------------------ |
| `page`    | integer | `1`     | Page number (1-based)    |
| `limit`   | integer | `10`    | Records per page (1–100) |

Example response:

```json
{
  "data": [...],
  "total": 22,
  "page": 1,
  "limit": 10
}
```

#### `GET /api/customers/{id}`

Returns a single customer or HTTP 404.

---

## Database Schema

Table: `customers` (PostgreSQL)

| Column            | Type          | Constraints |
| ----------------- | ------------- | ----------- |
| `customer_id`     | VARCHAR(50)   | PRIMARY KEY |
| `first_name`      | VARCHAR(100)  | NOT NULL    |
| `last_name`       | VARCHAR(100)  | NOT NULL    |
| `email`           | VARCHAR(255)  | NOT NULL    |
| `phone`           | VARCHAR(20)   |             |
| `address`         | TEXT          |             |
| `date_of_birth`   | DATE          |             |
| `account_balance` | DECIMAL(15,2) |             |
| `created_at`      | TIMESTAMP     |             |

---

## Architecture

```
┌─────────────────┐        HTTP GET /api/customers        ┌─────────────────┐
│ pipeline-service│ ────────────────────────────────────> │   mock-server   │
│  (FastAPI :8000)│ <──────────────────────────────────── │  (Flask :5000)  │
└────────┬────────┘       paginated JSON responses        └─────────────────┘
         │
         │  SQLAlchemy upsert
         v
┌─────────────────┐
│    PostgreSQL   │
│    (:5432)      │
└─────────────────┘
```

### Ingestion flow

1. `POST /api/ingest` is called on the pipeline service.
2. The ingestion service fetches page 1 from the mock server with `limit=100`.
3. It compares the number of records fetched against the `total` field and keeps fetching until all records are retrieved.
4. The full list of records is passed to a `dlt` pipeline configured with:
   - `destination = postgres`
   - `write_disposition = merge`
   - `primary_key = customer_id`
5. After dlt completes, a bulk `INSERT ... ON CONFLICT (customer_id) DO UPDATE` statement is executed via SQLAlchemy to ensure the SQLAlchemy-managed `customers` table is also up to date.
6. The number of processed records is returned to the caller.

---

## Environment Variables

### pipeline-service

| Variable          | Default                                                     | Description                  |
| ----------------- | ----------------------------------------------------------- | ---------------------------- |
| `DATABASE_URL`    | `postgresql://postgres:password@localhost:5432/customer_db` | PostgreSQL connection string |
| `MOCK_SERVER_URL` | `http://localhost:5000`                                     | Base URL of the mock server  |

---

## Running Locally Without Docker

### mock-server

```bash
cd mock-server
pip install -r requirements.txt
python app.py
```

### pipeline-service

```bash
cd pipeline-service
pip install -r requirements.txt
export DATABASE_URL=postgresql://postgres:password@localhost:5432/customer_db
export MOCK_SERVER_URL=http://localhost:5000
python main.py
```

---

## Sample curl Commands

```bash
# Health checks
curl http://localhost:5000/api/health
curl http://localhost:8000/api/health

# List customers from mock server (page 2, 5 per page)
curl "http://localhost:5000/api/customers?page=2&limit=5"

# Get a single customer from mock server
curl http://localhost:5000/api/customers/CUST-003

# Trigger ingestion
curl -X POST http://localhost:8000/api/ingest

# List customers from pipeline service (after ingestion)
curl "http://localhost:8000/api/customers?page=1&limit=10"

# Get a single customer from pipeline service
curl http://localhost:8000/api/customers/CUST-001
```
