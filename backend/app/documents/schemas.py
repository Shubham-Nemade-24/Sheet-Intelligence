"""
Document upload response schemas.
"""

from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional


class UploadResponse(BaseModel):
    status: str
    filename: str
    sheet_name: str
    records_extracted: int
    records_inserted: int
    validation_errors: list = []
    message: str = ""


class BatchUploadResponse(BaseModel):
    total_files: int
    successful_files: int
    failed_files: int
    total_records_extracted: int
    total_records_inserted: int
    results: List[UploadResponse]
    message: str = ""


class LogResponse(BaseModel):
    id: int
    user_id: int
    sheet_id: Optional[int]
    original_filename: str
    file_type: str
    records_extracted: int
    records_inserted: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
