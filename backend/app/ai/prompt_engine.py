"""
Dynamic prompt generation engine.
Builds extraction prompts from column schemas.
"""


EXTRACTION_TEMPLATE = """You are a precise data extraction expert.

Extract structured data from this document according to the specified schema.
For each extracted field, also provide a CONFIDENCE SCORE (0.0 to 1.0) indicating how certain you are.

Document Text:
---
{text}
---

Target Schema:
{schema}

Rules:
- Return a JSON object with keys "records" and "confidence_scores"
- "records" is a list of extracted records with keys matching column names exactly
- "confidence_scores" is a list (same length as records) where each item is an object mapping column names to confidence (0.0-1.0)
  - 1.0 = value clearly present in document
  - 0.7-0.9 = value likely correct but somewhat ambiguous
  - 0.3-0.6 = value uncertain, educated guess
  - 0.0-0.2 = value not found, defaulted
- Use "" (empty string) for missing or not found fields (with confidence 0.0)
- Format dates as YYYY-MM-DD when possible
- Keep values concise and clean (no extra whitespace or newlines)
- Do not invent or hallucinate data — only extract what is present in the document
- If the document contains data for multiple records/entries, extract ALL of them

Return ONLY a valid JSON object like:
{{"records": [{{"col1": "val1", "col2": "val2"}}], "confidence_scores": [{{"col1": 0.95, "col2": 0.7}}]}}
"""


def generate_extraction_prompt(sheet, columns, text: str) -> str:
    """
    Generate a schema-aware extraction prompt.

    Args:
        sheet: SheetRegistry instance
        columns: List of SheetColumn instances
        text: Document text to extract from

    Returns:
        Formatted prompt string
    """
    schema_parts = []
    for col in columns:
        desc = col.description if col.description else "Extract if present"
        required = " (REQUIRED)" if col.is_required else ""
        schema_parts.append(f'  "{col.name}": "{desc}"{required}')

    schema_str = "{\n" + ",\n".join(schema_parts) + "\n}"

    # Truncate very long documents
    max_chars = 8000
    truncated_text = text[:max_chars] if len(text) > max_chars else text

    return EXTRACTION_TEMPLATE.format(
        text=truncated_text,
        schema=schema_str,
    )


ANALYSIS_PROMPT = """You are a senior data analyst producing a comprehensive report.

Analyze the following structured data from Google Sheet "{sheet_name}".

Column Schema:
{schema}

Data ({count} rows):
{data}

Produce a detailed JSON report with EXACTLY these keys:

{{
    "executive_summary": "3-5 sentence comprehensive overview of what this data reveals. Include key numbers and percentages.",

    "key_metrics": [
        {{
            "label": "Name of the metric",
            "value": "The value (e.g. '156', '78%', '$12,450')",
            "trend": "up" or "down" or "neutral",
            "description": "One line explaining significance"
        }}
    ],

    "charts": [
        {{
            "title": "Descriptive chart title",
            "type": "doughnut" or "bar" or "line" or "horizontalBar",
            "description": "Why this chart matters and what it shows",
            "labels": ["Label1", "Label2"],
            "data": [10, 20],
            "insight": "Key takeaway from this chart"
        }}
    ],

    "top_findings": [
        {{
            "icon": "🔍" or "📊" or "⚠️" or "✅" or "💡",
            "title": "Short finding title",
            "detail": "Detailed explanation with specific data references"
        }}
    ],

    "data_quality": {{
        "completeness_pct": 85,
        "issues": ["List of data quality issues found"],
        "suggestions": ["List of improvement suggestions"]
    }},

    "recommendations": [
        {{
            "priority": "high" or "medium" or "low",
            "action": "Specific actionable recommendation",
            "rationale": "Why this matters based on the data"
        }}
    ]
}}

IMPORTANT RULES FOR CHARTS:
- Create 3-5 meaningful charts that reveal actual insights
- Charts should show distributions, comparisons, trends, or breakdowns
- Use doughnut for proportions (< 6 categories), bar for comparisons, line for time series, horizontalBar for ranked categories
- Labels and data arrays MUST be same length
- Data values must be numbers, not strings
- Choose charts that tell a story about the data — not random columns

Return ONLY the JSON object."""


