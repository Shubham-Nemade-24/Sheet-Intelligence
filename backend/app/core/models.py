"""
Core models for activity logging, validation rules, and extraction previews.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, Float, Boolean
from app.utils.database import Base


class ActivityLog(Base):
    """Tracks all significant system events for audit trail."""
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Event classification
    action = Column(String, nullable=False, index=True)  # upload, extract, report, export, chat, login, etc.
    category = Column(String, default="general")  # document, analytics, system, auth
    
    # Target resource
    sheet_id = Column(Integer, ForeignKey("sheet_registry.id", ondelete="SET NULL"), nullable=True)
    resource_type = Column(String, nullable=True)  # file, report, sheet, index
    resource_name = Column(String, nullable=True)
    
    # Event details
    description = Column(Text, nullable=False)
    extra_data = Column(JSON, nullable=True)  # extra context (file count, record count, etc.)
    
    # Status
    status = Column(String, default="success")  # success, failed, warning
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class ValidationRule(Base):
    """Custom per-column validation rules."""
    __tablename__ = "validation_rules"

    id = Column(Integer, primary_key=True, index=True)
    column_id = Column(Integer, ForeignKey("sheet_columns.id", ondelete="CASCADE"), nullable=False, index=True)
    sheet_id = Column(Integer, ForeignKey("sheet_registry.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Rule type: "regex", "range", "enum", "length", "type"
    rule_type = Column(String, nullable=False)
    
    # Rule config (JSON) — varies by type:
    # regex:  {"pattern": "^[A-Z].*"}
    # range:  {"min": 0, "max": 100}
    # enum:   {"values": ["A", "B", "C"]}
    # length: {"min": 1, "max": 200}
    # type:   {"expected": "number" | "email" | "date" | "phone"}
    rule_config = Column(JSON, nullable=False)
    
    # User-friendly message on failure
    error_message = Column(String, default="Validation failed")
    
    # Severity: "error" blocks insertion, "warning" just flags
    severity = Column(String, default="error")  # error, warning
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ExtractionPreview(Base):
    """Staged extraction results awaiting user approval."""
    __tablename__ = "extraction_previews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    sheet_id = Column(Integer, ForeignKey("sheet_registry.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # From which file
    filename = Column(String, nullable=False)
    file_type = Column(String, default="")
    
    # Extracted records with confidence
    records = Column(JSON, nullable=False)  # [{field: value, ...}, ...]
    confidence_scores = Column(JSON, nullable=True)  # [{field: 0.0-1.0, ...}, ...]
    
    # Validation results
    validation_results = Column(JSON, nullable=True)  # [{field: [{rule, passed, msg}, ...]}, ...]
    
    # Raw data for diff tracking
    raw_llm_response = Column(Text, nullable=True)
    extracted_text = Column(Text, nullable=True)
    
    # Status: "pending", "approved", "rejected", "expired"
    status = Column(String, default="pending", index=True)
    
    # If approved: what was changed by user
    user_corrections = Column(JSON, nullable=True)
    
    # Records actually inserted (after approval)
    records_inserted = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
