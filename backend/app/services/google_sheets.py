"""
Google Sheets service with deduplication, validation, and header setup.
Ported from old multi_sheet.py with improvements.
"""

import hashlib
import logging
from typing import List, Any, Optional, Tuple

from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

try:
    import gspread
    from google.oauth2.service_account import Credentials
    GSPREAD_AVAILABLE = True
except ImportError:
    GSPREAD_AVAILABLE = False

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

# Cache
_client = None
_worksheet_cache = {}


def _sanitize_cell(value: Any) -> str:
    """Convert any Python value into a Google Sheets safe string."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return " | ".join(str(v) for v in value)
    if isinstance(value, dict):
        return " | ".join(f"{k}: {v}" for k, v in value.items())
    return str(value).replace("\n", " ").strip()


def _row_fingerprint(row: List[str]) -> str:
    """Create a hash fingerprint of a row for dedup."""
    normalized = "|".join(str(v).strip().lower() for v in row)
    return hashlib.md5(normalized.encode("utf-8")).hexdigest()


def _get_client():
    """Get or create an authorized gspread client."""
    global _client

    if not GSPREAD_AVAILABLE:
        raise ImportError("gspread and google-auth are required. pip install gspread google-auth")

    if _client is not None:
        return _client

    creds_path = settings.google_creds_path
    if not creds_path.exists():
        raise FileNotFoundError(
            f"Google credentials file not found at {creds_path}. "
            "Place your service account JSON file there."
        )

    credentials = Credentials.from_service_account_file(str(creds_path), scopes=SCOPES)
    _client = gspread.authorize(credentials)
    return _client


def _get_worksheet(sheet_id: str, tab_name: str = "Sheet1"):
    """Get a worksheet with caching."""
    cache_key = f"{sheet_id}:{tab_name}"

    if cache_key in _worksheet_cache:
        return _worksheet_cache[cache_key]

    client = _get_client()
    workbook = client.open_by_key(sheet_id)

    try:
        worksheet = workbook.worksheet(tab_name)
    except gspread.WorksheetNotFound:
        worksheet = workbook.add_worksheet(title=tab_name, rows=1000, cols=26)

    _worksheet_cache[cache_key] = worksheet
    return worksheet


# =============================================================================
# VALIDATION
# =============================================================================

def validate_sheet_access(sheet_id: str, tab_name: str = "Sheet1") -> Tuple[bool, str]:
    """
    Validate that the service account can access the sheet.
    Returns (success, error_message).
    """
    try:
        worksheet = _get_worksheet(sheet_id, tab_name)
        worksheet.acell("A1")
        return True, ""
    except Exception as e:
        cache_key = f"{sheet_id}:{tab_name}"
        _worksheet_cache.pop(cache_key, None)
        return False, str(e)


# =============================================================================
# HEADER SETUP
# =============================================================================

def ensure_headers(sheet_id: str, tab_name: str, column_names: List[str]) -> None:
    """
    Ensure the header row matches the column schema.
    Writes headers if empty, formats them bold.
    """
    worksheet = _get_worksheet(sheet_id, tab_name)
    existing = worksheet.get_all_values()

    if not existing or existing[0] != column_names:
        ncols = len(column_names)
        col_letter = chr(ord('A') + min(ncols - 1, 25))
        range_str = f"A1:{col_letter}1"
        worksheet.update(range_str, [column_names], value_input_option="USER_ENTERED")

        try:
            worksheet.format(range_str, {"textFormat": {"bold": True}})
        except Exception:
            pass


# =============================================================================
# DEDUPLICATION
# =============================================================================

def _get_existing_fingerprints(sheet_id: str, tab_name: str) -> set:
    """Build a set of fingerprints from all existing rows in the sheet."""
    worksheet = _get_worksheet(sheet_id, tab_name)
    all_values = worksheet.get_all_values()

    fingerprints = set()
    # Skip header row
    for row in all_values[1:]:
        fingerprints.add(_row_fingerprint(row))

    return fingerprints


# =============================================================================
# DATA OPERATIONS
# =============================================================================

def read_all_data(sheet_id: str, tab_name: str = "Sheet1") -> List[dict]:
    """Read all records from a Google Sheet."""
    worksheet = _get_worksheet(sheet_id, tab_name)
    return worksheet.get_all_records()


def append_row(
    sheet_id: str,
    tab_name: str,
    row: List,
    column_names: List[str] = None,
    deduplicate: bool = True,
) -> Tuple[bool, str]:
    """
    Append one row to a Google Sheet with sanitization and optional dedup.

    Returns:
        (inserted, message) — inserted=False if duplicate
    """
    worksheet = _get_worksheet(sheet_id, tab_name)
    ncols = len(column_names) if column_names else len(row)

    clean_row = [_sanitize_cell(v) for v in row]
    clean_row = clean_row[:ncols] + [""] * max(0, ncols - len(clean_row))

    # Dedup check
    if deduplicate:
        fingerprint = _row_fingerprint(clean_row)
        existing = _get_existing_fingerprints(sheet_id, tab_name)
        if fingerprint in existing:
            logger.info(f"Skipped duplicate row: {clean_row[:3]}...")
            return False, "Duplicate row — skipped"

    worksheet.append_row(clean_row, value_input_option="USER_ENTERED")
    return True, "Inserted"


def append_rows_batch(
    sheet_id: str,
    tab_name: str,
    rows: List[List],
    column_names: List[str] = None,
    deduplicate: bool = True,
) -> Tuple[int, int, List[str]]:
    """
    Append multiple rows with deduplication.

    Returns:
        (inserted_count, skipped_count, messages)
    """
    worksheet = _get_worksheet(sheet_id, tab_name)
    ncols = len(column_names) if column_names else (len(rows[0]) if rows else 0)

    # Build existing fingerprints once
    existing_fps = set()
    if deduplicate:
        existing_fps = _get_existing_fingerprints(sheet_id, tab_name)

    inserted = 0
    skipped = 0
    messages = []
    new_rows = []

    for row in rows:
        clean_row = [_sanitize_cell(v) for v in row]
        clean_row = clean_row[:ncols] + [""] * max(0, ncols - len(clean_row))

        if deduplicate:
            fp = _row_fingerprint(clean_row)
            if fp in existing_fps:
                skipped += 1
                messages.append(f"Skipped duplicate: {clean_row[0] if clean_row else '?'}")
                continue
            # Add to set so subsequent rows in this batch also dedup
            existing_fps.add(fp)

        new_rows.append(clean_row)

    # Batch insert remaining
    if new_rows:
        worksheet.append_rows(new_rows, value_input_option="USER_ENTERED")
        inserted = len(new_rows)

    return inserted, skipped, messages


def get_service_account_email() -> Optional[str]:
    """Get the service account email for sharing instructions."""
    try:
        import json
        creds_path = settings.google_creds_path
        if creds_path.exists():
            with open(creds_path) as f:
                data = json.load(f)
                return data.get("client_email", "")
    except Exception:
        pass
    return None
