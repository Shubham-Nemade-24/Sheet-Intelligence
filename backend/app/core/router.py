"""
Core router — extraction preview, validation rules, activity timeline,
system health, export, cross-sheet comparison, forecasting, data quality, email.
"""

import os
import io
import csv
import json
import logging
import tempfile
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.utils.database import get_db
from app.auth.models import User
from app.auth.dependencies import get_current_user
from app.sheets.models import SheetRegistry, SheetColumn
from app.documents.models import IngestionLog
from app.core.models import ActivityLog, ValidationRule, ExtractionPreview
from app.core.activity import log_activity
from app.services.text_extractor import extract_text
from app.services.google_sheets import append_row, read_all_data
from app.services.fuzzy_matcher import find_fuzzy_duplicates, check_single_row_fuzzy
from app.services.validation_engine import validate_records, get_rules_for_sheet
from app.ai.prompt_engine import generate_extraction_prompt
from app.ai.extractor import extract_and_validate, records_to_rows
from app.services.llm import call_llm_json

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/core", tags=["core"])

ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".txt",
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif",
}

# ──────────────────────────────────────────────────────────────
#  SCHEMAS
# ──────────────────────────────────────────────────────────────

class PreviewApproveRequest(BaseModel):
    preview_id: int
    corrected_records: Optional[List[dict]] = None  # If user edited, send corrected

class ValidationRuleCreate(BaseModel):
    column_id: int
    rule_type: str  # regex, range, enum, length, type
    rule_config: dict
    error_message: str = "Validation failed"
    severity: str = "error"

class ValidationRuleUpdate(BaseModel):
    rule_type: Optional[str] = None
    rule_config: Optional[dict] = None
    error_message: Optional[str] = None
    severity: Optional[str] = None
    is_active: Optional[bool] = None

class CompareRequest(BaseModel):
    sheet_id_a: int
    sheet_id_b: int

class ForecastRequest(BaseModel):
    column_name: str
    periods: int = 3

class EmailReportRequest(BaseModel):
    report_id: int
    email: str
    subject: str = "Your AI Sheet Intelligence Report"


# ──────────────────────────────────────────────────────────────
#  EXTRACTION PREVIEW (Human-in-the-Loop)
# ──────────────────────────────────────────────────────────────

