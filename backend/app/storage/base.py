from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class DatasetBlobStore(ABC):
    """Abstract dataset file storage interface for local or future cloud backends."""

    @abstractmethod
    def save_original_bytes(self, dataset_id: str, content: bytes) -> str:
        raise NotImplementedError

    @abstractmethod
    def save_working_csv(self, dataset_id: str, csv_text: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def read_working_csv(self, dataset_id: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def save_snapshot_csv(self, dataset_id: str, step: int, csv_text: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def read_snapshot_csv(self, dataset_id: str, step: int) -> str:
        raise NotImplementedError

    @abstractmethod
    def reset_to_original_csv(self, dataset_id: str, original_csv_text: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def delete_dataset_files(self, dataset_id: str) -> None:
        raise NotImplementedError


class MetadataStore(ABC):
    """Abstract metadata and dashboard store interface."""

    @abstractmethod
    def init_db(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def upsert_dataset(self, record: Dict[str, Any]) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def list_datasets(self) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def delete_dataset(self, dataset_id: str) -> None:
        raise NotImplementedError
