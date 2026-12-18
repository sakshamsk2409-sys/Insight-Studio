from fastapi.testclient import TestClient
from tests.conftest import upload_sample


def test_dashboard_persistence_and_exports(client: TestClient) -> None:
    body = upload_sample(client, "retail_sales.csv")
    ds_id = body["dataset"]["id"]
    col_map = {c["original_name"]: c["internal_id"] for c in body["columns"]}

    # Create dashboard
    create_resp = client.post(
        "/api/dashboards",
        json={
            "name": "Executive Sales Board",
            "description": "Regional revenue & margin KPIs",
            "dataset_id": ds_id,
            "global_filters": [{"column_id": col_map["Region"], "operator": "eq", "value": "Europe"}],
            "charts": [
                {
                    "id": "chart-1",
                    "title": "Revenue by Category",
                    "width": "half",
                    "config": {
                        "chart_type": "bar",
                        "x_column": col_map["Product Category"],
                        "y_column": col_map["Revenue"],
                        "aggregation": "sum",
                    },
                }
            ],
        },
    )
    assert create_resp.status_code == 200, create_resp.text
    dash = create_resp.json()
    dash_id = dash["id"]
    assert dash["dataset_id"] == ds_id

    # Reopen dashboard
    get_resp = client.get(f"/api/dashboards/{dash_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Executive Sales Board"

    # Update dashboard
    upd = client.put(f"/api/dashboards/{dash_id}", json={"name": "Q1 Sales Board"})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Q1 Sales Board"

    # Exports: Filtered CSV, JSON, HTML, PDF
    csv_r = client.post(
        f"/api/datasets/{ds_id}/export/csv",
        json={"filters": [{"column_id": col_map["Region"], "operator": "eq", "value": "Europe"}]},
    )
    assert csv_r.status_code == 200
    assert "Order ID,Order Date" in csv_r.text
    assert "Europe" in csv_r.text
    assert "North America" not in csv_r.text

    json_r = client.post(f"/api/datasets/{ds_id}/export/json", json={})
    assert json_r.status_code == 200
    assert json_r.json()["overview"]["row_count"] == 120

    html_r = client.post(f"/api/datasets/{ds_id}/export/html", json={})
    assert html_r.status_code == 200
    assert "Insight Studio" in html_r.text

    pdf_r = client.post(f"/api/datasets/{ds_id}/export/pdf", json={})
    assert pdf_r.status_code == 200
    assert pdf_r.content.startswith(b"%PDF")

    # Delete dashboard
    del_r = client.delete(f"/api/dashboards/{dash_id}")
    assert del_r.status_code == 200
