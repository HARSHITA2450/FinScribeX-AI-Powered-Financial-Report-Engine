"""Generate a downloadable PowerPoint financial report."""
from __future__ import annotations
from io import BytesIO
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.chart.data import CategoryChartData


def generate_financial_pptx(report: dict) -> bytes:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    def add_title(slide, title, subtitle=None):
        box = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.65))
        p = box.text_frame.paragraphs[0]
        p.text = title
        p.font.size = Pt(27)
        p.font.bold = True
        if subtitle:
            sub = slide.shapes.add_textbox(Inches(0.65), Inches(1.05), Inches(12), Inches(0.35))
            sp = sub.text_frame.paragraphs[0]
            sp.text = subtitle
            sp.font.size = Pt(11)

    # Cover
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "FinScribeX", "AI-Powered Financial Report | {} | {}".format(report["region"], report["period"]))
    cover = slide.shapes.add_textbox(Inches(0.8), Inches(2.25), Inches(11.7), Inches(2.0))
    tf = cover.text_frame
    tf.text = "Automated financial performance and budget variance analysis"
    tf.paragraphs[0].font.size = Pt(24)
    tf.paragraphs[0].font.bold = True
    p = tf.add_paragraph()
    p.text = "Generated on " + datetime.now().strftime("%d %B %Y, %H:%M")
    p.font.size = Pt(12)

    # Executive summary
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "Executive Summary", "Narrative generated from the uploaded financial dataset")
    box = slide.shapes.add_textbox(Inches(0.75), Inches(1.65), Inches(11.8), Inches(4.9))
    box.text_frame.word_wrap = True
    box.text_frame.text = report["narrative"]
    for para in box.text_frame.paragraphs:
        para.font.size = Pt(17)

    # KPI slide
    a = report["analysis"]
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "Financial Highlights", "Deterministic calculations performed using Pandas")
    kpis = [
        ("Actual", a["total_actual"]), ("Budget", a["total_budget"]),
        ("Variance", a["total_variance"]), ("EBITDA", a["ebitda"]),
    ]
    for i, (label, value) in enumerate(kpis):
        x = 0.8 + (i % 2) * 6.0
        y = 1.8 + (i // 2) * 2.0
        shape = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(5.3), Inches(1.35))
        shape.text_frame.text = f"{label}\n{'N/A' if value is None else f'{value:,.2f}'} {a['currency']}"
        for para in shape.text_frame.paragraphs:
            para.font.size = Pt(20 if para == shape.text_frame.paragraphs[0] else 18)
            para.font.bold = True

    # Variance chart
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "Actual vs Budget", "Category-level comparison")
    chart_data = CategoryChartData()
    chart_data.categories = [r["category"] for r in a["table"]]
    chart_data.add_series("Actual", [r["actual"] for r in a["table"]])
    chart_data.add_series("Budget", [r["budget"] for r in a["table"]])
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.8), Inches(1.55), Inches(11.7), Inches(5.2), chart_data
    ).chart
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.has_title = False

    # Detail table
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "Variance Details", "Amounts in " + a["currency"])
    rows = len(a["table"]) + 1
    table = slide.shapes.add_table(rows, 5, Inches(0.65), Inches(1.65), Inches(12), Inches(min(4.8, 0.42 * rows))).table
    headers = ["Category", "Actual", "Budget", "Variance", "Variance %"]
    for j, h in enumerate(headers):
        table.cell(0, j).text = h
    for i, row in enumerate(a["table"], start=1):
        values = [row["category"], f'{row["actual"]:,.2f}', f'{row["budget"]:,.2f}', f'{row["variance"]:,.2f}', "N/A" if row["variance_pct"] is None else f'{row["variance_pct"]:.2f}%']
        for j, value in enumerate(values):
            table.cell(i, j).text = value
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.size = Pt(11)

    # Audit note
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "Verification & Audit", "Compliance Review Agent")
    review = report["review"]
    box = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), Inches(11.5), Inches(4.8))
    box.text_frame.text = f"Verification status: {review['status']}\n\n{review['message']}\n\n"
    for name, passed in review["checks"].items():
        p = box.text_frame.add_paragraph()
        p.text = f"{'PASS' if passed else 'CHECK'} — {name.replace('_', ' ')}"
        p.font.size = Pt(16)

    output = BytesIO()
    prs.save(output)
    return output.getvalue()
