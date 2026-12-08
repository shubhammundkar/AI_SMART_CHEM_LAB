"""
Report Generator Service for AI Smart Chem Lab.
Generates publication-quality PDF reports using ReportLab and tabular CSV exports
for experiments, equipment telemetry, safety alerts, and ML model evaluations.
"""

from datetime import datetime
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from backend.database.models import Experiment, Equipment, SafetyAlert, Report
from backend.utils.helpers import generate_report_id

REPORTS_DIR = Path(__file__).resolve().parent.parent.parent / "reports" / "generated"


class ReportGenerator:
    def __init__(self):
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    def generate_experiment_report(self, experiment_id: str, db: Session, format: str = "pdf") -> Dict[str, Any]:
        """Generate a structured experiment report."""
        exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found.")

        report_id = generate_report_id()
        title = f"Experiment Report: {exp.title} ({exp.id})"
        summary = (
            f"Laboratory experiment report for {exp.reaction_category} executed on {exp.equipment_id}. "
            f"Predicted outcome: {exp.predicted_outcome} ({exp.prediction_confidence*100 if exp.prediction_confidence else 0:.1f}% confidence). "
            f"Status: {exp.status}."
        )

        data = exp.to_dict()

        if format.lower() == "pdf":
            file_path = self._generate_pdf_report(report_id, title, summary, [
                ("Experiment ID", exp.id),
                ("Title", exp.title),
                ("Reaction Category", exp.reaction_category),
                ("Equipment Station", exp.equipment_id),
                ("Temperature Setpoint", f"{exp.temperature_setpoint_degC} °C"),
                ("Planned Duration", f"{exp.reaction_duration_s} s"),
                ("Status", exp.status),
                ("AI Predicted Outcome", str(exp.predicted_outcome)),
                ("Prediction Confidence", f"{exp.prediction_confidence*100 if exp.prediction_confidence else 0:.1f}%"),
                ("Created At", str(exp.created_at))
            ])
        else:
            file_path = self._generate_csv_report(report_id, [data])

        # Save record in reports table
        report_rec = Report(
            id=report_id,
            title=title,
            report_type="experiment",
            generated_at=datetime.utcnow(),
            status="Generated",
            summary=summary,
            data=data,
            file_path=str(file_path)
        )
        db.add(report_rec)
        db.commit()

        return report_rec.to_dict()

    def generate_equipment_report(self, equipment_id: str, db: Session, format: str = "pdf") -> Dict[str, Any]:
        """Generate equipment maintenance and health condition report."""
        eq = db.query(Equipment).filter(Equipment.equipment_id == equipment_id).first()
        if not eq:
            raise ValueError(f"Equipment {equipment_id} not found.")

        report_id = generate_report_id()
        title = f"Equipment Health & Maintenance Audit: {eq.name} ({eq.equipment_id})"
        summary = (
            f"Diagnostics audit for {eq.equipment_type}. Health Score: {eq.health_score}/100. "
            f"Condition: {eq.condition_label}. Cumulative Runtime: {eq.runtime_hours:.1f} hours across {eq.run_count} runs."
        )

        data = eq.to_dict()

        if format.lower() == "pdf":
            file_path = self._generate_pdf_report(report_id, title, summary, [
                ("Equipment ID", eq.equipment_id),
                ("Name", eq.name),
                ("Type", eq.equipment_type),
                ("Operational Status", eq.status),
                ("Health Score", f"{eq.health_score}/100"),
                ("Condition Assessment", eq.condition_label),
                ("7-Day Maintenance Due", "YES" if eq.maintenance_due else "NO"),
                ("Cumulative Runtime", f"{eq.runtime_hours:.2f} hrs"),
                ("Total Processing Cycles", str(eq.run_count)),
                ("Last Serviced", str(eq.last_maintenance_at or "N/A"))
            ])
        else:
            file_path = self._generate_csv_report(report_id, [data])

        report_rec = Report(
            id=report_id,
            title=title,
            report_type="equipment",
            generated_at=datetime.utcnow(),
            status="Generated",
            summary=summary,
            data=data,
            file_path=str(file_path)
        )
        db.add(report_rec)
        db.commit()

        return report_rec.to_dict()

    def generate_safety_report(self, db: Session, format: str = "pdf") -> Dict[str, Any]:
        """Generate comprehensive laboratory safety and alert history report."""
        alerts = db.query(SafetyAlert).order_by(SafetyAlert.created_at.desc()).limit(50).all()
        report_id = generate_report_id()
        title = f"Laboratory Safety & Threshold Compliance Report ({report_id})"
        active_count = sum(1 for a in alerts if a.status == "Active")
        summary = f"Summary of {len(alerts)} safety alerts across laboratory zones. Currently active alerts: {active_count}."

        data_list = [a.to_dict() for a in alerts]

        if format.lower() == "pdf":
            table_rows = [("Alert ID", "Equipment", "Category", "Severity", "Status", "Time")]
            for a in alerts[:15]:
                alert_time = a.created_at.strftime("%H:%M") if a.created_at else ""
                table_rows.append((a.id, a.equipment_id, a.category, a.severity, a.status, alert_time))

            file_path = self._generate_pdf_table_report(report_id, title, summary, table_rows)
        else:
            file_path = self._generate_csv_report(report_id, data_list)

        report_rec = Report(
            id=report_id,
            title=title,
            report_type="safety",
            generated_at=datetime.utcnow(),
            status="Generated",
            summary=summary,
            data={"total_alerts": len(alerts), "active_alerts": active_count},
            file_path=str(file_path)
        )
        db.add(report_rec)
        db.commit()

        return report_rec.to_dict()

    def _generate_pdf_report(self, report_id: str, title: str, summary: str, fields: List[tuple]) -> Path:
        """Render a clean ReportLab PDF document."""
        from reportlab.lib.pagesizes import letter
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

        pdf_path = REPORTS_DIR / f"{report_id}.pdf"
        doc = SimpleDocTemplate(str(pdf_path), pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle("TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#1e3a8a"), spaceAfter=10)
        subtitle_style = ParagraphStyle("SubStyle", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#4b5563"), spaceAfter=15)
        body_style = ParagraphStyle("BodyStyle", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=12)

        story = [
            Paragraph("AI SMART CHEMISTRY LABORATORY - DIGITAL TWIN", subtitle_style),
            Paragraph(title, title_style),
            Paragraph(f"<b>Generated At:</b> {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} | <b>Provenance:</b> Synthetic Simulation Platform", subtitle_style),
            Spacer(1, 10),
            Paragraph(f"<b>Executive Summary:</b> {summary}", body_style),
            Spacer(1, 12)
        ]

        # Table data
        t_data = [[Paragraph(f"<b>{k}</b>", body_style), Paragraph(str(v), body_style)] for k, v in fields]
        table = Table(t_data, colWidths=[200, 340])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
        ]))

        story.append(table)
        story.append(Spacer(1, 20))
        story.append(Paragraph("<i>Disclaimer: All measurements reflect synthetic simulation parameters designed for educational and demonstration purposes.</i>", subtitle_style))

        doc.build(story)
        return pdf_path

    def _generate_pdf_table_report(self, report_id: str, title: str, summary: str, rows: List[tuple]) -> Path:
        """Render multi-row table PDF report."""
        from reportlab.lib.pagesizes import letter
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

        pdf_path = REPORTS_DIR / f"{report_id}.pdf"
        doc = SimpleDocTemplate(str(pdf_path), pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle("TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#1e3a8a"), spaceAfter=10)
        subtitle_style = ParagraphStyle("SubStyle", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#4b5563"), spaceAfter=15)
        body_style = ParagraphStyle("BodyStyle", parent=styles["Normal"], fontSize=9, leading=12)

        story = [
            Paragraph("AI SMART CHEMISTRY LABORATORY - SAFETY AUDIT", subtitle_style),
            Paragraph(title, title_style),
            Spacer(1, 10),
            Paragraph(f"<b>Executive Summary:</b> {summary}", body_style),
            Spacer(1, 12)
        ]

        t_data = []
        for i, row in enumerate(rows):
            if i == 0:
                t_data.append([Paragraph(f"<b>{c}</b>", body_style) for c in row])
            else:
                t_data.append([Paragraph(str(c), body_style) for c in row])

        table = Table(t_data, colWidths=[90, 80, 140, 80, 80, 70])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
        ]))

        story.append(table)
        doc.build(story)
        return pdf_path

    def _generate_csv_report(self, report_id: str, records: List[Dict[str, Any]]) -> Path:
        """Export records to CSV."""
        csv_path = REPORTS_DIR / f"{report_id}.csv"
        df = pd.DataFrame(records)
        df.to_csv(csv_path, index=False)
        return csv_path


report_generator = ReportGenerator()
