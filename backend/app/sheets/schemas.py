"""
Sheet Pydantic schemas.
"""

from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional


class ColumnSchema(BaseModel):
    name: str
    description: str = ""
    order: int = 0
    is_required: bool = False


class SheetCreate(BaseModel):
    name: str
    description: str = ""
    google_sheet_id: str
    tab_name: str = "Sheet1"
    columns: List[ColumnSchema] = []


class SheetUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    google_sheet_id: Optional[str] = None
    tab_name: Optional[str] = None
    columns: Optional[List[ColumnSchema]] = None


class ColumnResponse(BaseModel):
    id: int
    name: str
    description: str
    order: int
    is_required: bool

    class Config:
        from_attributes = True


class SheetResponse(BaseModel):
    id: int
    name: str
    description: str
    google_sheet_id: str
    tab_name: str
    owner_id: int
    created_at: datetime
    updated_at: datetime
    columns: List[ColumnResponse] = []

    class Config:
        from_attributes = True
