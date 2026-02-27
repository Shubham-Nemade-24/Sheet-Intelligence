"""
Sheet CRUD router — user-scoped.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.utils.database import get_db
from app.auth.models import User
from app.auth.dependencies import get_current_user
from app.sheets.models import SheetRegistry, SheetColumn
from app.sheets.schemas import SheetCreate, SheetUpdate, SheetResponse
from app.services.google_sheets import validate_sheet_access, ensure_headers

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/sheets", tags=["sheets"])


@router.get("/", response_model=list[SheetResponse])
def list_sheets(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List sheets owned by the current user (admins see all)."""
    if user.is_admin:
        sheets = db.query(SheetRegistry).all()
    else:
        sheets = db.query(SheetRegistry).filter(SheetRegistry.owner_id == user.id).all()
    return sheets


@router.post("/", response_model=SheetResponse, status_code=status.HTTP_201_CREATED)
def create_sheet(
    data: SheetCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new sheet and validate Google Sheets access."""
    # Validate Google Sheet access
    try:
        is_valid, error = validate_sheet_access(data.google_sheet_id, data.tab_name)
        if not is_valid:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot access Google Sheet: {error}. "
                       f"Make sure you've shared the sheet with the service account email.",
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Sheet validation skipped: {e}")

    # Create sheet
    sheet = SheetRegistry(
        name=data.name,
        description=data.description,
        google_sheet_id=data.google_sheet_id,
        tab_name=data.tab_name,
        owner_id=user.id,
    )
    db.add(sheet)
    db.flush()

    # Create columns
    for col_data in data.columns:
        col = SheetColumn(
            sheet_id=sheet.id,
            name=col_data.name,
            description=col_data.description,
            order=col_data.order,
            is_required=col_data.is_required,
        )
        db.add(col)

    db.commit()
    db.refresh(sheet)

    # Auto-setup headers in Google Sheet
    column_names = [c.name for c in data.columns]
    if column_names:
        try:
            ensure_headers(data.google_sheet_id, data.tab_name, column_names)
            logger.info(f"Headers set up for sheet '{data.name}'")
        except Exception as e:
            logger.warning(f"Could not set up headers: {e}")

    return sheet


@router.get("/{sheet_id}", response_model=SheetResponse)
def get_sheet(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get sheet details (owner or admin only)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")
    return sheet


@router.put("/{sheet_id}", response_model=SheetResponse)
def update_sheet(
    sheet_id: int,
    data: SheetUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update sheet (owner or admin only)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    # Update basic fields
    if data.name is not None:
        sheet.name = data.name
    if data.description is not None:
        sheet.description = data.description
    if data.google_sheet_id is not None:
        sheet.google_sheet_id = data.google_sheet_id
    if data.tab_name is not None:
        sheet.tab_name = data.tab_name

    # Update columns if provided
    if data.columns is not None:
        # Clear old columns
        db.query(SheetColumn).filter(SheetColumn.sheet_id == sheet.id).delete()

        for col_data in data.columns:
            col = SheetColumn(
                sheet_id=sheet.id,
                name=col_data.name,
                description=col_data.description,
                order=col_data.order,
                is_required=col_data.is_required,
            )
            db.add(col)

        # Update headers in Google Sheet
        column_names = [c.name for c in data.columns]
        if column_names:
            try:
                ensure_headers(
                    data.google_sheet_id or sheet.google_sheet_id,
                    data.tab_name or sheet.tab_name,
                    column_names,
                )
            except Exception as e:
                logger.warning(f"Could not update headers: {e}")

    db.commit()
    db.refresh(sheet)
    return sheet


@router.delete("/{sheet_id}")
def delete_sheet(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete sheet (owner or admin only)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    db.delete(sheet)
    db.commit()
    return {"detail": "Sheet deleted"}