@router.post("/preview-extract")
async def preview_extract(
    files: List[UploadFile] = File(...),
    sheet_id: int = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Extract data from files but DON'T insert — stage for review.
    Returns preview ID + extracted records + confidence scores + validation results.
    """
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    columns = db.query(SheetColumn).filter(
        SheetColumn.sheet_id == sheet.id
    ).order_by(SheetColumn.order).all()

    if not columns:
        raise HTTPException(status_code=400, detail="Sheet has no columns")

    column_names = [c.name for c in columns]
    rules_by_col = get_rules_for_sheet(db, sheet.id)

    # Get existing records for fuzzy dedup check
    try:
        existing_records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    except Exception:
        existing_records = []

    all_records = []
    all_confidence = []
    all_filenames = []
    all_texts = []
    raw_responses = []

    for file in files:
        tmp_path = None
        try:
            suffix = os.path.splitext(file.filename or "file")[1].lower()
            if suffix not in ALLOWED_EXTENSIONS:
                continue

            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                content = await file.read()
                tmp.write(content)
                tmp_path = tmp.name

            text = extract_text(tmp_path)
            if not text or len(text.strip()) < 10:
                continue

            prompt = generate_extraction_prompt(sheet, columns, text)
            records, confidence, raw_resp, errors = extract_and_validate(prompt, columns)

            for i, rec in enumerate(records):
                rec["__source_file__"] = file.filename or "unknown"
                all_records.append(rec)
                all_confidence.append(confidence[i] if i < len(confidence) else {})
                all_filenames.append(file.filename or "unknown")
                all_texts.append(text[:3000])
                raw_responses.append(raw_resp)

        except Exception as e:
            logger.warning(f"Preview extraction failed for {file.filename}: {e}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    if not all_records:
        raise HTTPException(status_code=400, detail="No records could be extracted from the files")

    # Run validation
    validation_results = validate_records(all_records, rules_by_col) if rules_by_col else [{} for _ in all_records]

    # Run fuzzy duplicate check
    duplicates = find_fuzzy_duplicates(all_records, existing_records, threshold=0.85)
    dup_indices = {d[0]: {"existing_index": d[1], "similarity": round(d[2], 2)} for d in duplicates}

    # Stage the preview
    preview = ExtractionPreview(
        user_id=user.id,
        sheet_id=sheet.id,
        filename=", ".join(set(all_filenames)),
        file_type=", ".join(set(os.path.splitext(f)[1] for f in all_filenames)),
        records=[{k: v for k, v in r.items() if k != "__source_file__"} for r in all_records],
        confidence_scores=all_confidence,
        validation_results=validation_results,
        raw_llm_response=raw_responses[0] if raw_responses else "",
        extracted_text=all_texts[0] if all_texts else "",
        status="pending",
    )
    db.add(preview)
    db.commit()
    db.refresh(preview)

    log_activity(db, user.id, "preview_extract", 
                 f"Staged {len(all_records)} records from {len(files)} files for sheet '{sheet.name}'",
                 category="document", sheet_id=sheet.id,
                 resource_type="preview", resource_name=preview.filename,
                 extra_data={"record_count": len(all_records), "file_count": len(files)})

    return {
        "preview_id": preview.id,
        "sheet_name": sheet.name,
        "column_names": column_names,
        "records": preview.records,
        "confidence_scores": all_confidence,
        "validation_results": validation_results,
        "fuzzy_duplicates": dup_indices,
        "total_records": len(all_records),
        "message": f"Extracted {len(all_records)} records — review before inserting",
    }


@router.post("/preview-approve")
def approve_preview(
    data: PreviewApproveRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Approve a preview: insert records into Google Sheet."""
    preview = db.query(ExtractionPreview).filter(
        ExtractionPreview.id == data.preview_id,
        ExtractionPreview.user_id == user.id,
    ).first()
    if not preview:
        raise HTTPException(status_code=404, detail="Preview not found")
    if preview.status != "pending":
        raise HTTPException(status_code=400, detail=f"Preview already {preview.status}")

    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == preview.sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet no longer exists")

    columns = db.query(SheetColumn).filter(
        SheetColumn.sheet_id == sheet.id
    ).order_by(SheetColumn.order).all()
    column_names = [c.name for c in columns]

    # Use corrected records if provided, else original
    records = data.corrected_records if data.corrected_records else preview.records

    # Track user corrections for accuracy
    if data.corrected_records and preview.records:
        corrections = _compute_corrections(preview.records, data.corrected_records)
        preview.user_corrections = corrections

    # Insert
    rows = records_to_rows(records, column_names)
    inserted = 0
    errors = []

    for row in rows:
        try:
            was_inserted, msg = append_row(
                sheet.google_sheet_id, sheet.tab_name, row, column_names, deduplicate=True
            )
            if was_inserted:
                inserted += 1
            else:
                errors.append(msg)
        except Exception as e:
            errors.append(str(e))

    preview.status = "approved"
    preview.records_inserted = inserted
    preview.resolved_at = datetime.utcnow()
    db.commit()

    # Log ingestion
    log = IngestionLog(
        user_id=user.id, sheet_id=sheet.id,
        original_filename=preview.filename, file_type=preview.file_type,
        extracted_text=preview.extracted_text[:5000] if preview.extracted_text else "",
        generated_prompt="", llm_response=preview.raw_llm_response[:5000] if preview.raw_llm_response else "",
        records_extracted=len(records), records_inserted=inserted,
        validation_errors=errors if errors else None,
        status="success" if inserted > 0 else "failed",
    )
    db.add(log)
    db.commit()

    log_activity(db, user.id, "approve_extract",
                 f"Approved {inserted} records into sheet '{sheet.name}'",
                 category="document", sheet_id=sheet.id,
                 extra_data={"inserted": inserted, "corrected": bool(data.corrected_records)})

    return {
        "status": "approved",
        "records_inserted": inserted,
        "errors": errors,
        "message": f"Inserted {inserted} records into '{sheet.name}'",
    }


@router.post("/preview-reject/{preview_id}")
def reject_preview(
    preview_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reject a preview — no records inserted."""
    preview = db.query(ExtractionPreview).filter(
        ExtractionPreview.id == preview_id,
        ExtractionPreview.user_id == user.id,
    ).first()
    if not preview:
        raise HTTPException(status_code=404, detail="Preview not found")

    preview.status = "rejected"
    preview.resolved_at = datetime.utcnow()
    db.commit()

    log_activity(db, user.id, "reject_extract",
                 f"Rejected extraction preview #{preview_id}",
                 category="document", sheet_id=preview.sheet_id)

    return {"status": "rejected", "message": "Preview rejected — no records inserted"}


def _compute_corrections(original: List[dict], corrected: List[dict]) -> dict:
    """Compare original vs corrected and track changes."""
    corrections = {"total_changes": 0, "fields_changed": []}
    for i, (orig, corr) in enumerate(zip(original, corrected)):
        for key in set(list(orig.keys()) + list(corr.keys())):
            if str(orig.get(key, "")) != str(corr.get(key, "")):
                corrections["total_changes"] += 1
                corrections["fields_changed"].append({
                    "record": i, "field": key,
                    "original": str(orig.get(key, "")),
                    "corrected": str(corr.get(key, "")),
                })
    return corrections


# ──────────────────────────────────────────────────────────────
#  VALIDATION RULES CRUD
# ──────────────────────────────────────────────────────────────

@router.get("/validation-rules/{sheet_id}")
def get_validation_rules(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    rules = db.query(ValidationRule).filter(ValidationRule.sheet_id == sheet_id).all()
    cols = {c.id: c.name for c in db.query(SheetColumn).filter(SheetColumn.sheet_id == sheet_id).all()}

    return [
        {
            "id": r.id, "column_id": r.column_id, "column_name": cols.get(r.column_id, ""),
            "rule_type": r.rule_type, "rule_config": r.rule_config,
            "error_message": r.error_message, "severity": r.severity,
            "is_active": r.is_active,
        }
        for r in rules
    ]


@router.post("/validation-rules/{sheet_id}")
def create_validation_rule(
    sheet_id: int,
    data: ValidationRuleCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    rule = ValidationRule(
        column_id=data.column_id, sheet_id=sheet_id,
        rule_type=data.rule_type, rule_config=data.rule_config,
        error_message=data.error_message, severity=data.severity,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)

    log_activity(db, user.id, "create_rule",
                 f"Added {data.rule_type} validation rule for sheet '{sheet.name}'",
                 category="system", sheet_id=sheet_id)

    return {"id": rule.id, "message": "Rule created"}


@router.put("/validation-rules/{rule_id}")
def update_validation_rule(
    rule_id: int,
    data: ValidationRuleUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = db.query(ValidationRule).filter(ValidationRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")

    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == rule.sheet_id).first()
    if sheet and sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    for field in ["rule_type", "rule_config", "error_message", "severity", "is_active"]:
        val = getattr(data, field, None)
        if val is not None:
            setattr(rule, field, val)
    db.commit()
    return {"message": "Rule updated"}


@router.delete("/validation-rules/{rule_id}")
def delete_validation_rule(
    rule_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = db.query(ValidationRule).filter(ValidationRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")

    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == rule.sheet_id).first()
    if sheet and sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    db.delete(rule)
    db.commit()
    return {"message": "Rule deleted"}


# ──────────────────────────────────────────────────────────────
#  ACTIVITY TIMELINE
# ──────────────────────────────────────────────────────────────

@router.get("/activity")
def get_activity_timeline(
    limit: int = 50,
    category: str = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get activity timeline for the user."""
    query = db.query(ActivityLog).filter(ActivityLog.user_id == user.id)
    if category:
        query = query.filter(ActivityLog.category == category)
    logs = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()

    return [
        {
            "id": l.id, "action": l.action, "category": l.category,
            "description": l.description, "status": l.status,
            "resource_type": l.resource_type, "resource_name": l.resource_name,
            "sheet_id": l.sheet_id, "extra_data": l.extra_data,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.get("/activity/stats")
def get_activity_stats(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Activity stats — counts by category and recent summary."""
    week_ago = datetime.utcnow() - timedelta(days=7)

    total = db.query(func.count(ActivityLog.id)).filter(
        ActivityLog.user_id == user.id
    ).scalar()

    this_week = db.query(func.count(ActivityLog.id)).filter(
        ActivityLog.user_id == user.id,
        ActivityLog.created_at >= week_ago,
    ).scalar()

    by_category = db.query(
        ActivityLog.category, func.count(ActivityLog.id)
    ).filter(
        ActivityLog.user_id == user.id
    ).group_by(ActivityLog.category).all()

    by_action = db.query(
        ActivityLog.action, func.count(ActivityLog.id)
    ).filter(
        ActivityLog.user_id == user.id,
        ActivityLog.created_at >= week_ago,
    ).group_by(ActivityLog.action).all()

    return {
        "total_activities": total,
        "this_week": this_week,
        "by_category": {c: n for c, n in by_category},
        "recent_by_action": {a: n for a, n in by_action},
    }


# ──────────────────────────────────────────────────────────────
#  SYSTEM HEALTH
# ──────────────────────────────────────────────────────────────

@router.get("/health")
def system_health(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """System health and usage statistics."""
    total_sheets = db.query(func.count(SheetRegistry.id)).scalar()
    total_uploads = db.query(func.count(IngestionLog.id)).scalar()
    total_records = db.query(func.sum(IngestionLog.records_inserted)).scalar() or 0

    success_uploads = db.query(func.count(IngestionLog.id)).filter(
        IngestionLog.status == "success"
    ).scalar()
    failed_uploads = db.query(func.count(IngestionLog.id)).filter(
        IngestionLog.status == "failed"
    ).scalar()

    # Recent 7 days activity
    week_ago = datetime.utcnow() - timedelta(days=7)
    week_uploads = db.query(func.count(IngestionLog.id)).filter(
        IngestionLog.created_at >= week_ago
    ).scalar()

    # Extraction accuracy (from corrections)
    previews_total = db.query(func.count(ExtractionPreview.id)).filter(
        ExtractionPreview.status.in_(["approved", "rejected"])
    ).scalar()
    previews_corrected = db.query(func.count(ExtractionPreview.id)).filter(
        ExtractionPreview.user_corrections.isnot(None),
        ExtractionPreview.status == "approved",
    ).scalar()

    accuracy = round((1 - (previews_corrected / max(previews_total, 1))) * 100, 1)

    # By file type
    file_types = db.query(
        IngestionLog.file_type, func.count(IngestionLog.id)
    ).group_by(IngestionLog.file_type).all()

    # Daily uploads (last 7 days)
    daily = db.query(
        func.date(IngestionLog.created_at), func.count(IngestionLog.id)
    ).filter(
        IngestionLog.created_at >= week_ago
    ).group_by(func.date(IngestionLog.created_at)).all()

    from app.visualization.models import GeneratedReport
    total_reports = db.query(func.count(GeneratedReport.id)).scalar()

    return {
        "total_sheets": total_sheets,
        "total_uploads": total_uploads,
        "total_records_inserted": total_records,
        "total_reports": total_reports,
        "success_rate": round(success_uploads / max(total_uploads, 1) * 100, 1),
        "extraction_accuracy": accuracy,
        "uploads_this_week": week_uploads,
        "success_uploads": success_uploads,
        "failed_uploads": failed_uploads,
        "file_types": {ft: ct for ft, ct in file_types},
        "daily_uploads": [{"date": str(d), "count": c} for d, c in daily],
        "previews_total": previews_total,
        "previews_corrected": previews_corrected,
    }


# ──────────────────────────────────────────────────────────────
#  EXPORT (CSV, JSON, Excel)
# ──────────────────────────────────────────────────────────────

@router.get("/export/{sheet_id}/{format}")
def export_data(
    sheet_id: int,
    format: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export sheet data as CSV, JSON, or Excel."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    if not records:
        raise HTTPException(status_code=400, detail="No data to export")

    safe_name = sheet.name.replace(" ", "_")

    if format == "csv":
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
        content = output.getvalue().encode("utf-8")
        log_activity(db, user.id, "export", f"Exported {len(records)} records as CSV", category="analytics", sheet_id=sheet_id)
        return Response(content=content, media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'})

    elif format == "json":
        content = json.dumps(records, indent=2, default=str).encode("utf-8")
        log_activity(db, user.id, "export", f"Exported {len(records)} records as JSON", category="analytics", sheet_id=sheet_id)
        return Response(content=content, media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{safe_name}.json"'})

    elif format == "excel":
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = sheet.name[:31]
            headers = list(records[0].keys())
            ws.append(headers)
            for rec in records:
                ws.append([rec.get(h, "") for h in headers])
            # Style header
            for cell in ws[1]:
                cell.font = openpyxl.styles.Font(bold=True)
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            log_activity(db, user.id, "export", f"Exported {len(records)} records as Excel", category="analytics", sheet_id=sheet_id)
            return Response(content=buf.getvalue(),
                            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f'attachment; filename="{safe_name}.xlsx"'})
        except ImportError:
            raise HTTPException(status_code=400, detail="Excel export requires openpyxl. Use CSV or JSON.")

    else:
        raise HTTPException(status_code=400, detail="Format must be: csv, json, or excel")


# ──────────────────────────────────────────────────────────────
#  CROSS-SHEET COMPARISON
# ──────────────────────────────────────────────────────────────

@router.post("/compare")
def compare_sheets(
    data: CompareRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare two sheets using AI analysis."""
    sheet_a = db.query(SheetRegistry).filter(SheetRegistry.id == data.sheet_id_a).first()
    sheet_b = db.query(SheetRegistry).filter(SheetRegistry.id == data.sheet_id_b).first()

    if not sheet_a or not sheet_b:
        raise HTTPException(status_code=404, detail="One or both sheets not found")

    for s in [sheet_a, sheet_b]:
        if s.owner_id != user.id and not user.is_admin:
            raise HTTPException(status_code=403, detail=f"Not your sheet: {s.name}")

    cols_a = db.query(SheetColumn).filter(SheetColumn.sheet_id == sheet_a.id).order_by(SheetColumn.order).all()
    cols_b = db.query(SheetColumn).filter(SheetColumn.sheet_id == sheet_b.id).order_by(SheetColumn.order).all()

    records_a = read_all_data(sheet_a.google_sheet_id, sheet_a.tab_name)
    records_b = read_all_data(sheet_b.google_sheet_id, sheet_b.tab_name)

    prompt = f"""You are a data analyst comparing two datasets.

Sheet A: "{sheet_a.name}" ({len(records_a)} records)
Schema A: {', '.join(c.name for c in cols_a)}
Sample A (first 20): {json.dumps(records_a[:20], default=str)}

Sheet B: "{sheet_b.name}" ({len(records_b)} records)
Schema B: {', '.join(c.name for c in cols_b)}
Sample B (first 20): {json.dumps(records_b[:20], default=str)}

Produce a JSON comparison report:
{{
    "executive_summary": "Comparison summary with key differences and similarities",
    "metrics_comparison": [
        {{"metric": "name", "sheet_a": "value", "sheet_b": "value", "delta": "+/-X%", "insight": "explanation"}}
    ],
    "charts": [
        {{"title":"chart title", "type":"bar", "labels":["A","B"], "datasets":[
            {{"label":"{sheet_a.name}","data":[10]}},
            {{"label":"{sheet_b.name}","data":[20]}}
        ], "insight":"key takeaway"}}
    ],
    "key_differences": [{{"title":"diff title","detail":"explanation"}}],
    "common_patterns": [{{"title":"pattern","detail":"explanation"}}],
    "recommendations": [{{"action":"what to do","rationale":"why"}}]
}}

Return ONLY JSON."""

    try:
        analysis = call_llm_json(prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparison failed: {str(e)}")

    log_activity(db, user.id, "compare", 
                 f"Compared '{sheet_a.name}' vs '{sheet_b.name}'",
                 category="analytics", extra_data={"sheets": [data.sheet_id_a, data.sheet_id_b]})

    return {
        "sheet_a": {"name": sheet_a.name, "id": sheet_a.id, "record_count": len(records_a)},
        "sheet_b": {"name": sheet_b.name, "id": sheet_b.id, "record_count": len(records_b)},
        "analysis": analysis,
    }


# ──────────────────────────────────────────────────────────────
#  PREDICTIVE FORECASTING
# ──────────────────────────────────────────────────────────────

@router.post("/forecast/{sheet_id}")
def forecast(
    sheet_id: int,
    data: ForecastRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Predict future values for a numeric column."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    if not records:
        raise HTTPException(status_code=400, detail="No data")

    prompt = f"""You are a data forecasting expert.

Sheet: "{sheet.name}" ({len(records)} records)
Column to forecast: "{data.column_name}"
Forecast {data.periods} future periods.

Data (all rows, column "{data.column_name}"): {json.dumps([r.get(data.column_name, '') for r in records], default=str)}
Full data sample (first 30): {json.dumps(records[:30], default=str)}

Return JSON:
{{
    "summary": "Forecast summary and methodology",
    "trend": "increasing" or "decreasing" or "stable" or "volatile",
    "historical_values": [actual values as numbers],
    "forecasted_values": [{data.periods} predicted values as numbers],
    "forecast_labels": ["Period 1", "Period 2", ...],
    "confidence_interval": {{"low": [lower bounds], "high": [upper bounds]}},
    "charts": [
        {{"title":"Forecast chart", "type":"line",
          "labels":["existing labels...", "forecast labels..."],
          "datasets":[
            {{"label":"Historical","data":[..numbers..]}},
            {{"label":"Forecast","data":[null for historical, then forecast nums]}}
          ],
          "insight":"key takeaway"}}
    ],
    "factors": ["Factor 1 influencing forecast", "Factor 2"],
    "recommendations": [{{"action":"what to do","rationale":"why"}}]
}}

Return ONLY JSON."""

    try:
        analysis = call_llm_json(prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Forecasting failed: {str(e)}")

    log_activity(db, user.id, "forecast",
                 f"Ran forecast on '{data.column_name}' in '{sheet.name}' ({data.periods} periods)",
                 category="analytics", sheet_id=sheet_id)

    return {
        "sheet_name": sheet.name,
        "column": data.column_name,
        "periods": data.periods,
        "record_count": len(records),
        "analysis": analysis,
    }


# ──────────────────────────────────────────────────────────────
#  DATA QUALITY DASHBOARD
# ──────────────────────────────────────────────────────────────

@router.get("/data-quality/{sheet_id}")
def data_quality(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Comprehensive data quality analysis."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    columns = db.query(SheetColumn).filter(SheetColumn.sheet_id == sheet.id).order_by(SheetColumn.order).all()
    records = read_all_data(sheet.google_sheet_id, sheet.tab_name)

    if not records:
        return {"sheet_name": sheet.name, "record_count": 0, "quality": {}}

    col_names = [c.name for c in columns]
    total = len(records)

    # Compute stats per column
    column_stats = {}
    for col in col_names:
        values = [r.get(col, "") for r in records]
        non_empty = [v for v in values if v and str(v).strip()]
        unique = set(str(v).strip().lower() for v in non_empty)

        column_stats[col] = {
            "total": total,
            "filled": len(non_empty),
            "empty": total - len(non_empty),
            "completeness_pct": round(len(non_empty) / total * 100, 1),
            "unique_count": len(unique),
            "unique_pct": round(len(unique) / max(len(non_empty), 1) * 100, 1),
            "sample_values": list(unique)[:5],
        }

    overall_completeness = round(
        sum(s["completeness_pct"] for s in column_stats.values()) / max(len(column_stats), 1), 1
    )

    # Identify issues
    issues = []
    for col, stats in column_stats.items():
        if stats["completeness_pct"] < 50:
            issues.append({"column": col, "issue": "low_completeness", 
                          "detail": f"Only {stats['completeness_pct']}% filled"})
        if stats["unique_pct"] < 10 and stats["filled"] > 5:
            issues.append({"column": col, "issue": "low_uniqueness",
                          "detail": f"Only {stats['unique_count']} unique values"})

    return {
        "sheet_name": sheet.name,
        "record_count": total,
        "overall_completeness": overall_completeness,
        "column_stats": column_stats,
        "issues": issues,
        "column_names": col_names,
    }


# ──────────────────────────────────────────────────────────────
#  EXTRACTION ACCURACY TRACKING
# ──────────────────────────────────────────────────────────────

@router.get("/extraction-accuracy")
def extraction_accuracy(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Track extraction accuracy based on user corrections."""
    previews = db.query(ExtractionPreview).filter(
        ExtractionPreview.user_id == user.id,
        ExtractionPreview.status == "approved",
    ).order_by(ExtractionPreview.created_at.desc()).limit(50).all()

    total_approved = len(previews)
    total_corrected = sum(1 for p in previews if p.user_corrections)
    total_fields_corrected = sum(
        len(p.user_corrections.get("fields_changed", [])) if p.user_corrections else 0
        for p in previews
    )
    total_records = sum(len(p.records) for p in previews if p.records)

    accuracy_pct = round((1 - total_corrected / max(total_approved, 1)) * 100, 1)

    # Per-field accuracy
    field_corrections = {}
    for p in previews:
        if p.user_corrections:
            for change in p.user_corrections.get("fields_changed", []):
                field = change.get("field", "")
                field_corrections[field] = field_corrections.get(field, 0) + 1

    return {
        "total_reviewed": total_approved,
        "total_corrected": total_corrected,
        "total_fields_corrected": total_fields_corrected,
        "total_records": total_records,
        "accuracy_pct": accuracy_pct,
        "field_corrections": field_corrections,
        "corrections_over_time": [
            {
                "date": p.created_at.isoformat() if p.created_at else None,
                "had_corrections": bool(p.user_corrections),
                "correction_count": len(p.user_corrections.get("fields_changed", [])) if p.user_corrections else 0,
            }
            for p in previews[:20]
        ],
    }


# ──────────────────────────────────────────────────────────────
#  EXTRACTION DIFF / CHANGELOG
# ──────────────────────────────────────────────────────────────

@router.get("/extraction-history/{sheet_id}")
def extraction_history(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get extraction history with diffs/corrections for a sheet."""
    previews = db.query(ExtractionPreview).filter(
        ExtractionPreview.sheet_id == sheet_id,
        ExtractionPreview.user_id == user.id,
    ).order_by(ExtractionPreview.created_at.desc()).limit(20).all()

    return [
        {
            "id": p.id,
            "filename": p.filename,
            "status": p.status,
            "record_count": len(p.records) if p.records else 0,
            "records_inserted": p.records_inserted,
            "had_corrections": bool(p.user_corrections),
            "corrections": p.user_corrections,
            "confidence_scores": p.confidence_scores,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "resolved_at": p.resolved_at.isoformat() if p.resolved_at else None,
        }
        for p in previews
    ]


# ──────────────────────────────────────────────────────────────
#  NL → CHART (used by chat)
# ──────────────────────────────────────────────────────────────

@router.post("/nl-chart/{sheet_id}")
def nl_to_chart(
    sheet_id: int,
    data: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a chart from natural language description."""
    question = data.get("question", "")
    if not question:
        raise HTTPException(status_code=400, detail="Question required")

    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    if not records:
        raise HTTPException(status_code=400, detail="No data")

    prompt = f"""You are a data visualization expert.

The user wants: "{question}"

Sheet: "{sheet.name}" ({len(records)} records)
Columns: {', '.join(records[0].keys()) if records else 'unknown'}
Data (first 40): {json.dumps(records[:40], default=str)}

Generate a chart specification AND a text answer. Return JSON:
{{
    "answer": "Text explanation of what the chart shows",
    "chart": {{
        "title": "Chart title",
        "type": "bar" or "doughnut" or "line" or "horizontalBar",
        "labels": ["Label1", "Label2"],
        "data": [10, 20],
        "insight": "Key takeaway"
    }}
}}

IMPORTANT: labels and data arrays MUST be same length. Data values must be numbers.
Return ONLY JSON."""

    try:
        result = call_llm_json(prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return result


# ──────────────────────────────────────────────────────────────
#  EMAIL REPORT
# ──────────────────────────────────────────────────────────────

@router.post("/email-report")
def email_report(
    data: EmailReportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a saved report as PDF via email."""
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.base import MIMEBase
    from email.mime.text import MIMEText
    from email import encoders

    from app.visualization.models import GeneratedReport
    from app.services.pdf_generator import generate_report_pdf
    from app.config.settings import get_settings

    settings = get_settings()

    report = db.query(GeneratedReport).filter(GeneratedReport.id == data.report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.user_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your report")

    # Generate PDF
    pdf_bytes = generate_report_pdf(
        report_data=report.report_data,
        sheet_name=report.sheet_name,
        record_count=report.record_count,
        report_type=report.report_type,
        requirement=report.requirement,
    )

    # Check email settings
    smtp_host = settings.SMTP_HOST
    smtp_port = settings.SMTP_PORT
    smtp_user = settings.SMTP_USER
    smtp_pass = settings.SMTP_PASS
    smtp_from = settings.SMTP_FROM or smtp_user

    if not all([smtp_host, smtp_user, smtp_pass]):
        raise HTTPException(
            status_code=400,
            detail="Email not configured. Set SMTP_HOST, SMTP_USER, SMTP_PASS environment variables."
        )

    # Build email
    msg = MIMEMultipart()
    msg['From'] = smtp_from
    msg['To'] = data.email
    msg['Subject'] = data.subject

    body = f"""Hello,

Please find attached the AI-generated report for "{report.sheet_name}".

Report Type: {report.report_type.title()}
Generated: {report.created_at.strftime('%B %d, %Y at %I:%M %p') if report.created_at else 'N/A'}

— AI Sheet Intelligence
"""
    msg.attach(MIMEText(body, 'plain'))

    # Attach PDF
    part = MIMEBase('application', 'pdf')
    part.set_payload(pdf_bytes)
    encoders.encode_base64(part)
    filename = f"{report.sheet_name}_{report.report_type}_report.pdf".replace(" ", "_")
    part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
    msg.attach(part)

    # Send
    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send email: {str(e)}")

    log_activity(db, user.id, "email_report",
                 f"Emailed report '{report.title}' to {data.email}",
                 category="analytics",
                 extra_data={"report_id": data.report_id, "email": data.email})

    return {"message": f"Report emailed to {data.email}"}
