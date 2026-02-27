"""
Document upload and processing router — supports multiple files including images.
"""

import os
import logging
import tempfile
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.utils.database import get_db
from app.auth.models import User
from app.auth.dependencies import get_current_user
from app.sheets.models import SheetRegistry, SheetColumn
from app.documents.models import IngestionLog
from app.documents.schemas import UploadResponse, BatchUploadResponse, LogResponse
from app.services.text_extractor import extract_text
from app.services.llm import call_llm, call_llm_json
from app.services.google_sheets import append_row, ensure_headers
from app.ai.prompt_engine import generate_extraction_prompt
from app.ai.extractor import extract_and_validate, records_to_rows
from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])

# Allowed file extensions
ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".txt",
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif",
}


@router.post("/upload", response_model=BatchUploadResponse)
async def upload_documents(
    files: List[UploadFile] = File(...),
    sheet_id: int = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload one or more documents (PDF, DOCX, TXT, or images),
    extract data via AI, and insert into Google Sheet.
    """
    # Verify sheet ownership
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    # Get columns
    columns = db.query(SheetColumn).filter(
        SheetColumn.sheet_id == sheet.id
    ).order_by(SheetColumn.order).all()

    if not columns:
        raise HTTPException(status_code=400, detail="Sheet has no columns defined")

    column_names = [c.name for c in columns]

    # Process each file
    results: List[UploadResponse] = []
    total_extracted = 0
    total_inserted = 0
    successful_files = 0

    for file in files:
        result = await _process_single_file(
            file=file,
            sheet=sheet,
            columns=columns,
            column_names=column_names,
            user=user,
            db=db,
        )
        results.append(result)
        total_extracted += result.records_extracted
        total_inserted += result.records_inserted
        if result.status in ("success", "partial"):
            successful_files += 1

    failed_files = len(files) - successful_files

    return BatchUploadResponse(
        total_files=len(files),
        successful_files=successful_files,
        failed_files=failed_files,
        total_records_extracted=total_extracted,
        total_records_inserted=total_inserted,
        results=results,
        message=f"Processed {len(files)} files: {total_extracted} records extracted, {total_inserted} inserted into '{sheet.name}'",
    )


async def _process_single_file(
    file: UploadFile,
    sheet,
    columns,
    column_names: List[str],
    user: User,
    db: Session,
) -> UploadResponse:
    """Process a single uploaded file and return the result."""
    tmp_path = None
    try:
        suffix = os.path.splitext(file.filename or "file")[1].lower()

        # Validate extension
        if suffix not in ALLOWED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type: {suffix}. "
                f"Supported: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        # Extract text
        text = extract_text(tmp_path)
        if not text or len(text.strip()) < 10:
            raise ValueError("Could not extract sufficient text from document")

        # Generate prompt and extract
        prompt = generate_extraction_prompt(sheet, columns, text)
        records, confidence_scores, raw_response, errors = extract_and_validate(prompt, columns)

        # Insert into Google Sheet (with dedup)
        rows = records_to_rows(records, column_names)
        inserted = 0
        skipped = 0

        for row in rows:
            try:
                was_inserted, msg = append_row(
                    sheet.google_sheet_id, sheet.tab_name, row, column_names, deduplicate=True
                )
                if was_inserted:
                    inserted += 1
                else:
                    skipped += 1
                    errors.append(msg)
            except Exception as e:
                logger.error(f"Failed to insert row: {e}")
                errors.append(f"Row insertion failed: {str(e)}")

        # Log
        log_status = "success" if inserted > 0 and not [e for e in errors if "failed" in e.lower()] else (
            "partial" if inserted > 0 else "failed"
        )
        log = IngestionLog(
            user_id=user.id,
            sheet_id=sheet.id,
            original_filename=file.filename or "unknown",
            file_type=suffix.lstrip("."),
            extracted_text=text[:5000],
            generated_prompt=prompt[:3000],
            llm_response=raw_response[:5000] if raw_response else "",
            records_extracted=len(records),
            records_inserted=inserted,
            validation_errors=errors if errors else None,
            status=log_status,
        )
        db.add(log)
        db.commit()

        return UploadResponse(
            status=log_status,
            filename=file.filename or "unknown",
            sheet_name=sheet.name,
            records_extracted=len(records),
            records_inserted=inserted,
            validation_errors=errors,
            message=f"Extracted {len(records)} records, inserted {inserted}",
        )

    except Exception as e:
        logger.exception(f"Upload failed for {file.filename}: {e}")

        # Log failure
        log = IngestionLog(
            user_id=user.id,
            sheet_id=sheet.id,
            original_filename=file.filename or "unknown",
            file_type="",
            status="failed",
            validation_errors=[str(e)],
        )
        db.add(log)
        db.commit()

        return UploadResponse(
            status="failed",
            filename=file.filename or "unknown",
            sheet_name=sheet.name,
            records_extracted=0,
            records_inserted=0,
            validation_errors=[str(e)],
            message=f"Failed: {str(e)}",
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.get("/logs", response_model=list[LogResponse])
def get_logs(
    sheet_id: int = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get ingestion logs for the current user."""
    query = db.query(IngestionLog).filter(IngestionLog.user_id == user.id)

    if sheet_id:
        query = query.filter(IngestionLog.sheet_id == sheet_id)

    return query.order_by(IngestionLog.created_at.desc()).limit(50).all()
