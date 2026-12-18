from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.api.deps import get_dataset_service
from app.main import create_app
from app.services.cache import DatasetCache
from app.services.dataset_service import DatasetService
from app.storage.file_store import LocalFileStore
from app.storage.sqlite_store import SQLiteMetadataStore

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "sample_data"


@pytest.fixture()
def test_service(tmp_path: Path) -> DatasetService:
    db_path = tmp_path / "test_insight.db"
    data_dir = tmp_path / "storage"
    return DatasetService(
        metadata_store=SQLiteMetadataStore(db_path),
        file_store=LocalFileStore(data_dir),
        cache=DatasetCache(),
    )


@pytest.fixture()
def client(test_service: DatasetService) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_dataset_service] = lambda: test_service
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def upload_sample(client: TestClient, filename: str) -> dict:
    content = (SAMPLE_DIR / filename).read_bytes()
    resp = client.post(
        "/api/datasets/upload",
        files={"file": (filename, content, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()
