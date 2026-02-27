"""
Validation engine — applies ValidationRules to extracted data.
"""

import re
import logging
from typing import List, Dict, Any
from sqlalchemy.orm import Session

from app.core.models import ValidationRule

logger = logging.getLogger(__name__)


def validate_record(record: dict, rules_by_column: Dict[str, List[ValidationRule]]) -> Dict[str, List[dict]]:
    """
    Validate a single record against column rules.
    
    Returns dict of column_name -> list of {rule_type, passed, message, severity}
    """
    results = {}
    
    for col_name, rules in rules_by_column.items():
        col_results = []
        value = record.get(col_name, "")
        
        for rule in rules:
            if not rule.is_active:
                continue
            
            passed, msg = _apply_rule(value, rule)
            col_results.append({
                "rule_type": rule.rule_type,
                "passed": passed,
                "message": msg if not passed else "OK",
                "severity": rule.severity,
            })
        
        if col_results:
            results[col_name] = col_results
    
    return results


def validate_records(records: List[dict], rules_by_column: Dict[str, List[ValidationRule]]) -> List[Dict]:
    """Validate multiple records. Returns list of per-record validation dicts."""
    return [validate_record(r, rules_by_column) for r in records]


def get_rules_for_sheet(db: Session, sheet_id: int) -> Dict[str, List[ValidationRule]]:
    """
    Fetch all active validation rules for a sheet, grouped by column name.
    """
    from app.sheets.models import SheetColumn
    
    rules = db.query(ValidationRule).filter(
        ValidationRule.sheet_id == sheet_id,
        ValidationRule.is_active == True,
    ).all()
    
    # Map column_id to column_name
    col_ids = list(set(r.column_id for r in rules))
    if not col_ids:
        return {}
    
    columns = db.query(SheetColumn).filter(SheetColumn.id.in_(col_ids)).all()
    col_id_to_name = {c.id: c.name for c in columns}
    
    grouped = {}
    for rule in rules:
        col_name = col_id_to_name.get(rule.column_id, "")
        if col_name:
            grouped.setdefault(col_name, []).append(rule)
    
    return grouped


def _apply_rule(value: Any, rule: ValidationRule) -> tuple:
    """Apply a single rule to a value. Returns (passed: bool, error_msg: str)."""
    config = rule.rule_config or {}
    str_val = str(value).strip() if value else ""
    
    try:
        if rule.rule_type == "regex":
            pattern = config.get("pattern", "")
            if pattern and str_val:
                match = re.match(pattern, str_val)
                if not match:
                    return False, rule.error_message or f"Does not match pattern: {pattern}"
            return True, ""
        
        elif rule.rule_type == "range":
            if not str_val:
                return True, ""  # Empty values pass range checks
            try:
                num_val = float(str_val.replace(",", "").replace("₹", "").replace("$", ""))
                min_val = config.get("min")
                max_val = config.get("max")
                if min_val is not None and num_val < float(min_val):
                    return False, rule.error_message or f"Value {num_val} below minimum {min_val}"
                if max_val is not None and num_val > float(max_val):
                    return False, rule.error_message or f"Value {num_val} above maximum {max_val}"
                return True, ""
            except ValueError:
                return False, rule.error_message or f"Not a valid number: {str_val}"
        
        elif rule.rule_type == "enum":
            allowed = config.get("values", [])
            if allowed and str_val:
                # Case-insensitive comparison
                allowed_lower = [str(v).lower() for v in allowed]
                if str_val.lower() not in allowed_lower:
                    return False, rule.error_message or f"Value '{str_val}' not in allowed values: {', '.join(str(v) for v in allowed)}"
            return True, ""
        
        elif rule.rule_type == "length":
            min_len = config.get("min", 0)
            max_len = config.get("max")
            if len(str_val) < min_len:
                return False, rule.error_message or f"Too short (min {min_len} chars)"
            if max_len is not None and len(str_val) > max_len:
                return False, rule.error_message or f"Too long (max {max_len} chars)"
            return True, ""
        
        elif rule.rule_type == "type":
            expected = config.get("expected", "")
            if not str_val:
                return True, ""
            
            if expected == "number":
                try:
                    float(str_val.replace(",", ""))
                    return True, ""
                except ValueError:
                    return False, rule.error_message or f"Expected number, got: {str_val}"
            
            elif expected == "email":
                if re.match(r"[^@]+@[^@]+\.[^@]+", str_val):
                    return True, ""
                return False, rule.error_message or f"Not a valid email: {str_val}"
            
            elif expected == "phone":
                digits = re.sub(r"\D", "", str_val)
                if 7 <= len(digits) <= 15:
                    return True, ""
                return False, rule.error_message or f"Not a valid phone: {str_val}"
            
            elif expected == "date":
                # Basic date detection
                if re.match(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}", str_val):
                    return True, ""
                return False, rule.error_message or f"Not a valid date: {str_val}"
            
            return True, ""
        
        else:
            return True, ""
    
    except Exception as e:
        logger.warning(f"Validation rule error: {e}")
        return True, ""  # Don't block on rule errors
