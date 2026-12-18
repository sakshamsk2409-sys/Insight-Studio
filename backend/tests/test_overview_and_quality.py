from fastapi.testclient import TestClient
from tests.conftest import upload_sample


def test_overview_and_paginated_preview(client: TestClient) -> None:
    body = upload_sample(client, "retail_sales.csv")
    ds_id = body["dataset"]["id"]

    ov = client.get(f"/api/datasets/{ds_id}/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["row_count"] == 120
    assert ov_data["column_count"] == 11
    assert ov_data["numeric_columns"] >= 4
    assert len(ov_data["numeric_summary"]) >= 4

    # Server-side pagination + search + head/tail
    p1 = client.get(f"/api/datasets/{ds_id}/preview?page=1&page_size=20")
    assert p1.status_code == 200
    assert len(p1.json()["rows"]) == 20
    assert p1.json()["total_pages"] == 6

    tail_r = client.get(f"/api/datasets/{ds_id}/preview?mode=tail&page_size=5")
    assert tail_r.status_code == 200
    assert len(tail_r.json()["rows"]) == 5

    search_r = client.get(f"/api/datasets/{ds_id}/preview?search=Europe")
    assert search_r.status_code == 200
    assert search_r.json()["total_rows"] > 0
    assert search_r.json()["total_rows"] < 120


def test_quality_diagnostics_transform_undo_and_reset(client: TestClient) -> None:
    body = upload_sample(client, "duplicate_rows.csv")
    ds_id = body["dataset"]["id"]

    qual = client.get(f"/api/datasets/{ds_id}/quality")
    assert qual.status_code == 200
    assert qual.json()["duplicate_rows"] == 3

    # Preview remove duplicates (should not mutate)
    prev = client.post(
        f"/api/datasets/{ds_id}/transform",
        json={"operation": "remove_duplicates", "preview_only": True},
    )
    assert prev.status_code == 200
    assert prev.json()["rows_before"] == 10
    assert prev.json()["rows_after"] == 7

    ov_before = client.get(f"/api/datasets/{ds_id}/overview").json()
    assert ov_before["row_count"] == 10

    # Apply remove duplicates
    apply_r = client.post(
        f"/api/datasets/{ds_id}/transform",
        json={"operation": "remove_duplicates", "preview_only": False},
    )
    assert apply_r.status_code == 200
    assert apply_r.json()["rows_after"] == 7
    assert len(apply_r.json()["history"]) == 1

    # Rename a column then undo it
    col_id = body["columns"][1]["internal_id"]
    rename_r = client.post(
        f"/api/datasets/{ds_id}/transform",
        json={
            "operation": "rename_column",
            "columns": [col_id],
            "params": {"new_name": "Employee Name"},
            "preview_only": False,
        },
    )
    assert rename_r.status_code == 200
    detail = client.get(f"/api/datasets/{ds_id}").json()
    assert any(c["original_name"] == "Employee Name" for c in detail["columns"])

    # Undo rename
    undo_r = client.post(f"/api/datasets/{ds_id}/undo")
    assert undo_r.status_code == 200
    assert len(undo_r.json()) == 1
    detail_after_undo = client.get(f"/api/datasets/{ds_id}").json()
    assert any(c["original_name"] == "Full Name" for c in detail_after_undo["columns"])

    # Reset to original
    reset_r = client.post(f"/api/datasets/{ds_id}/reset")
    assert reset_r.status_code == 200
    assert reset_r.json() == []
    ov_reset = client.get(f"/api/datasets/{ds_id}/overview").json()
    assert ov_reset["row_count"] == 10


def test_missing_values_fill_and_constant_detection(client: TestClient) -> None:
    body = upload_sample(client, "missing_values_edge.csv")
    ds_id = body["dataset"]["id"]

    qual = client.get(f"/api/datasets/{ds_id}/quality").json()
    assert "Constant Flag" in qual["constant_columns"]

    # Fill numeric median
    r = client.post(
        f"/api/datasets/{ds_id}/transform",
        json={"operation": "fill_numeric_median", "preview_only": False},
    )
    assert r.status_code == 200
    qual2 = client.get(f"/api/datasets/{ds_id}/quality").json()
    score_col = next(c for c in qual2["columns"] if c["original_name"] == "Score Value")
    assert score_col["missing_count"] == 0
