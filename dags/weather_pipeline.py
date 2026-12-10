from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="weather_pipeline",
    description="Fetch weather data and ingest it into Postgres",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["weather", "pipeline"],
) as dag:
    fetch_weather = BashOperator(
        task_id="fetch_weather",
        bash_command="python /opt/airflow/api_request.py",
    )

    ingest_weather = BashOperator(
        task_id="ingest_weather",
        bash_command="python /opt/airflow/ingest.py --input /opt/airflow/data/weather.json",
    )

    fetch_weather >> ingest_weather
