"""
PDF report generator service.
Converts report JSON data into a styled PDF with actual chart images using
ReportLab + matplotlib.
"""

import io
import logging
from datetime import datetime

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether, Image as RLImage
)

logger = logging.getLogger(__name__)

# Brand colors
PRIMARY = HexColor("#6366f1")
SECONDARY = HexColor("#a855f7")
TEXT_DARK = HexColor("#1e1e2e")
TEXT_GRAY = HexColor("#4a4a5a")
TEXT_LIGHT = HexColor("#6b6b7b")
BORDER_LIGHT = HexColor("#e0e0e8")

# Chart color palette (vibrant, matches frontend)
CHART_PALETTE = [
    "#6366f1", "#a855f7", "#ec4899", "#06b6d4",
    "#10b981", "#f59e0b", "#ef4444", "#3b82f6",
    "#22c55e", "#f97316",
]


def _render_chart_image(chart_data: dict, width_inch: float = 5.5, height_inch: float = 3.2) -> io.BytesIO:
    """
    Render a single chart as a PNG image in memory using matplotlib.
    Returns a BytesIO buffer with the PNG data.
    """
    chart_type = chart_data.get("type", "bar")
    labels = chart_data.get("labels", [])
    data = chart_data.get("data", [])
    title = chart_data.get("title", "")

    if not labels or not data or len(labels) != len(data):
        return None

    # Ensure data is numeric
    try:
        data = [float(d) for d in data]
    except (ValueError, TypeError):
        return None

    # Create figure with dark background
    fig, ax = plt.subplots(figsize=(width_inch, height_inch))
    fig.patch.set_facecolor("#12121a")
    ax.set_facecolor("#12121a")

    colors = CHART_PALETTE[:len(labels)]

    if chart_type == "doughnut":
        wedges, texts, autotexts = ax.pie(
            data, labels=None, colors=colors,
            autopct=lambda p: f'{p:.1f}%' if p > 5 else '',
            startangle=90, pctdistance=0.78,
            wedgeprops=dict(width=0.35, edgecolor="#12121a", linewidth=2),
        )
        for t in autotexts:
            t.set_color("white")
            t.set_fontsize(8)
        ax.legend(
            labels, loc="center left", bbox_to_anchor=(1, 0.5),
            fontsize=8, facecolor="#12121a", edgecolor="#333",
            labelcolor="white", framealpha=0.8
        )

    elif chart_type == "horizontalBar":
        y_pos = np.arange(len(labels))
        bars = ax.barh(y_pos, data, color=colors, height=0.6, edgecolor="none")
        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=8, color="#c0c0c8")
        ax.invert_yaxis()
        ax.set_xlabel("")
        ax.tick_params(axis="x", colors="#6b6b7b", labelsize=8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["bottom"].set_color("#333")
        ax.spines["left"].set_color("#333")
        ax.grid(axis="x", alpha=0.1, color="white")
        # Value labels
        for bar, val in zip(bars, data):
            ax.text(bar.get_width() + max(data) * 0.02, bar.get_y() + bar.get_height() / 2,
                    f'{val:g}', va="center", fontsize=7, color="#9898a6")

    elif chart_type == "line":
        ax.plot(labels, data, color=CHART_PALETTE[0], marker="o", linewidth=2,
                markersize=5, markerfacecolor="white", markeredgecolor=CHART_PALETTE[0])
        ax.fill_between(range(len(labels)), data, alpha=0.1, color=CHART_PALETTE[0])
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, fontsize=7.5, color="#9898a6", rotation=30, ha="right")
        ax.tick_params(axis="y", colors="#6b6b7b", labelsize=8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["bottom"].set_color("#333")
        ax.spines["left"].set_color("#333")
        ax.grid(axis="y", alpha=0.1, color="white")

    else:  # bar (default)
        x_pos = np.arange(len(labels))
        bars = ax.bar(x_pos, data, color=colors, width=0.65, edgecolor="none",
                      zorder=3)
        ax.set_xticks(x_pos)
        ax.set_xticklabels(labels, fontsize=7.5, color="#9898a6", rotation=30, ha="right")
        ax.tick_params(axis="y", colors="#6b6b7b", labelsize=8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["bottom"].set_color("#333")
        ax.spines["left"].set_color("#333")
        ax.grid(axis="y", alpha=0.1, color="white", zorder=0)
        # Value labels on bars
        for bar, val in zip(bars, data):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(data) * 0.02,
                    f'{val:g}', ha="center", fontsize=7, color="#9898a6")

    if title:
        ax.set_title(title, fontsize=10, fontweight="bold", color="white", pad=12)

    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_report_pdf(
    report_data: dict,
    sheet_name: str,
    record_count: int,
    report_type: str = "full",
    requirement: str = None,
) -> bytes:
    """
    Generate a styled PDF from report JSON data, including rendered chart images.
    Returns PDF content as bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    styles.add(ParagraphStyle(
        'ReportTitle', parent=styles['Title'],
        fontSize=22, textColor=PRIMARY, spaceAfter=4,
        alignment=TA_CENTER, fontName='Helvetica-Bold',
    ))
    styles.add(ParagraphStyle(
        'ReportSubtitle', parent=styles['Normal'],
        fontSize=11, textColor=TEXT_GRAY, spaceAfter=16, alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        'SectionTitle', parent=styles['Heading2'],
        fontSize=14, textColor=PRIMARY, spaceBefore=18, spaceAfter=8,
        fontName='Helvetica-Bold',
    ))
    styles.add(ParagraphStyle(
        'BodyText2', parent=styles['Normal'],
        fontSize=10, textColor=TEXT_DARK, spaceAfter=6, leading=14,
    ))
    styles.add(ParagraphStyle(
        'SmallGray', parent=styles['Normal'],
        fontSize=8, textColor=TEXT_LIGHT,
    ))
    styles.add(ParagraphStyle(
        'ChartInsight', parent=styles['Normal'],
        fontSize=9, textColor=TEXT_GRAY, spaceAfter=4, leading=13,
        leftIndent=8, borderPadding=4,
    ))

    elements = []

    # --- Header ---
    report_label = "Custom Report" if report_type == "custom" else "Analytics Report"
    elements.append(Paragraph(f"📊 {report_label}", styles['ReportTitle']))
    elements.append(Paragraph(
        f"Sheet: {sheet_name} &nbsp;|&nbsp; {record_count} records &nbsp;|&nbsp; "
        f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}",
        styles['ReportSubtitle']
    ))
    elements.append(HRFlowable(width="100%", thickness=1, color=BORDER_LIGHT, spaceAfter=12))

    # --- Custom requirement ---
    if requirement:
        elements.append(Paragraph("📋 Report Requirement", styles['SectionTitle']))
        elements.append(Paragraph(requirement, styles['BodyText2']))
        elements.append(Spacer(1, 8))

    # --- Executive Summary ---
    summary = report_data.get("executive_summary", "")
    if summary:
        elements.append(Paragraph("📝 Executive Summary", styles['SectionTitle']))
        elements.append(Paragraph(summary, styles['BodyText2']))

    # --- Key Metrics ---
    metrics = report_data.get("key_metrics", [])
    if metrics:
        elements.append(Paragraph("📈 Key Metrics", styles['SectionTitle']))
        metric_data = [["Metric", "Value", "Trend", "Description"]]
        for m in metrics:
            trend_display = "↑" if m.get("trend") == "up" else ("↓" if m.get("trend") == "down" else "—")
            metric_data.append([
                str(m.get("label", "")),
                str(m.get("value", "")),
                trend_display,
                str(m.get("description", "")),
            ])

        metric_table = Table(metric_data, colWidths=[100, 70, 40, None])
        metric_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), PRIMARY),
            ('TEXTCOLOR', (0, 0), (-1, 0), HexColor("#ffffff")),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor("#f8f9fa"), HexColor("#ffffff")]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(metric_table)
        elements.append(Spacer(1, 8))

    # --- Charts (rendered as images) ---
    charts = report_data.get("charts", [])
    if charts:
        elements.append(Paragraph("📊 Charts & Visualizations", styles['SectionTitle']))
        available_width = A4[0] - 40 * mm  # page width minus margins
        chart_width_inch = available_width / (72)  # convert points to inches

        for i, ch in enumerate(charts):
            try:
                chart_buf = _render_chart_image(ch, width_inch=chart_width_inch, height_inch=3.0)
                if chart_buf:
                    # Create a KeepTogether block with title + chart + insight
                    chart_elements = []

                    title = ch.get("title", f"Chart {i + 1}")
                    chart_elements.append(Paragraph(
                        f"<b>{title}</b>",
                        styles['BodyText2']
                    ))

                    desc = ch.get("description", "")
                    if desc:
                        chart_elements.append(Paragraph(desc, styles['ChartInsight']))

                    # Add chart image
                    img = RLImage(chart_buf, width=available_width, height=3.0 * 72)
                    chart_elements.append(img)

                    insight = ch.get("insight", "")
                    if insight:
                        chart_elements.append(Paragraph(
                            f"💡 <i>{insight}</i>",
                            styles['ChartInsight']
                        ))

                    chart_elements.append(Spacer(1, 12))
                    elements.append(KeepTogether(chart_elements))
                else:
                    # Fallback: text-only chart description
                    elements.append(Paragraph(
                        f"<b>{ch.get('title', f'Chart {i+1}')}</b>: {ch.get('description', '')}",
                        styles['BodyText2']
                    ))
            except Exception as e:
                logger.warning(f"Failed to render chart {i}: {e}")
                elements.append(Paragraph(
                    f"<b>{ch.get('title', f'Chart {i+1}')}</b>: {ch.get('description', '')}",
                    styles['BodyText2']
                ))

    # --- Key Findings ---
    findings = report_data.get("top_findings", [])
    if findings:
        elements.append(Paragraph("🔍 Key Findings", styles['SectionTitle']))
        for f in findings:
            icon = f.get("icon", "🔍")
            title = f.get("title", "")
            detail = f.get("detail", "")
            elements.append(Paragraph(
                f"<b>{icon} {title}</b><br/>{detail}",
                styles['BodyText2']
            ))

    # --- Data Quality ---
    quality = report_data.get("data_quality", {})
    if quality:
        elements.append(Paragraph("🛡️ Data Quality", styles['SectionTitle']))
        pct = quality.get("completeness_pct", "N/A")
        elements.append(Paragraph(f"<b>Data Completeness:</b> {pct}%", styles['BodyText2']))

        issues = quality.get("issues", [])
        if issues:
            elements.append(Paragraph("<b>Issues:</b>", styles['BodyText2']))
            for issue in issues:
                elements.append(Paragraph(f"  • {issue}", styles['BodyText2']))

        suggestions = quality.get("suggestions", [])
        if suggestions:
            elements.append(Paragraph("<b>Suggestions:</b>", styles['BodyText2']))
            for s in suggestions:
                elements.append(Paragraph(f"  • {s}", styles['BodyText2']))

    # --- Recommendations ---
    recs = report_data.get("recommendations", [])
    if recs:
        elements.append(Paragraph("🎯 Recommendations", styles['SectionTitle']))
        rec_data = [["Priority", "Action", "Rationale"]]
        for r in recs:
            rec_data.append([
                str(r.get("priority", "medium")).upper(),
                str(r.get("action", "")),
                str(r.get("rationale", "")),
            ])

        rec_table = Table(rec_data, colWidths=[60, None, None])
        rec_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), PRIMARY),
            ('TEXTCOLOR', (0, 0), (-1, 0), HexColor("#ffffff")),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor("#f8f9fa"), HexColor("#ffffff")]),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(rec_table)

    # --- Footer ---
    elements.append(Spacer(1, 20))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_LIGHT, spaceAfter=8))
    elements.append(Paragraph(
        f"Generated by AI Sheet Intelligence &nbsp;|&nbsp; {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        styles['SmallGray']
    ))

    # Build PDF
    doc.build(elements)
    return buffer.getvalue()
