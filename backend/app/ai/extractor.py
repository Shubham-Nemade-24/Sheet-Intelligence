"""
AI extraction and validation service — with confidence scoring.
"""

import json
import re
import logging
from typing import List, Dict, Tuple

from app.services.llm import call_llm_json

logger = logging.getLogger(__name__)


def extract_and_validate(
    prompt: str,
    columns: list,
) -> Tuple[List[Dict], List[Dict], str, List[str]]:
    """
    Call LLM with extraction prompt, parse and validate results.

    Returns:
        (records, confidence_scores, raw_response, errors)
    """
    errors = []
    raw_response = ""

    try:
        result = call_llm_json(prompt)
        raw_response = json.dumps(result) if isinstance(result, dict) else str(result)
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return [], [], str(e), [f"LLM call failed: {str(e)}"]

    # Normalize response to list of records
    records = _normalize_records(result)
    confidence_scores = _normalize_confidence(result, records)

    if not records:
        return [], [], raw_response, ["No records extracted from document"]

    # Validate
    column_names = {c.name for c in columns}
    required_names = {c.name for c in columns if c.is_required}

    for i, record in enumerate(records):
        # Check required fields
        for name in required_names:
            value = record.get(name, "")
            if not value or (isinstance(value, str) and not value.strip()):
                errors.append(f"Record {i + 1}: Missing required field '{name}'")

        # Check for extra fields
        extra = set(record.keys()) - column_names
        if extra:
            errors.append(f"Record {i + 1}: Extra fields not in schema: {extra}")

    return records, confidence_scores, raw_response, errors


def _normalize_records(result) -> List[Dict]:
    """Normalize LLM response into a list of record dicts."""
    if isinstance(result, dict):
        # Check for "records" key
        if "records" in result:
            val = result["records"]
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)]
            elif isinstance(val, dict):
                return [val]
        # Single record dict (remove meta keys)
        clean = {k: v for k, v in result.items() if k not in ("confidence_scores",)}
        return [clean]
    elif isinstance(result, list):
        return [r for r in result if isinstance(r, dict)]
    return []


def _normalize_confidence(result, records: List[Dict]) -> List[Dict]:
    """Extract confidence scores from LLM response."""
    if not isinstance(result, dict):
        return _default_confidence(records)

    scores = result.get("confidence_scores", [])

    if isinstance(scores, list):
        # Ensure same length as records
        while len(scores) < len(records):
            scores.append({})
        return scores[:len(records)]

    return _default_confidence(records)


def _default_confidence(records: List[Dict]) -> List[Dict]:
    """Generate default confidence (0.5 for all fields) when none provided."""
    return [
        {k: 0.5 for k in rec.keys()} for rec in records
    ]


def records_to_rows(records: List[Dict], column_names: List[str]) -> List[List]:
    """Convert record dicts to ordered row lists for Google Sheets."""
    rows = []
    for record in records:
        row = [record.get(col, "") for col in column_names]
        rows.append(row)
    return rows
