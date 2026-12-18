from fastapi.testclient import TestClient
from tests.conftest import upload_sample


def test_statistics_summary_crosstab_and_regression(client: TestClient) -> None:
    body = upload_sample(client, "students.csv")
    ds_id = body["dataset"]["id"]
    col_map = {c["original_name"]: c["internal_id"] for c in body["columns"]}

    st = client.get(f"/api/datasets/{ds_id}/statistics")
    assert st.status_code == 200
    st_data = st.json()
    assert len(st_data["descriptive"]) >= 5
    assert st_data["pearson_correlation"] is not None
    assert "causation" in st_data["pearson_correlation"]["causation_note"].lower()
    assert len(st_data["confidence_intervals"]) >= 5

    # Crosstab Department vs Scholarship
    ct = client.post(
        f"/api/datasets/{ds_id}/statistics/crosstab",
        json={"row_column_id": col_map["Department"], "col_column_id": col_map["Scholarship"]},
    )
    assert ct.status_code == 200
    assert ct.json()["grand_total"] == 90

    # Regression Study Hours vs Final Score
    reg = client.post(
        f"/api/datasets/{ds_id}/statistics/regression",
        json={"x_column_id": col_map["Study Hours Per Week"], "y_column_id": col_map["Final Score"]},
    )
    assert reg.status_code == 200
    assert reg.json()["r_squared"] > 0.2


def test_outliers_detected_in_financial_transactions(client: TestClient) -> None:
    body = upload_sample(client, "financial_transactions.csv")
    ds_id = body["dataset"]["id"]

    st = client.get(f"/api/datasets/{ds_id}/statistics").json()
    amt_outliers = next(o for o in st["outliers"] if o["original_name"] == "Amount")
    assert amt_outliers["iqr_outlier_count"] >= 2


def test_chart_recommendations_and_plotly_render(client: TestClient) -> None:
    body = upload_sample(client, "retail_sales.csv")
    ds_id = body["dataset"]["id"]

    rec_resp = client.get(f"/api/datasets/{ds_id}/charts/recommendations")
    assert rec_resp.status_code == 200
    recs = rec_resp.json()["recommendations"]
    assert len(recs) >= 4
    assert all(r["reason"] for r in recs)

    for rec in recs[:5]:
        render_resp = client.post(
            "/api/charts/render",
            json={"dataset_id": ds_id, "config": rec["config"]},
        )
        assert render_resp.status_code == 200, render_resp.text
        assert len(render_resp.json()["data"]) >= 1
