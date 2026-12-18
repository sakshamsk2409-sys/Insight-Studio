import csv
import io
import re
from dataclasses import dataclass
from typing import Dict, List, Tuple
import pandas as pd
from app.schemas.dataset import AmbiguousConversion, ColumnType


class CSVValidationError(ValueError):
    """Human-readable validation error for CSV uploads."""


SUPPORTED_DELIMITERS = [",", ";", "\t", "|"]


@dataclass
class ParsedCSVResult:
    df: pd.DataFrame
    delimiter: str
    encoding: str
    original_names: Dict[str, str]  # internal_id -> original_name
    warnings: List[str]
    ambiguous_conversions: List[AmbiguousConversion]


def _make_internal_id(raw_name: str, index: int, used: set[str]) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", raw_name.strip().lower()).strip("_")
    if not slug:
        slug = f"col_{index}"
    candidate = f"c{index}_{slug}"[:48]
    base = candidate
    suffix = 2
    while candidate in used:
        candidate = f"{base}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def detect_delimiter(text_sample: str) -> str:
    lines = [ln for ln in text_sample.splitlines() if ln.strip()][:20]
    if not lines:
        return ","
    sample = "\n".join(lines)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="".join(SUPPORTED_DELIMITERS))
        if dialect.delimiter in SUPPORTED_DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass
    # Fallback: count consistent occurrences in header vs second line
    best_delim = ","
    best_score = -1
    for delim in SUPPORTED_DELIMITERS:
        counts = [ln.count(delim) for ln in lines[:5]]
        if counts and counts[0] > 0 and min(counts) > 0:
            consistency = 1.0 / (1.0 + (max(counts) - min(counts)))
            score = counts[0] * consistency
            if score > best_score:
                best_score = score
                best_delim = delim
    return best_delim


def decode_utf8_bytes(raw_bytes: bytes) -> Tuple[str, str]:
    if not raw_bytes or not raw_bytes.strip():
        raise CSVValidationError("The uploaded file is empty. Please choose a CSV file with headers and data rows.")
    if b"\x00" in raw_bytes[:4096]:
        raise CSVValidationError("The file appears to be binary or UTF-16 encoded. Please save it as a UTF-8 CSV file.")
    try:
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            return raw_bytes.decode("utf-8-sig"), "utf-8-sig"
        return raw_bytes.decode("utf-8"), "utf-8"
    except UnicodeDecodeError as exc:
        raise CSVValidationError(
            f"Unsupported text encoding at byte {exc.start}. Please export your CSV with UTF-8 encoding."
        ) from exc


def _try_clean_numeric_series(series: pd.Series) -> Tuple[pd.Series, float, List[str]]:
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) == 0:
        return series, 0.0, []
    cleaned = non_null.str.replace(r"^[$€£¥]\s*", "", regex=True).str.replace(",", "", regex=False)
    parsed = pd.to_numeric(cleaned, errors="coerce")
    ratio = float(parsed.notna().mean())
    bad_vals = non_null[parsed.isna()].unique().tolist()[:5]
    return parsed, ratio, [str(v) for v in bad_vals]


def _try_parse_datetime_series(series: pd.Series) -> Tuple[pd.Series, float, List[str]]:
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) == 0:
        return series, 0.0, []
    # Avoid treating pure numbers like "1001" as dates
    if non_null.str.fullmatch(r"-?\d+(\.\d+)?").mean() > 0.7:
        return series, 0.0, []
    # Must look remotely date-like (-, /, :, or month name)
    date_like_ratio = non_null.str.contains(r"[-/:]|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", case=False, regex=True).mean()
    if date_like_ratio < 0.4:
        return series, 0.0, []
    parsed = pd.to_datetime(non_null, errors="coerce", format="mixed")
    ratio = float(parsed.notna().mean())
    bad_vals = non_null[parsed.isna()].unique().tolist()[:5]
    return parsed, ratio, [str(v) for v in bad_vals]


