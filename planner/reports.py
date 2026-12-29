"""PDF and CSV operational reports matching exact backend & database calculations."""
import csv
import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_operations_csv(records) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "date", "menu_item", "category", "expected_attendance", "actual_attendance",
        "prepared_meals", "consumed_meals", "leftover_meals", "discarded_meals",
        "cost_per_meal", "leftover_cost", "discarded_cost", "leftover_pct", "discarded_pct",
    ])
    for r in records:
        writer.writerow([
            r.record_date.isoformat(), r.menu_item.name, r.menu_item.category.name,
            r.expected_attendance, r.actual_attendance,
            r.prepared_meals, r.consumed_meals, r.leftover_meals, r.discarded_meals,
            r.cost_per_meal, r.leftover_cost, r.discarded_cost, r.leftover_pct, r.discarded_pct,
        ])
    return buf.getvalue().encode("utf-8")


def build_operations_pdf(summary: dict, records) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title="FoodWise Operational & Waste Report")
    styles = getSampleStyleSheet()
    story = [
        Paragraph("FoodWise — Demand, Leftover & Waste Operational Report", styles["Title"]),
        Spacer(1, 6),
        Paragraph(
            "Research-Based Functional MVP (Developer: Akshay Gupta). "
            "Leftover meals (prepared - consumed) are reported separately from confirmed discarded meals.",
            styles["BodyText"],
        ),
        Spacer(1, 12),
    ]
    kpi_rows = [
        ["Metric", "Value"],
        ["Prepared Meals", str(summary["total_prepared"])],
        ["Consumed Meals", str(summary["total_consumed"])],
        ["Leftover Meals (Prepared - Consumed)", f"{summary['total_leftover']} ({summary['leftover_pct']}%)"],
        ["Confirmed Discarded Meals", f"{summary['total_discarded']} ({summary['discarded_pct']}%)"],
        ["Total Preparation Cost", f"INR {summary['total_prep_cost']:.2f}"],
        ["Estimated Leftover Cost", f"INR {summary['total_leftover_cost']:.2f}"],
        ["Confirmed Discarded Food Cost", f"INR {summary['total_discarded_cost']:.2f}"],
        ["Recorded Ingredient Purchases", f"INR {summary['purchase_expense']:.2f}"],
    ]
    t1 = Table(kpi_rows, colWidths=[250, 220])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([t1, Spacer(1, 14), Paragraph("Preparation & Leftover Records", styles["Heading2"]), Spacer(1, 6)])

    table_rows = [["Date", "Menu Item", "Prep", "Consumed", "Leftover", "Discarded", "Leftover %", "Leftover Cost"]]
    for r in records[:25]:
        table_rows.append([
            r.record_date.isoformat(),
            r.menu_item.name[:22],
            str(r.prepared_meals),
            str(r.consumed_meals),
            str(r.leftover_meals),
            str(r.discarded_meals),
            f"{r.leftover_pct}%",
            f"INR {r.leftover_cost:.2f}",
        ])
    t2 = Table(table_rows, colWidths=[65, 115, 42, 52, 50, 52, 55, 70])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t2)
    doc.build(story)
    return buf.getvalue()
