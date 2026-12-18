from fastapi.testclient import TestClient
from tests.conftest import upload_sample


def test_structured_query_filters_and_aggregations(client: TestClient) -> None:
    body = upload_sample(client, "retail_sales.csv")
    ds_id = body["dataset"]["id"]
    col_map = {c["original_name"]: c["internal_id"] for c in body["columns"]}

    # Group by Region, sum Revenue, filter Revenue > 1000
    q_resp = client.post(
        "/api/query/run",
        json={
            "dataset_id": ds_id,
            "filters": [{"column_id": col_map["Revenue"], "operator": "gt", "value": 1000}],
            "filter_logic": "AND",
            "group_by": [col_map["Region"]],
            "aggregations": [
                {"column_id": col_map["Revenue"], "func": "sum", "alias": "total_rev"},
                {"column_id": col_map["Units Sold"], "func": "avg", "alias": "avg_units"},
            ],
            "sort_by": [{"column_id": "total_rev", "direction": "desc"}],
            "limit": 10,
        },
    )
    assert q_resp.status_code == 200, q_resp.text
    res = q_resp.json()
    assert res["returned_rows"] > 0
    assert res["suggested_chart"] is not None
    assert "Region" in res["summary_english"]


def test_query_rejects_invalid_numeric_agg_on_text_column(client: TestClient) -> None:
    body = upload_sample(client, "retail_sales.csv")
    ds_id = body["dataset"]["id"]
    col_map = {c["original_name"]: c["internal_id"] for c in body["columns"]}

    r = client.post(
        "/api/query/run",
        json={
            "dataset_id": ds_id,
            "aggregations": [{"column_id": col_map["Region"], "func": "sum"}],
        },
    )
    assert r.status_code == 400


def test_natural_language_parser_examples_and_safety(client: TestClient) -> None:
    body = upload_sample(client, "retail_sales.csv")
    ds_id = body["dataset"]["id"]

    # 1. Total revenue by region
    r1 = client.post("/api/query/parse-nl", json={"dataset_id": ds_id, "prompt": "Show total revenue by region"})
    assert r1.status_code == 200
    p1 = r1.json()
    assert p1["understood"] is True
    assert p1["structured_query"] is not None

    # Execute the interpreted query
    exec1 = client.post("/api/query/run", json=p1["structured_query"])
    assert exec1.status_code == 200
    assert exec1.json()["returned_rows"] == 4

    # 2. Top 3 product category
    r2 = client.post("/api/query/parse-nl", json={"dataset_id": ds_id, "prompt": "Show top 3 product category"})
    assert r2.status_code == 200
    assert r2.json()["understood"] is True
    assert r2.json()["structured_query"]["limit"] == 3

    # 3. Filter where revenue is above 5000
    r3 = client.post("/api/query/parse-nl", json={"dataset_id": ds_id, "prompt": "Filter records where revenue is above 5000"})
    assert r3.status_code == 200
    assert r3.json()["understood"] is True

    # 4. Monthly trends
    r4 = client.post("/api/query/parse-nl", json={"dataset_id": ds_id, "prompt": "Show monthly trends of profit"})
    assert r4.status_code == 200
    assert r4.json()["understood"] is True

    # 5. Unsupported predictive request honestly rejected
    r5 = client.post("/api/query/parse-nl", json={"dataset_id": ds_id, "prompt": "Predict revenue for next year"})
    assert r5.status_code == 200
    assert r5.json()["understood"] is False