def parse_csv_bytes(raw_bytes: bytes, max_bytes: int) -> ParsedCSVResult:
    if len(raw_bytes) > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        raise CSVValidationError(f"File exceeds the maximum upload limit of {max_mb} MB.")

    text, encoding = decode_utf8_bytes(raw_bytes)
    delimiter = detect_delimiter(text[:16384])

    # Read raw header row first to preserve duplicate column names & spaces accurately
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        raw_header = next(reader)
    except StopIteration as exc:
        raise CSVValidationError("The CSV file contains no header row.") from exc

    if not raw_header or all(h.strip() == "" for h in raw_header):
        raise CSVValidationError("The CSV header row is empty.")

    warnings: List[str] = []
    seen_display: Dict[str, int] = {}
    display_names: List[str] = []
    internal_ids: List[str] = []
    used_ids: set[str] = set()

    for idx, col in enumerate(raw_header):
        clean_col = col.strip() if col.strip() else f"Unnamed Column {idx + 1}"
        count = seen_display.get(clean_col, 0) + 1
        seen_display[clean_col] = count
        if count > 1:
            display_name = f"{clean_col} ({count})"
            warnings.append(f'Duplicate header "{clean_col}" was preserved as "{display_name}".')
        else:
            display_name = clean_col
        display_names.append(display_name)
        internal_ids.append(_make_internal_id(display_name, idx, used_ids))

    malformed_rows: List[int] = []

    def _bad_line_handler(bad_line: List[str]) -> None:
        malformed_rows.append(len(bad_line))
        return None

    try:
        df = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            header=0,
            names=internal_ids,
            dtype=str,
            keep_default_na=True,
            na_values=["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN"],
            engine="python",
            on_bad_lines=_bad_line_handler,
        )
    except Exception as exc:
        raise CSVValidationError(f"Could not parse CSV structure: {exc}") from exc

    if malformed_rows:
        warnings.append(
            f"Skipped {len(malformed_rows)} malformed row(s) whose column count did not match the header."
        )

    if len(df) == 0:
        raise CSVValidationError("The CSV file contains headers but zero data rows.")

    original_names = dict(zip(internal_ids, display_names))
    ambiguous: List[AmbiguousConversion] = []

    # Auto-convert unambiguous numeric / datetime / boolean columns; flag ambiguous ones for user confirmation
    for col_id in internal_ids:
        series = df[col_id]
        non_null = series.dropna().astype(str).str.strip()
        non_null = non_null[non_null != ""]
        if len(non_null) == 0:
            continue

        lower_vals = non_null.str.lower()
        bool_tokens = {"true", "false", "yes", "no", "0", "1", "t", "f", "y", "n"}
        if lower_vals.isin(bool_tokens).all() and lower_vals.nunique() <= 2:
            # Keep pure 0/1 numeric if strictly digits? Let boolean detector handle it in schema_detector
            continue

        # Check strict numeric first (no currency symbol stripping needed)
        strict_num = pd.to_numeric(non_null, errors="coerce")
        if strict_num.notna().all():
            df[col_id] = pd.to_numeric(df[col_id], errors="coerce")
            continue

        # Check currency/formatted numeric
        _, num_ratio, num_bad = _try_clean_numeric_series(series)
        if num_ratio == 1.0:
            # Formatted currency/commas that cleanly convert 100%, ask or auto? Ask if symbols present
            has_currency_or_comma = non_null.str.contains(r"[$€£¥,]", regex=True).any()
            if has_currency_or_comma:
                ambiguous.append(
                    AmbiguousConversion(
                        column_id=col_id,
                        original_name=original_names[col_id],
                        detected_issue="Contains currency symbols or thousand separators that can be converted to numbers.",
                        suggested_type="numeric",
                        parseable_ratio=1.0,
                        sample_problem_values=non_null.head(4).tolist(),
                    )
                )
            continue
        elif 0.6 <= num_ratio < 1.0:
            ambiguous.append(
                AmbiguousConversion(
                    column_id=col_id,
                    original_name=original_names[col_id],
                    detected_issue=f"{round(num_ratio * 100, 1)}% of values look numeric, but some values cannot be parsed as numbers.",
                    suggested_type="numeric",
                    parseable_ratio=round(num_ratio, 3),
                    sample_problem_values=num_bad,
                )
            )
            continue

        # Check datetime
        _, dt_ratio, dt_bad = _try_parse_datetime_series(series)
        if dt_ratio == 1.0:
            df[col_id] = pd.to_datetime(df[col_id], errors="coerce", format="mixed")
            continue
        elif 0.6 <= dt_ratio < 1.0:
            ambiguous.append(
                AmbiguousConversion(
                    column_id=col_id,
                    original_name=original_names[col_id],
                    detected_issue=f"{round(dt_ratio * 100, 1)}% of values parse as dates, while some rows have invalid or mixed date formats.",
                    suggested_type="datetime",
                    parseable_ratio=round(dt_ratio, 3),
                    sample_problem_values=dt_bad,
                )
            )

    return ParsedCSVResult(
        df=df,
        delimiter=delimiter,
        encoding=encoding,
        original_names=original_names,
        warnings=warnings,
        ambiguous_conversions=ambiguous,
    )


def apply_column_conversion(df: pd.DataFrame, col_id: str, target_type: ColumnType) -> pd.DataFrame:
    out = df.copy()
    if col_id not in out.columns:
        return out
    if target_type == "numeric":
        s = out[col_id].astype(str).str.strip().str.replace(r"^[$€£¥]\s*", "", regex=True).str.replace(",", "", regex=False)
        s = s.replace({"nan": None, "None": None, "": None, "NA": None, "N/A": None})
        out[col_id] = pd.to_numeric(s, errors="coerce")
    elif target_type == "datetime":
        out[col_id] = pd.to_datetime(out[col_id], errors="coerce", format="mixed")
    elif target_type == "boolean":
        mapping = {"true": True, "1": True, "yes": True, "t": True, "y": True, "false": False, "0": False, "no": False, "f": False, "n": False}
        out[col_id] = out[col_id].astype(str).str.strip().str.lower().map(mapping)
    else:
        out[col_id] = out[col_id].where(out[col_id].isna(), out[col_id].astype(str))
    return out
