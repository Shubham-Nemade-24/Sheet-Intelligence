"""
Activity logging utility — provides a simple function to log events.
"""

import logging
from app.core.models import ActivityLog

logger = logging.getLogger(__name__)


def log_activity(
    db,
    user_id: int,
    action: str,
    description: str,
    category: str = "general",
    sheet_id: int = None,
    resource_type: str = None,
    resource_name: str = None,
    extra_data: dict = None,
    status: str = "success",
):
    """Log an activity event. Non-blocking — errors are swallowed."""
    try:
        log = ActivityLog(
            user_id=user_id,
            action=action,
            category=category,
            sheet_id=sheet_id,
            resource_type=resource_type,
            resource_name=resource_name,
            description=description,
            extra_data=extra_data,
            status=status,
        )
        db.add(log)
        db.commit()
    except Exception as e:
        logger.warning(f"Failed to log activity: {e}")
        try:
            db.rollback()
        except Exception:
            pass
