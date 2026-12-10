# Automated Weather Data Pipeline

End-to-end automated data pipeline that extracts live weather telemetry from the Open-Meteo API using Python, loads raw JSON payloads idempotently into PostgreSQL, transforms raw records into analytics-ready tables with dbt, orchestrates the workflow with Apache Airflow, and visualizes the results in Apache Superset.

## Architecture

```mermaid
flowchart TB
    subgraph Pipeline["Automated Data Pipeline"]
        direction LR
        API(["Live Data API<br/>(Open-Meteo)"]) --> Extract["Extract Data with Python<br/>(api_request.py)"]
        Extract --> Load["Load into Data (Postgres)<br/>(ingest.py + weather_readings)"]
        Load --> Transform["Transform using dbt<br/>(stg_weather_readings)"]
        Transform --> Report["Final Result with Report<br/>(Apache Superset Dashboard)"]
    end

    Airflow(["Airflow<br/>Automate and Orchestrate"])

    Extract <-->|"orchestrates"| Airflow
    Load <-->|"orchestrates"| Airflow
    Transform <-->|"orchestrates"| Airflow
```

## Tech Stack

| Layer | Technology | Role |
| --- | --- | --- |
| Extraction | Python (`requests`) | Fetches and validates current weather metrics with retries and atomic file writes |
| Storage | PostgreSQL 16 | Stores raw JSONB payloads (`weather_readings`) and transformed models (`stg_weather_readings`) |
| Ingestion | Python (`psycopg2`) | Idempotent upsert (`ON CONFLICT (source, fetched_at) DO NOTHING`) into PostgreSQL |
| Transformation | dbt Core (`dbt-postgres` 1.8) | Materializes staging models (`stg_weather_readings`) from raw source tables |
| Orchestration | Apache Airflow 2.10 | Schedules and chains `fetch_weather` → `ingest_weather` → `weather_dbt` |
| BI & Reporting | Apache Superset 4.1 | Connects via read-only database role (`weather_readonly`) to serve the `Weather Pipeline` dashboard |
| Infrastructure | Docker & Docker Compose | Containerized multi-service stack with health checks and isolated volumes |

## Project Structure

```text
.
├── api_request.py                      # API extraction stage (Open-Meteo -> data/weather.json)
├── ingest.py                           # PostgreSQL ingestion stage (data/weather.json -> weather_readings)
├── superset_bootstrap.py               # Automated Superset datasource, chart, and dashboard provisioning
├── dags/
│   ├── weather_pipeline.py             # End-to-end DAG: fetch_weather -> ingest_weather -> run_dbt
│   ├── weather_ingest.py               # Standalone ingestion DAG
│   └── weather_dbt.py                  # dbt transformation DAG
├── dbt/
│   ├── dbt_project.yml                 # dbt project configuration
│   ├── profiles.yml                    # dbt PostgreSQL connection profile
│   └── models/
│       ├── sources.yml                 # Raw PostgreSQL source definitions
│       └── stg_weather_readings.sql    # Staging analytics model
├── db/
│   └── init/
│       ├── 001_create_weather_readings.sql  # Raw table schema & unique idempotency index
│       └── 002_weather_readonly.sh          # Read-only role provisioning for BI access
├── tests/
│   ├── test_api_request.py             # Unit tests for API extraction
│   ├── test_ingest.py                  # Unit tests for ingestion logic
│   └── test_ingest_integration.py      # Live PostgreSQL idempotency integration test
├── Dockerfile                          # Custom Airflow image with dbt-postgres
├── Dockerfile.superset                 # Custom Superset image with psycopg2-binary
├── docker-compose.yml                  # Multi-container stack definition
├── requirements.txt                    # Local Python dependencies
└── .env.example                        # Environment variable template
```

## Quick Start

### 1. Configure Environment

Copy the template and set credentials:

```powershell
Copy-Item .env.example .env
```

### 2. Start the Stack

Build and launch PostgreSQL, Airflow, dbt, and Superset:

```powershell
docker compose up -d --build
```

Provision the Superset datasource, chart, and dashboard:

```powershell
docker compose run --rm superset-bootstrap
```

### 3. Trigger the Pipeline

Trigger the full orchestrated pipeline in Airflow (`fetch_weather` → `ingest_weather` → `run_dbt`):

```powershell
docker compose exec -T airflow-scheduler airflow dags unpause weather_pipeline
docker compose exec -T airflow-scheduler airflow dags unpause weather_dbt
docker compose exec -T airflow-scheduler airflow dags trigger weather_pipeline
```

Or run the stages directly from the CLI:

```powershell
python api_request.py
python ingest.py
docker compose run --rm dbt run --project-dir /usr/app --profiles-dir /usr/app
```

### 4. Access Interfaces

| Service | URL | Credentials |
| --- | --- | --- |
| Apache Airflow UI | `http://localhost:8080` | `AIRFLOW_ADMIN_USERNAME` / `AIRFLOW_ADMIN_PASSWORD` in `.env` |
| Apache Superset Dashboard | `http://localhost:8088/superset/dashboard/1/` | `SUPERSET_ADMIN_USERNAME` / `SUPERSET_ADMIN_PASSWORD` in `.env` |
| PostgreSQL | `127.0.0.1:5432` | `POSTGRES_USER` / `POSTGRES_PASSWORD` in `.env` |

## Testing

Run unit and live PostgreSQL integration tests:

```powershell
python -m unittest discover -s tests -v
```

## Production & Reliability Design

- **Atomic File Writes:** `api_request.py` writes to a temporary file and atomically replaces `data/weather.json` so downstream readers never see partial payloads.
- **Database-Enforced Idempotency:** `weather_readings` enforces a unique index on `(source, fetched_at)` paired with `ON CONFLICT DO NOTHING`, preventing duplicate rows across retries or overlapping DAG runs.
- **Concurrency Control:** DAGs enforce `max_active_runs=1` to serialize pipeline executions.
- **Least-Privilege BI Access:** Superset queries PostgreSQL through a dedicated `weather_readonly` role with `SELECT`-only privileges, while `5432` is bound strictly to `127.0.0.1`.
