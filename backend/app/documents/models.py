"""
Document ingestion log with user ownership.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, JSON
from app.utils.database import Base


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id = Column(Integer, primary_key=True, index=True)

    # Owner
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    # Target sheet
    sheet_id = Column(Integer, ForeignKey("sheet_registry.id", ondelete="SET NULL"), nullable=True)

    # File info
    original_filename = Column(String, nullable=False)
    file_type = Column(String, default="")

    # AI processing
    extracted_text = Column(Text, default="")
    generated_prompt = Column(Text, default="")
    llm_response = Column(Text, default="")

    # Results
    records_extracted = Column(Integer, default=0)
    records_inserted = Column(Integer, default=0)
    validation_errors = Column(JSON, nullable=True)
    status = Column(String, default="pending")  # pending, success, partial, failed

    created_at = Column(DateTime, default=datetime.utcnow)
