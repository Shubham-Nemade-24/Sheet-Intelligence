"""
Generated report model for persisting analytics reports.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from app.utils.database import Base


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)

    # Owner
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    # Target sheet
    sheet_id = Column(Integer, ForeignKey("sheet_registry.id", ondelete="SET NULL"), nullable=True, index=True)

    # Report type: "full" or "custom"
    report_type = Column(String, default="full")

    # Title / label for the report
    title = Column(String, default="Analytics Report")

    # For custom reports: the user's requirement text
    requirement = Column(Text, nullable=True)

    # The full report JSON data
    report_data = Column(JSON, nullable=False)

    # Sheet name snapshot (so history makes sense even if sheet is renamed)
    sheet_name = Column(String, default="")

    # Record count at time of report
    record_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
