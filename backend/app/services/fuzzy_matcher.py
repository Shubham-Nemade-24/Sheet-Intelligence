"""
Fuzzy duplicate detection service.
Uses sequence matching + normalized comparison to catch near-duplicates.
"""

import logging
from difflib import SequenceMatcher
from typing import List, Tuple

logger = logging.getLogger(__name__)


def normalize_value(val) -> str:
    """Normalize a value for comparison."""
    if val is None:
        return ""
    s = str(val).strip().lower()
    # Remove extra whitespace
    s = " ".join(s.split())
    return s


def similarity_score(a: str, b: str) -> float:
    """Compute similarity ratio between two strings (0.0–1.0)."""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def row_similarity(row_a: dict, row_b: dict, key_columns: List[str] = None) -> float:
    """
    Compute overall similarity between two rows.  
    If key_columns provided, only compare those columns.
    Otherwise compare all common columns.
    """
    cols = key_columns if key_columns else list(set(row_a.keys()) & set(row_b.keys()))
    if not cols:
        return 0.0

    scores = []
    for col in cols:
        a_val = normalize_value(row_a.get(col))
        b_val = normalize_value(row_b.get(col))
        scores.append(similarity_score(a_val, b_val))

    return sum(scores) / len(scores)


def find_fuzzy_duplicates(
    new_records: List[dict],
    existing_records: List[dict],
    threshold: float = 0.85,
    key_columns: List[str] = None,
) -> List[Tuple[int, int, float]]:
    """
    Find near-duplicate matches between new and existing records.
    
    Returns list of (new_index, existing_index, similarity_score) tuples 
    where similarity >= threshold.
    """
    duplicates = []
    
    for i, new_row in enumerate(new_records):
        best_match_idx = -1
        best_score = 0.0
        
        for j, existing_row in enumerate(existing_records):
            score = row_similarity(new_row, existing_row, key_columns)
            if score > best_score:
                best_score = score
                best_match_idx = j
        
        if best_score >= threshold and best_match_idx >= 0:
            duplicates.append((i, best_match_idx, best_score))
    
    return duplicates


def check_single_row_fuzzy(
    row: dict,
    existing_records: List[dict],
    threshold: float = 0.85,
    key_columns: List[str] = None,
) -> Tuple[bool, float, dict]:
    """
    Check if a single row is a fuzzy duplicate of any existing record.
    
    Returns: (is_duplicate, best_score, matching_existing_row or {})
    """
    best_score = 0.0
    best_match = {}
    
    for existing_row in existing_records:
        score = row_similarity(row, existing_row, key_columns)
        if score > best_score:
            best_score = score
            best_match = existing_row
    
    return (best_score >= threshold, best_score, best_match)
