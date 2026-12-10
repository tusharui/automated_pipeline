from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="weather_ingest",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
) as dag:
    BashOperator(
        task_id="ingest_weather",
        bash_command="python /opt/airflow/ingest.py --input /opt/airflow/data/weather.json",
    )
