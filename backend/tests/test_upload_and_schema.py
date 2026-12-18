from fastapi.testclient import TestClient
from tests.conftest import upload_sample


def test_upload_valid_samples_and_schema_detection(client: TestClient) -> None:
    for fname in (
        "retail_sales.csv",
        "students.csv",
        "financial_transactions.csv",
        "sensor_measurements.csv",
        "customer_records.csv",
    ):
        data = upload_sample(client, fname)
        assert data["dataset"]["row_count"] >= 80
        assert len(data["columns"]) >= 7
        types = {c["original_name"]: c["effective_type"] for c in data["columns"]}
        assert any(t == "numeric" for t in types.values())


def test_upload_spaces_in_headers_and_semicolon_delimiter(client: TestClient) -> None:
    csv_bytes = b"Full Name;Monthly Spend;Signup Date\nAlice;1200.50;2026-01-05\nBob;850.00;2026-02-10\n"
    resp = client.post("/api/datasets/upload", files={"file": ("semi.csv", csv_bytes, "text/csv")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["dataset"]["delimiter"] == ";"
    names = [c["original_name"] for c in body["columns"]]
    assert names == ["Full Name", "Monthly Spend", "Signup Date"]
    types = {c["original_name"]: c["effective_type"] for c in body["columns"]}
    assert types["Monthly Spend"] == "numeric"
    assert types["Signup Date"] == "datetime"


def test_duplicate_column_headers_preserved(client: TestClient) -> None:
    csv_bytes = b"Item,Amount,Amount\nPen,10,20\nBook,30,40\n"
    resp = client.post("/api/datasets/upload", files={"file": ("dup_cols.csv", csv_bytes, "text/csv")})
    assert resp.status_code == 200
    body = resp.json()
    names = [c["original_name"] for c in body["columns"]]
    assert names == ["Item", "Amount", "Amount (2)"]
    assert any("Duplicate header" in w for w in body["warnings"])


def test_invalid_uploads_rejected_cleanly(client: TestClient) -> None:
    # Empty file
    r1 = client.post("/api/datasets/upload", files={"file": ("empty.csv", b"", "text/csv")})
    assert r1.status_code == 400
    assert "empty" in r1.json()["detail"].lower()

    # Non-CSV extension
    r2 = client.post("/api/datasets/upload", files={"file": ("notes.txt", b"a,b\n1,2\n", "text/plain")})
    assert r2.status_code == 400

    # Invalid UTF-8 bytes
    r3 = client.post("/api/datasets/upload", files={"file": ("bad.csv", b"a,b\n\xff\xfe,2\n", "text/csv")})
    assert r3.status_code == 400

    # Header-only CSV
    r4 = client.post("/api/datasets/upload", files={"file": ("no_rows.csv", b"col1,col2\n", "text/csv")})
    assert r4.status_code == 400


def test_mixed_types_ambiguous_conversion_confirmation(client: TestClient) -> None:
    body = upload_sample(client, "mixed_types.csv")
    ds_id = body["dataset"]["id"]
    assert body["dataset"]["has_pending_confirmations"] is True
    amb_cols = {a["original_name"]: a for a in body["ambiguous_conversions"]}
    assert "Gross Amount" in amb_cols
    assert "Order Date" in amb_cols

    decisions = {a["column_id"]: a["suggested_type"] for a in body["ambiguous_conversions"]}
    confirm_resp = client.post(f"/api/datasets/{ds_id}/confirm-conversions", json={"decisions": decisions})
    assert confirm_resp.status_code == 200
    confirmed = confirm_resp.json()
    assert confirmed["dataset"]["has_pending_confirmations"] is False
    types = {c["original_name"]: c["effective_type"] for c in confirmed["columns"]}
    assert types["Gross Amount"] == "numeric"
    assert types["Order Date"] == "datetime"
