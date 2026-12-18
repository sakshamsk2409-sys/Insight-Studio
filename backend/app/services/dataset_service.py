import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple
import pandas as pd
from app.analytics.csv_ingestion import (
    CSVValidationError,
    apply_column_conversion,
    parse_csv_bytes,
)
from app.analytics.profiler import build_dataset_overview, build_dataset_preview
from app.analytics.schema_detector import build_column_schemas
from app.config import settings
from app.schemas.dataset import (
    AmbiguousConversion,
    ColumnSchema,
    ColumnType,
    DatasetDetailResponse,
    DatasetMetadata,
    DatasetOverview,
    DatasetPreviewResponse,
    DatasetUploadResponse,
)
from app.services.cache import DatasetCache
from app.storage.file_store import LocalFileStore
from app.storage.sqlite_store import SQLiteMetadataStore


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _df_to_csv_text(df: pd.DataFrame) -> str:
    return df.to_csv(index=False)


class DatasetService:
    def __init__(
        self,
        metadata_store: Optional[SQLiteMetadataStore] = None,
        file_store: Optional[LocalFileStore] = None,
        cache: Optional[DatasetCache] = None,
    ) -> None:
        self.metadata = metadata_store or SQLiteMetadataStore(settings.db_path)
        self.files = file_store or LocalFileStore(settings.data_path)
        self.cache = cache or DatasetCache()

    def upload_csv(self, filename: str, raw_bytes: bytes) -> DatasetUploadResponse:
        safe_filename = Path(filename or "dataset.csv").name
        if not safe_filename.lower().endswith(".csv"):
            raise CSVValidationError("Only .csv files are supported.")

        parsed = parse_csv_bytes(raw_bytes, max_bytes=settings.max_upload_bytes)
        dataset_id = str(uuid.uuid4())
        now = _utc_now()

        self.files.save_original_bytes(dataset_id, raw_bytes)
        self.files.save_working_csv(dataset_id, _df_to_csv_text(parsed.df))

        schemas = build_column_schemas(parsed.df, parsed.original_names)
        display_name = Path(safe_filename).stem.replace("_", " ").replace("-", " ").strip() or "Untitled Dataset"

        record = {
            "id": dataset_id,
            "name": display_name,
            "filename": safe_filename,
            "file_size_bytes": len(raw_bytes),
            "delimiter": parsed.delimiter,
            "encoding": parsed.encoding,
            "row_count": int(len(parsed.df)),
            "column_count": int(len(parsed.df.columns)),
            "schema": [s.model_dump() for s in schemas],
            "ambiguous": [a.model_dump() for a in parsed.ambiguous_conversions],
            "has_pending_confirmations": len(parsed.ambiguous_conversions) > 0,
            "created_at": now,
            "updated_at": now,
        }
        self.metadata.upsert_dataset(record)

        meta = self._to_metadata(record, operation_count=0)
        return DatasetUploadResponse(
            dataset=meta,
            columns=schemas,
            ambiguous_conversions=parsed.ambiguous_conversions,
            warnings=parsed.warnings,
        )

    def list_datasets(self) -> List[DatasetMetadata]:
        return [self._to_metadata(r, r.get("operation_count", 0)) for r in self.metadata.list_datasets()]

    def get_dataset_detail(self, dataset_id: str) -> DatasetDetailResponse:
        record = self._require_record(dataset_id)
        schemas = [ColumnSchema(**c) for c in record["schema"]]
        ambiguous = [AmbiguousConversion(**a) for a in record.get("ambiguous", [])]
        meta = self._to_metadata(record, record.get("operation_count", 0))
        return DatasetDetailResponse(dataset=meta, columns=schemas, ambiguous_conversions=ambiguous)

    def load_working_df(self, dataset_id: str) -> Tuple[pd.DataFrame, List[ColumnSchema], Dict[str, str]]:
        record = self._require_record(dataset_id)
        schemas = [ColumnSchema(**c) for c in record["schema"]]
        csv_text = self.files.read_working_csv(dataset_id)
        df = pd.read_csv(io.StringIO(csv_text), dtype=str, keep_default_na=True)
        for s in schemas:
            if s.internal_id not in df.columns:
                continue
            if s.effective_type == "numeric":
                df[s.internal_id] = pd.to_numeric(df[s.internal_id], errors="coerce")
            elif s.effective_type == "datetime":
                df[s.internal_id] = pd.to_datetime(df[s.internal_id], errors="coerce", format="mixed")
            elif s.effective_type == "boolean":
                mapping = {"true": True, "1": True, "yes": True, "t": True, "y": True, "false": False, "0": False, "no": False, "f": False, "n": False, "True": True, "False": False}
                mapped = df[s.internal_id].astype(str).str.strip().map(mapping)
                if mapped.notna().any():
                    df[s.internal_id] = mapped.astype("boolean")
        original_names = {s.internal_id: s.original_name for s in schemas}
        return df, schemas, original_names

    def save_working_df(
        self,
        dataset_id: str,
        df: pd.DataFrame,
        original_names: Dict[str, str],
        type_overrides: Optional[Dict[str, ColumnType]] = None,
        clear_ambiguous: bool = False,
    ) -> List[ColumnSchema]:
        record = self._require_record(dataset_id)
        self.files.save_working_csv(dataset_id, _df_to_csv_text(df))
        schemas = build_column_schemas(df, original_names, type_overrides=type_overrides)
        record["row_count"] = int(len(df))
        record["column_count"] = int(len(df.columns))
        record["schema"] = [s.model_dump() for s in schemas]
        if clear_ambiguous:
            record["ambiguous"] = []
            record["has_pending_confirmations"] = False
        record["updated_at"] = _utc_now()
        self.metadata.upsert_dataset(record)
        self.cache.invalidate(dataset_id)
        return schemas

    def confirm_conversions(
        self,
        dataset_id: str,
        decisions: Dict[str, Literal["numeric", "datetime", "categorical", "text", "boolean", "keep"]],
    ) -> DatasetDetailResponse:
        df, schemas, orig_names = self.load_working_df(dataset_id)
        overrides: Dict[str, ColumnType] = {
            s.internal_id: s.effective_type for s in schemas if s.effective_type != s.inferred_type
        }
        for col_id, choice in decisions.items():
            if col_id not in df.columns or choice == "keep":
                continue
            df = apply_column_conversion(df, col_id, choice)
            overrides[col_id] = choice
        self.save_working_df(dataset_id, df, orig_names, type_overrides=overrides, clear_ambiguous=True)
        return self.get_dataset_detail(dataset_id)

    def override_column_type(self, dataset_id: str, column_id: str, new_type: ColumnType) -> DatasetDetailResponse:
        df, schemas, orig_names = self.load_working_df(dataset_id)
        if column_id not in df.columns:
            raise KeyError(f"Column '{column_id}' does not exist in dataset.")
        df = apply_column_conversion(df, column_id, new_type)
        overrides: Dict[str, ColumnType] = {
            s.internal_id: s.effective_type for s in schemas if s.effective_type != s.inferred_type
        }
        overrides[column_id] = new_type
        self.save_working_df(dataset_id, df, orig_names, type_overrides=overrides)
        return self.get_dataset_detail(dataset_id)

    def get_overview(self, dataset_id: str) -> DatasetOverview:
        cached = self.cache.get(dataset_id, "overview")
        if cached is not None:
            return cached
        record = self._require_record(dataset_id)
        df, schemas, _ = self.load_working_df(dataset_id)
        overview = build_dataset_overview(dataset_id, record["name"], df, schemas)
        self.cache.set(dataset_id, "overview", overview)
        return overview

    def get_preview(
        self,
        dataset_id: str,
        page: int = 1,
        page_size: int = 25,
        mode: Literal["page", "head", "tail"] = "page",
        search: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_dir: Literal["asc", "desc"] = "asc",
    ) -> DatasetPreviewResponse:
        df, schemas, _ = self.load_working_df(dataset_id)
        return build_dataset_preview(
            df=df,
            schemas=schemas,
            page=page,
            page_size=page_size,
            mode=mode,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )

    def delete_dataset(self, dataset_id: str) -> None:
        self._require_record(dataset_id)
        self.metadata.delete_dataset(dataset_id)
        self.files.delete_dataset_files(dataset_id)
        self.cache.invalidate(dataset_id)

    def _require_record(self, dataset_id: str) -> Dict:
        record = self.metadata.get_dataset(dataset_id)
        if not record:
            raise FileNotFoundError(f"Dataset '{dataset_id}' was not found.")
        return record

    def _to_metadata(self, record: Dict, operation_count: int) -> DatasetMetadata:
        return DatasetMetadata(
            id=record["id"],
            name=record["name"],
            filename=record["filename"],
            file_size_bytes=record["file_size_bytes"],
            delimiter=record["delimiter"],
            encoding=record["encoding"],
            row_count=record["row_count"],
            column_count=record["column_count"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            has_pending_confirmations=record.get("has_pending_confirmations", False),
            operation_count=operation_count,
        )
