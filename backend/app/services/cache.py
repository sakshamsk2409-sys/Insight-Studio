from typing import Any, Dict, Tuple


class DatasetCache:
    """In-memory profile & quality cache invalidated whenever a dataset changes."""

    def __init__(self) -> None:
        self._store: Dict[Tuple[str, str], Any] = {}

    def get(self, dataset_id: str, key: str) -> Any:
        return self._store.get((dataset_id, key))

    def set(self, dataset_id: str, key: str, value: Any) -> None:
        self._store[(dataset_id, key)] = value

    def invalidate(self, dataset_id: str) -> None:
        keys_to_remove = [k for k in self._store if k[0] == dataset_id]
        for k in keys_to_remove:
            del self._store[k]
