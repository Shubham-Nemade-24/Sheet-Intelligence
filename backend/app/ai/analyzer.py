"""
AI-powered data analysis service.
"""

import logging
from typing import List, Dict, Any

from app.services.llm import call_llm_json

logger = logging.getLogger(__name__)


def analyze_sheet_data(
    sheet_name: str,
    columns: list,
    records: List[dict],
) -> Dict[str, Any]:
    """
    Analyze sheet data and return insights.

    Args:
        sheet_name: Name of the sheet
        columns: List of SheetColumn objects
        records: List of record dicts from Google Sheet

    Returns:
        Analysis dict with summary, patterns, recommendations, anomalies, distributions
    """
    from app.ai.prompt_engine import generate_analysis_prompt

    if not records:
        return {
            "summary": "No data available for analysis.",
            "patterns": [],
            "recommendations": ["Upload documents to populate the sheet."],
            "anomalies": [],
            "distributions": {},
        }

    prompt = generate_analysis_prompt(sheet_name, columns, records)

    try:
        result = call_llm_json(prompt)
        return result
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return {
            "summary": f"Analysis could not be generated: {str(e)}",
            "patterns": [],
            "recommendations": [],
            "anomalies": [],
            "distributions": {},
        }
