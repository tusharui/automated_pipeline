import json
import os
import time

import requests

BASE = "http://superset:8088/api/v1"
USER = os.environ["SUPERSET_ADMIN_USERNAME"]
PASSWORD = os.environ["SUPERSET_ADMIN_PASSWORD"]
DB_USER = os.environ["WEATHER_READONLY_USER"]
DB_PASSWORD = os.environ["WEATHER_READONLY_PASSWORD"]


def login():
    for _ in range(30):
        try:
            response = requests.post(
                f"{BASE}/security/login",
                json={
                    "username": USER,
                    "password": PASSWORD,
                    "provider": "db",
                },
                timeout=5,
            )
            response.raise_for_status()
            return {"Authorization": f"Bearer {response.json()['access_token']}"}
        except requests.RequestException:
            time.sleep(2)
    raise RuntimeError("superset API unavailable")


def get_or_create(session, endpoint, payload, name_field):
    response = session.get(f"{BASE}/{endpoint}", params={"q": "(page_size:100)"}, timeout=10)
    response.raise_for_status()
    for item in response.json().get("result", []):
        if item.get(name_field) == payload[name_field]:
            return item["id"]
    response = session.post(f"{BASE}/{endpoint}", json=payload, timeout=10)
    if not response.ok:
        raise RuntimeError(f"create {endpoint} failed: {response.text}")
    return response.json()["id"]


def main():
    session = requests.Session()
    session.headers.update(login())
    csrf = session.get(f"{BASE}/security/csrf_token", timeout=10).json()["result"]
    session.headers["X-CSRFToken"] = csrf

    db_id = get_or_create(
        session,
        "database",
        {
            "database_name": "weather",
            "sqlalchemy_uri": f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@postgres:5432/weather",
            "expose_in_sqllab": True,
        },
        name_field="database_name",
    )

    dataset_id = get_or_create(
        session,
        "dataset",
        {
            "database": db_id,
            "schema": "public",
            "table_name": "stg_weather_readings",
        },
        name_field="table_name",
    )

    columns = ["fetched_at", "temperature_c", "humidity_percent", "wind_kmh"]
    form_data = {
        "datasource": f"{dataset_id}__table",
        "viz_type": "table",
        "query_mode": "raw",
        "metrics": [],
        "groupby": [],
        "row_limit": 50,
        "all_columns": columns,
    }
    query_context = json.dumps(
        {
            "datasource": {"id": dataset_id, "type": "table"},
            "queries": [{"columns": columns, "metrics": [], "groupby": [], "row_limit": 50}],
            "form_data": form_data,
        }
    )
    dashboard_id = get_or_create(
        session,
        "dashboard",
        {"dashboard_title": "Weather Pipeline"},
        name_field="dashboard_title",
    )

    chart_id = get_or_create(
        session,
        "chart",
        {
            "datasource_id": dataset_id,
            "datasource_type": "table",
            "viz_type": "table",
            "slice_name": "Latest Weather Readings",
            "params": json.dumps(form_data),
            "query_context": query_context,
            "dashboards": [dashboard_id],
        },
        name_field="slice_name",
    )
    response = session.put(
        f"{BASE}/chart/{chart_id}",
        json={
            "params": json.dumps(form_data),
            "query_context": query_context,
            "dashboards": [dashboard_id],
        },
        timeout=10,
    )
    if not response.ok:
        raise RuntimeError(f"chart update failed: {response.text}")

    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "HEADER_ID": {
            "id": "HEADER_ID",
            "type": "HEADER",
            "meta": {"text": "Weather Pipeline"},
        },
        "GRID_ID": {
            "type": "GRID",
            "id": "GRID_ID",
            "children": ["ROW_ID"],
            "parents": ["ROOT_ID"],
        },
        "ROW_ID": {
            "type": "ROW",
            "id": "ROW_ID",
            "children": [f"CHART-{chart_id}"],
            "meta": {"0": "ROOT_ID", "background": "BACKGROUND_TRANSPARENT"},
            "parents": ["ROOT_ID", "GRID_ID"],
        },
        f"CHART-{chart_id}": {
            "type": "CHART",
            "id": f"CHART-{chart_id}",
            "children": [],
            "meta": {
                "chartId": chart_id,
                "height": 50,
                "sliceName": "Latest Weather Readings",
                "width": 12,
            },
            "parents": ["ROOT_ID", "GRID_ID", "ROW_ID"],
        },
    }
    response = session.put(
        f"{BASE}/dashboard/{dashboard_id}",
        json={"position_json": json.dumps(layout)},
        timeout=10,
    )
    if not response.ok:
        raise RuntimeError(f"dashboard layout failed: {response.text}")
    print(f"dashboard ready: http://localhost:8088/superset/dashboard/{dashboard_id}/")


if __name__ == "__main__":
    main()