def generate_analysis_prompt(sheet_name: str, columns, records: list, max_rows: int = 150) -> str:
    """Generate a comprehensive analysis prompt for sheet data."""
    schema_parts = []
    for col in columns:
        schema_parts.append(f"- {col.name}: {col.description or 'No description'}")

    schema_str = "\n".join(schema_parts)

    # Format data as compact text
    data_lines = []
    for i, record in enumerate(records[:max_rows]):
        parts = [f"{k}: {v}" for k, v in record.items() if v]
        data_lines.append(f"Row {i + 1}: {', '.join(parts)}")

    data_str = "\n".join(data_lines)

    return ANALYSIS_PROMPT.format(
        sheet_name=sheet_name,
        schema=schema_str,
        count=len(records),
        data=data_str,
    )


# =============================================================================
# CUSTOM REPORT PROMPT
# =============================================================================

CUSTOM_REPORT_PROMPT = """You are a senior data analyst fulfilling a specific report request.

The user wants a SPECIFIC report/analysis from Google Sheet "{sheet_name}".

USER'S REQUEST:
"{requirement}"

Column Schema:
{schema}

Data ({count} rows):
{data}

Produce a focused JSON report addressing the user's specific request. Use EXACTLY these keys:

{{
    "executive_summary": "Directly address the user's request with a clear 3-5 sentence summary including specific data points and numbers.",

    "key_metrics": [
        {{
            "label": "Name of metric relevant to the request",
            "value": "The value",
            "trend": "up" or "down" or "neutral",
            "description": "Why this metric matters for their request"
        }}
    ],

    "charts": [
        {{
            "title": "Chart title relevant to the request",
            "type": "doughnut" or "bar" or "line" or "horizontalBar",
            "description": "What this chart reveals about the request",
            "labels": ["Label1", "Label2"],
            "data": [10, 20],
            "insight": "Key takeaway"
        }}
    ],

    "top_findings": [
        {{
            "icon": "🔍" or "📊" or "⚠️" or "✅" or "💡",
            "title": "Finding title",
            "detail": "Detailed finding with specific data references"
        }}
    ],

    "data_quality": {{
        "completeness_pct": 85,
        "issues": ["Issues relevant to this analysis"],
        "suggestions": ["Suggestions for improvement"]
    }},

    "recommendations": [
        {{
            "priority": "high" or "medium" or "low",
            "action": "Specific recommendation based on the requested analysis",
            "rationale": "Why this matters"
        }}
    ]
}}

IMPORTANT:
- Focus ONLY on what the user asked for
- Reference specific rows, names, and values from the data
- Create 2-4 charts that directly relate to the user's request
- Be thorough and data-driven
- Labels and data arrays MUST be same length
- Data values must be numbers

Return ONLY the JSON object."""


def generate_custom_report_prompt(
    sheet_name: str, columns, records: list, requirement: str, max_rows: int = 150
) -> str:
    """Generate a custom report prompt based on user's specific requirement."""
    schema_parts = []
    for col in columns:
        schema_parts.append(f"- {col.name}: {col.description or 'No description'}")

    schema_str = "\n".join(schema_parts)

    data_lines = []
    for i, record in enumerate(records[:max_rows]):
        parts = [f"{k}: {v}" for k, v in record.items() if v]
        data_lines.append(f"Row {i + 1}: {', '.join(parts)}")

    data_str = "\n".join(data_lines)

    return CUSTOM_REPORT_PROMPT.format(
        sheet_name=sheet_name,
        requirement=requirement,
        schema=schema_str,
        count=len(records),
        data=data_str,
    )

