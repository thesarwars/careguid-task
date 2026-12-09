"""XLSX / XLS / CSV parsing: every sheet becomes one ParsedPage with a JSON table + text."""

import csv
import datetime as dt
import decimal
import io
import math
from collections.abc import Iterator
from typing import Any

import pandas as pd
from charset_normalizer import from_bytes

from documentsio.choices import PageSource

from .errors import CorruptedFileError, EmptyDocumentError, EncryptedFileError
from .types import ParsedPage

HEADER_SCAN_ROWS = 20
MAX_TEXT_ROWS = 5000  # text rendering cap per sheet (full rows are kept in `table`)


# --- value / table helpers --------------------------------------------------
def to_json_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return value.date().isoformat() if value == value.normalize() else value.isoformat()
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return str(value)
    if hasattr(value, "item"):  # numpy scalar
        return to_json_value(value.item())
    if isinstance(value, str):
        value = value.strip()
        return value or None
    if pd.isna(value):
        return None
    return value


def _clean_frame(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.map(to_json_value)
    frame = frame.dropna(how="all").dropna(axis=1, how="all")
    return frame.reset_index(drop=True)


def _header_row_index(frame: pd.DataFrame) -> int | None:
    best, best_score = None, 1
    for idx in range(min(HEADER_SCAN_ROWS, len(frame))):
        row = frame.iloc[idx]
        texts = [v for v in row if isinstance(v, str)]
        non_null = [v for v in row if v is not None]
        # A header row is mostly text, fills most columns and is followed by data.
        if len(texts) > best_score and len(texts) >= 0.6 * max(len(non_null), 1):
            best, best_score = idx, len(texts)
    return best


def _unique_columns(raw: list[Any]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for i, name in enumerate(raw):
        label = str(name).strip() if name is not None else f"column_{i + 1}"
        count = seen.get(label, 0)
        seen[label] = count + 1
        result.append(label if count == 0 else f"{label}_{count + 1}")
    return result


def frame_to_table(frame: pd.DataFrame) -> dict[str, Any]:
    frame = _clean_frame(frame)
    if frame.empty:
        return {"columns": [], "rows": [], "preamble": []}
    header_idx = _header_row_index(frame)
    preamble: list[list[Any]] = []
    if header_idx is None:
        columns = [f"column_{i + 1}" for i in range(frame.shape[1])]
        body = frame
    else:
        # title rows above the header; NaN must not reach the JSON column (Postgres rejects it)
        preamble = [
            [c for c in (to_json_value(v) for v in row) if c not in (None, "")]
            for row in frame.iloc[:header_idx].values.tolist()
        ]
        columns = _unique_columns(frame.iloc[header_idx].tolist())
        body = frame.iloc[header_idx + 1 :]
    rows = [[to_json_value(v) for v in row] for row in body.values.tolist()]
    return {"columns": columns, "rows": rows, "preamble": [p for p in preamble if p]}


def table_to_text(name: str, table: dict[str, Any]) -> str:
    def fmt(row):
        return " | ".join("" if v is None else str(v) for v in row)

    lines = [f"Sheet: {name}"] if name else []
    lines += [fmt(p) for p in table.get("preamble", [])]
    if table["columns"]:
        lines.append(fmt(table["columns"]))
    lines += [fmt(r) for r in table["rows"][:MAX_TEXT_ROWS]]
    if len(table["rows"]) > MAX_TEXT_ROWS:
        lines.append(f"... {len(table['rows']) - MAX_TEXT_ROWS} more rows")
    return "\n".join(lines)


# --- Excel ------------------------------------------------------------------
def _read_excel(path: str, engine: str) -> dict[str, pd.DataFrame]:
    try:
        return pd.read_excel(path, sheet_name=None, header=None, dtype=object, engine=engine)
    except Exception as exc:  # openpyxl/xlrd raise many unrelated types for damaged files
        message = str(exc).lower()
        if "encrypt" in message or "password" in message:
            raise EncryptedFileError("The workbook is password-protected.") from exc
        raise CorruptedFileError("The workbook is damaged or not a valid Excel file.") from exc


def parse_excel(path: str, extension: str) -> Iterator[ParsedPage]:
    engine = "xlrd" if extension == ".xls" else "openpyxl"
    sheets = _read_excel(path, engine)
    if not sheets:
        raise EmptyDocumentError("The workbook has no sheets.")
    produced = False
    for number, (name, frame) in enumerate(sheets.items(), start=1):
        table = frame_to_table(frame)
        warnings = [] if table["rows"] else ["sheet is empty"]
        produced = produced or bool(table["rows"])
        yield ParsedPage(
            number, table_to_text(str(name), table), PageSource.SHEET,
            sheet_name=str(name), table=table, warnings=warnings,
        )
    if not produced:
        raise EmptyDocumentError("Every sheet in the workbook is empty.")


# --- CSV --------------------------------------------------------------------
def decode_text(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        match = from_bytes(raw).best()
        if match is None:
            raise CorruptedFileError("Could not detect the CSV text encoding.") from None
        return str(match)


def sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def parse_csv(path: str) -> Iterator[ParsedPage]:
    with open(path, "rb") as fh:
        raw = fh.read()
    text = decode_text(raw)
    if not text.strip():
        raise EmptyDocumentError("The CSV file is empty.")
    delimiter = sniff_delimiter(text[:20000])
    try:
        frame = pd.read_csv(
            io.StringIO(text), sep=delimiter, header=None, dtype=str, keep_default_na=False,
            engine="python", on_bad_lines="skip", skip_blank_lines=True,
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError, csv.Error) as exc:
        raise CorruptedFileError("The CSV file could not be parsed.") from exc
    table = frame_to_table(frame)
    if not table["rows"]:
        raise EmptyDocumentError("The CSV file has a header but no data rows.")
    yield ParsedPage(1, table_to_text("", table), PageSource.SHEET, sheet_name="csv", table=table)
