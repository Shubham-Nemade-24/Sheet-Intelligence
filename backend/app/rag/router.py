"""
RAG chat router — per-user, per-sheet.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional, List

from app.utils.database import get_db
from app.auth.models import User
from app.auth.dependencies import get_current_user
from app.sheets.models import SheetRegistry
from app.services.google_sheets import read_all_data
from app.rag.vector_store import build_index, delete_index
from app.rag.retriever import retrieve_and_answer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/rag", tags=["rag"])


class ChatRequest(BaseModel):
    sheet_id: int
    question: str


class ChatResponse(BaseModel):
    answer: str
    sources: list = []
    found_results: bool = False


class IndexResponse(BaseModel):
    message: str
    documents_indexed: int = 0


@router.post("/chat", response_model=ChatResponse)
def chat(
    data: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ask a question about sheet data (user-scoped)."""
    # Verify ownership
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == data.sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    result = retrieve_and_answer(
        user_id=user.id,
        sheet_id=data.sheet_id,
        question=data.question,
    )

    return ChatResponse(**result)


@router.post("/build-index/{sheet_id}", response_model=IndexResponse)
def build_sheet_index(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Build/rebuild FAISS index for a sheet (per-user)."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    # Fetch data from Google Sheet
    try:
        records = read_all_data(sheet.google_sheet_id, sheet.tab_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read sheet data: {str(e)}")

    if not records:
        return IndexResponse(message="No data found in Google Sheet", documents_indexed=0)

    # Build index
    count = build_index(user_id=user.id, sheet_id=sheet_id, records=records)

    return IndexResponse(
        message=f"Index built successfully with {count} documents",
        documents_indexed=count,
    )


@router.delete("/index/{sheet_id}")
def clear_index(
    sheet_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Clear FAISS index for a sheet."""
    sheet = db.query(SheetRegistry).filter(SheetRegistry.id == sheet_id).first()
    if not sheet:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if sheet.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your sheet")

    delete_index(user_id=user.id, sheet_id=sheet_id)
    return {"detail": "Index cleared"}
