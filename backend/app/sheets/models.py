"""
Sheet models with user ownership.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.utils.database import Base


class SheetRegistry(Base):
    __tablename__ = "sheet_registry"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    google_sheet_id = Column(String, nullable=False)
    tab_name = Column(String, default="Sheet1")

    # Owner
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    columns = relationship("SheetColumn", back_populates="sheet", cascade="all, delete-orphan")
    owner = relationship("app.auth.models.User", backref="sheets")


class SheetColumn(Base):
    __tablename__ = "sheet_columns"

    id = Column(Integer, primary_key=True, index=True)
    sheet_id = Column(Integer, ForeignKey("sheet_registry.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    order = Column(Integer, default=0)
    is_required = Column(Boolean, default=False)

    sheet = relationship("SheetRegistry", back_populates="columns")
