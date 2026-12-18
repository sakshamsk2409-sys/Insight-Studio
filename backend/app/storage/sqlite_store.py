import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional
from app.storage.base import MetadataStore


class SQLiteMetadataStore(MetadataStore):
    """SQLite persistence for dataset schemas, operation history, and dashboards."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path.resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS datasets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL,
                    delimiter TEXT NOT NULL,
                    encoding TEXT NOT NULL,
                    row_count INTEGER NOT NULL,
                    column_count INTEGER NOT NULL,
                    schema_json TEXT NOT NULL,
                    ambiguous_json TEXT NOT NULL,
                    has_pending_confirmations INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS operation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    operation TEXT NOT NULL,
                    description TEXT NOT NULL,
                    columns_json TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    rows_before INTEGER NOT NULL,
                    rows_after INTEGER NOT NULL,
                    cols_before INTEGER NOT NULL,
                    cols_after INTEGER NOT NULL,
                    applied_at TEXT NOT NULL,
                    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS dashboards (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    dataset_id TEXT NOT NULL,
                    global_filters_json TEXT NOT NULL,
                    charts_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
                );
                """
            )

    def upsert_dataset(self, record: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO datasets (
                    id, name, filename, file_size_bytes, delimiter, encoding,
                    row_count, column_count, schema_json, ambiguous_json,
                    has_pending_confirmations, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    row_count = excluded.row_count,
                    column_count = excluded.column_count,
                    schema_json = excluded.schema_json,
                    ambiguous_json = excluded.ambiguous_json,
                    has_pending_confirmations = excluded.has_pending_confirmations,
                    updated_at = excluded.updated_at
                """,
                (
                    record["id"],
                    record["name"],
                    record["filename"],
                    record["file_size_bytes"],
                    record["delimiter"],
                    record["encoding"],
                    record["row_count"],
                    record["column_count"],
                    json.dumps(record["schema"]),
                    json.dumps(record.get("ambiguous", [])),
                    1 if record.get("has_pending_confirmations") else 0,
                    record["created_at"],
                    record["updated_at"],
                ),
            )

    def _row_to_dataset(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "filename": row["filename"],
            "file_size_bytes": row["file_size_bytes"],
            "delimiter": row["delimiter"],
            "encoding": row["encoding"],
            "row_count": row["row_count"],
            "column_count": row["column_count"],
            "schema": json.loads(row["schema_json"]),
            "ambiguous": json.loads(row["ambiguous_json"]),
            "has_pending_confirmations": bool(row["has_pending_confirmations"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
            if not row:
                return None
            result = self._row_to_dataset(row)
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM operation_history WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
            result["operation_count"] = int(count_row["cnt"]) if count_row else 0
            return result

    def list_datasets(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT d.*, (SELECT COUNT(*) FROM operation_history h WHERE h.dataset_id = d.id) AS op_count
                FROM datasets d
                ORDER BY d.updated_at DESC
                """
            ).fetchall()
            out = []
            for r in rows:
                item = self._row_to_dataset(r)
                item["operation_count"] = int(r["op_count"])
                out.append(item)
            return out

    def delete_dataset(self, dataset_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))

    def add_operation(self, entry: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO operation_history (
                    dataset_id, step, operation, description, columns_json,
                    params_json, rows_before, rows_after, cols_before, cols_after, applied_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["dataset_id"],
                    entry["step"],
                    entry["operation"],
                    entry["description"],
                    json.dumps(entry["columns"]),
                    json.dumps(entry["params"]),
                    entry["rows_before"],
                    entry["rows_after"],
                    entry["cols_before"],
                    entry["cols_after"],
                    entry["applied_at"],
                ),
            )

    def get_operations(self, dataset_id: str) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM operation_history WHERE dataset_id = ? ORDER BY step ASC",
                (dataset_id,),
            ).fetchall()
            return [
                {
                    "step": r["step"],
                    "operation": r["operation"],
                    "description": r["description"],
                    "columns": json.loads(r["columns_json"]),
                    "params": json.loads(r["params_json"]),
                    "rows_before": r["rows_before"],
                    "rows_after": r["rows_after"],
                    "cols_before": r["cols_before"],
                    "cols_after": r["cols_after"],
                    "applied_at": r["applied_at"],
                }
                for r in rows
            ]

    def pop_last_operation(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM operation_history WHERE dataset_id = ? ORDER BY step DESC LIMIT 1",
                (dataset_id,),
            ).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM operation_history WHERE id = ?", (row["id"],))
            return {
                "step": row["step"],
                "operation": row["operation"],
                "description": row["description"],
            }

    def clear_operations(self, dataset_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM operation_history WHERE dataset_id = ?", (dataset_id,))

    def save_dashboard(self, dash: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO dashboards (
                    id, name, description, dataset_id, global_filters_json, charts_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    global_filters_json = excluded.global_filters_json,
                    charts_json = excluded.charts_json,
                    updated_at = excluded.updated_at
                """,
                (
                    dash["id"],
                    dash["name"],
                    dash.get("description", ""),
                    dash["dataset_id"],
                    json.dumps(dash.get("global_filters", [])),
                    json.dumps(dash.get("charts", [])),
                    dash["created_at"],
                    dash["updated_at"],
                ),
            )

    def list_dashboards(self, dataset_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            if dataset_id:
                rows = conn.execute(
                    """
                    SELECT db.*, d.name AS dataset_name
                    FROM dashboards db
                    LEFT JOIN datasets d ON d.id = db.dataset_id
                    WHERE db.dataset_id = ?
                    ORDER BY db.updated_at DESC
                    """,
                    (dataset_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT db.*, d.name AS dataset_name
                    FROM dashboards db
                    LEFT JOIN datasets d ON d.id = db.dataset_id
                    ORDER BY db.updated_at DESC
                    """
                ).fetchall()
            return [self._row_to_dashboard(r) for r in rows]

    def get_dashboard(self, dashboard_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT db.*, d.name AS dataset_name
                FROM dashboards db
                LEFT JOIN datasets d ON d.id = db.dataset_id
                WHERE db.id = ?
                """,
                (dashboard_id,),
            ).fetchone()
            return self._row_to_dashboard(row) if row else None

    def delete_dashboard(self, dashboard_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM dashboards WHERE id = ?", (dashboard_id,))
            return cur.rowcount > 0

    def _row_to_dashboard(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "description": row["description"],
            "dataset_id": row["dataset_id"],
            "dataset_name": row["dataset_name"],
            "global_filters": json.loads(row["global_filters_json"]),
            "charts": json.loads(row["charts_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
