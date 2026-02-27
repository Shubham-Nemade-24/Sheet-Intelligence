"""
Visualization, analytics, custom reports, PDF download, and report history.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.utils.database import get_db
from app.auth.models import User
from app.auth.dependencies import get_current_user
from app.sheets.models import SheetRegistry, SheetColumn
from app.visualization.models import GeneratedReport
from app.services.google_sheets import read_all_data
from app.services.llm import call_llm_json
from app.ai.prompt_engine import generate_analysis_prompt, generate_custom_report_prompt
from app.services.pdf_generator import generate_report_pdf

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/visualization", tags=["visualization"])


# =============================================================================
# SCHEMAS
# =============================================================================

class CustomReportRequest(BaseModel):
    requirement: str


class SaveReportRequest(BaseModel):
    report_type: str = "full"  # "full" or "custom"
    title: str = "Analytics Report"
    requirement: str | None = None
    report_data: dict


# =============================================================================
# EXISTING ENDPOINTS
# =============================================================================

@router.get("/data/{sheet_id}")
def get_sheet_data(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get raw data from a Google Sheet (owner or admin only)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    try:
        records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read data: {str(e)}")

    return {
        "sheet_name": sheet.name,
        "record_count": len(records),
        "records": records,
    }


@router.get("/analytics/{sheet_id}")
def get_analytics(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get AI-powered analytics for a sheet (owner or admin only)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    columns = db.query(SheetColumn).filter(
        SheetColumn.sheet_id == sheet.id
    ).order_by(SheetColumn.order).all()

    # Fetch data
    try:
        records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read data: {str(e)}")

    if not records:
        return {
            "sheet_name": sheet.name,
            "record_count": 0,
            "analysis": {
                "summary": "No data available for analysis.",
                "patterns": [],
                "recommendations": ["Upload some documents to populate the sheet."],
                "anomalies": [],
                "distributions": {},
            },
        }

    # Generate analysis prompt and get AI insights
    prompt = generate_analysis_prompt(sheet.name, columns, records)

    try:
        analysis = call_llm_json(prompt)
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        analysis = {
            "summary": "Analysis could not be generated.",
            "patterns": [],
            "recommendations": [],
            "anomalies": [],
            "distributions": {},
        }

    return {
        "sheet_name": sheet.name,
        "record_count": len(records),
        "analysis": analysis,
    }


# =============================================================================
# CUSTOM REPORT GENERATION
# =============================================================================

@router.post("/custom-report/{sheet_id}")
def generate_custom_report(
    sheet_id: int,
    request: CustomReportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a custom report based on user's specific requirement."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    columns = db.query(SheetColumn).filter(
        SheetColumn.sheet_id == sheet.id
    ).order_by(SheetColumn.order).all()

    try:
        records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read data: {str(e)}")

    if not records:
        raise HTTPException(status_code=400, detail="No data in sheet to analyze")

    prompt = generate_custom_report_prompt(
        sheet.name, columns, records, request.requirement
    )

    try:
        analysis = call_llm_json(prompt)
    except Exception as e:
        logger.error(f"Custom report failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI analysis failed: {str(e)}")

    return {
        "sheet_name": sheet.name,
        "record_count": len(records),
        "requirement": request.requirement,
        "analysis": analysis,
    }


# =============================================================================
# SAVE REPORT
# =============================================================================

@router.post("/report/{sheet_id}/save")
def save_report(
    sheet_id: int,
    request: SaveReportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a generated report to the database for later viewing."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    report = GeneratedReport(
        user_id=user.id,
        sheet_id=sheet.id,
        report_type=request.report_type,
        title=request.title,
        requirement=request.requirement,
        report_data=request.report_data,
        sheet_name=sheet.name,
        record_count=len(request.report_data.get("key_metrics", [])),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {"id": report.id, "message": "Report saved successfully"}


# =============================================================================
# REPORT HISTORY
# =============================================================================

@router.get("/reports/{sheet_id}")
def get_report_history(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get previously generated reports for a sheet."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    reports = db.query(GeneratedReport).filter(
        GeneratedReport.sheet_id == sheet_id,
        GeneratedReport.user_id == user.id,
    ).order_by(GeneratedReport.created_at.desc()).limit(20).all()

    return [
        {
            "id": r.id,
            "report_type": r.report_type,
            "title": r.title,
            "requirement": r.requirement,
            "sheet_name": r.sheet_name,
            "record_count": r.record_count,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in reports
    ]


# =============================================================================
# VIEW SINGLE REPORT
# =============================================================================

@router.get("/report/{report_id}")
def get_report(
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific saved report with full data."""
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.user_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your report")

    return {
        "id": report.id,
        "report_type": report.report_type,
        "title": report.title,
        "requirement": report.requirement,
        "sheet_name": report.sheet_name,
        "record_count": report.record_count,
        "report_data": report.report_data,
        "created_at": report.created_at.isoformat() if report.created_at else None,
    }


# =============================================================================
# PDF DOWNLOAD
# =============================================================================

@router.get("/report/{report_id}/pdf")
def download_report_pdf(
    report_id: int,
    token: str = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download a saved report as PDF. Supports both Bearer auth and ?token= query param."""
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.user_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your report")

    try:
        pdf_bytes = generate_report_pdf(
            report_data=report.report_data,
            sheet_name=report.sheet_name,
            record_count=report.record_count,
            report_type=report.report_type,
            requirement=report.requirement,
        )
    except Exception as e:
        logger.error(f"PDF generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

    filename = f"{report.sheet_name}_{report.report_type}_report.pdf".replace(" ", "_")

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.post("/report/{sheet_id}/generate-pdf")
def generate_pdf_from_data(
    sheet_id: int,
    request: SaveReportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and download PDF directly from report data (without saving)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    try:
        # Get record count from sheet
        records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
        record_count = len(records)
    except Exception:
        record_count = 0

    try:
        pdf_bytes = generate_report_pdf(
            report_data=request.report_data,
            sheet_name=sheet.name,
            record_count=record_count,
            report_type=request.report_type,
            requirement=request.requirement,
        )
    except Exception as e:
        logger.error(f"PDF generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

    filename = f"{sheet.name}_{request.report_type}_report.pdf".replace(" ", "_")

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
