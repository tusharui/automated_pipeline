from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.trigger_dagrun import TriggerDagRunOperator

with DAG(
    dag_id="weather_pipeline",
    description="Fetch, ingest, and transform weather data",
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

    run_dbt = TriggerDagRunOperator(
        task_id="run_dbt",
        trigger_dag_id="weather_dbt",
        wait_for_completion=True,
    )

    fetch_weather >> ingest_weather >> run_dbt
