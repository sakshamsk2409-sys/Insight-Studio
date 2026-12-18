import re
import shutil
from pathlib import Path
from app.storage.base import DatasetBlobStore

SAFE_ID_RE = re.compile(r"^[a-f0-9\-]{8,64}$")


class LocalFileStore(DatasetBlobStore):
    """Local filesystem store that isolates every dataset inside a validated ID directory."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir.resolve()
        self.datasets_dir = self.base_dir / "datasets"
        self.datasets_dir.mkdir(parents=True, exist_ok=True)

    def _dataset_dir(self, dataset_id: str) -> Path:
        if not SAFE_ID_RE.match(dataset_id):
            raise ValueError("Invalid dataset identifier format.")
        target = (self.datasets_dir / dataset_id).resolve()
        if target.parent != self.datasets_dir:
            raise ValueError("Unsafe dataset path rejected.")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def save_original_bytes(self, dataset_id: str, content: bytes) -> str:
        d = self._dataset_dir(dataset_id)
        path = d / "original.csv"
        path.write_bytes(content)
        return str(path)

    def read_original_bytes(self, dataset_id: str) -> bytes:
        d = self._dataset_dir(dataset_id)
        path = d / "original.csv"
        if not path.exists():
            raise FileNotFoundError("Original dataset file not found.")
        return path.read_bytes()

    def save_working_csv(self, dataset_id: str, csv_text: str) -> str:
        d = self._dataset_dir(dataset_id)
        path = d / "working.csv"
        path.write_text(csv_text, encoding="utf-8")
        return str(path)

    def read_working_csv(self, dataset_id: str) -> str:
        d = self._dataset_dir(dataset_id)
        path = d / "working.csv"
        if not path.exists():
            raise FileNotFoundError("Working dataset file not found.")
        return path.read_text(encoding="utf-8")

    def save_snapshot_csv(self, dataset_id: str, step: int, csv_text: str) -> str:
        d = self._dataset_dir(dataset_id) / "snapshots"
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"step_{step}.csv"
        path.write_text(csv_text, encoding="utf-8")
        return str(path)

    def save_snapshot_meta(self, dataset_id: str, step: int, meta_json: str) -> None:
        d = self._dataset_dir(dataset_id) / "snapshots"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"step_{step}.meta.json").write_text(meta_json, encoding="utf-8")

    def read_snapshot_csv(self, dataset_id: str, step: int) -> str:
        d = self._dataset_dir(dataset_id) / "snapshots"
        path = d / f"step_{step}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Snapshot for step {step} not found.")
        return path.read_text(encoding="utf-8")

    def read_snapshot_meta(self, dataset_id: str, step: int) -> str | None:
        d = self._dataset_dir(dataset_id) / "snapshots"
        path = d / f"step_{step}.meta.json"
        return path.read_text(encoding="utf-8") if path.exists() else None

    def delete_snapshots_from(self, dataset_id: str, step: int) -> None:
        d = self._dataset_dir(dataset_id) / "snapshots"
        if not d.exists():
            return
        for p in d.glob("step_*"):
            try:
                s = int(p.name.split("_")[1].split(".")[0])
                if s >= step:
                    p.unlink()
            except (IndexError, ValueError):
                continue

    def reset_to_original_csv(self, dataset_id: str, original_csv_text: str) -> None:
        self.save_working_csv(dataset_id, original_csv_text)
        snap_dir = self._dataset_dir(dataset_id) / "snapshots"
        if snap_dir.exists():
            shutil.rmtree(snap_dir, ignore_errors=True)

    def delete_dataset_files(self, dataset_id: str) -> None:
        if not SAFE_ID_RE.match(dataset_id):
            raise ValueError("Invalid dataset identifier format.")
        target = (self.datasets_dir / dataset_id).resolve()
        if target.parent == self.datasets_dir and target.exists():
            shutil.rmtree(target, ignore_errors=True)
