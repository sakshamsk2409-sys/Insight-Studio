from functools import lru_cache
from app.services.dataset_service import DatasetService


@lru_cache(maxsize=1)
def get_dataset_service() -> DatasetService:
    return DatasetService()
