"""Downloadable PDF Career Report generator using ReportLab."""

from io import BytesIO
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_career_report_pdf(
    user_name: str,
    profile: dict | None,
    skills: list[dict],
    recommendations: list[dict],
) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title="CareerPath AI Report",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CPTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#3730A3"),
        spaceAfter=6,
    )
    sub_style = ParagraphStyle(
        "CPSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#4B5563"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "CPH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#1F2937"),
        spaceBefore=12,
        spaceAfter=6,
    )

    story = []
    story.append(Paragraph("CareerPath AI — Career Assessment Report", title_style))
    story.append(
        Paragraph(
            f"Prepared for <b>{user_name}</b> &bull; Generated on {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
            sub_style,
        )
    )

    profile = profile or {}
    summary_rows = [
        ["Education / Branch", f"{profile.get('education') or 'BCA'} — {profile.get('branch') or 'Computer Applications'}"],
        ["Preferred Domain", profile.get("preferred_domain") or "Not specified"],
        ["Experience Level", (profile.get("experience_level") or "fresher").title()],
        ["Graduation Year", str(profile.get("graduation_year") or "Not specified")],
        ["CGPA", str(profile.get("cgpa") or "Not specified")],
        ["Resume Score", f"{profile.get('resume_score') or 0} / 100"],
        ["Skills Recorded", str(len(skills))],
    ]
    t_prof = Table(summary_rows, colWidths=[5.2 * cm, 12.0 * cm])
    t_prof.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF2FF")),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#312E81")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(Paragraph("Student Profile Summary", h2_style))
    story.append(t_prof)

    skill_text = ", ".join(f"{s['name']} ({(s['proficiency'] or 'beginner').title()})" for s in skills) or "No skills added yet."
    story.append(Paragraph("Current Skills", h2_style))
    story.append(Paragraph(skill_text, styles["Normal"]))

    story.append(Paragraph("Top Career Recommendations", h2_style))
    if recommendations:
        rec_rows = [["Rank", "Career Role", "Combined", "ML Conf.", "Similarity", "Coverage"]]
        for i, rec in enumerate(recommendations[:6], start=1):
            rec_rows.append(
                [
                    str(i),
                    rec["title"],
                    f"{float(rec['combined_score']):.1f}%",
                    f"{float(rec['ml_confidence']):.1f}%",
                    f"{float(rec['similarity_score']):.1f}%",
                    f"{float(rec.get('skill_coverage', 0)):.1f}%",
                ]
            )
        t_rec = Table(rec_rows, colWidths=[1.3 * cm, 6.7 * cm, 2.3 * cm, 2.3 * cm, 2.3 * cm, 2.3 * cm])
        t_rec.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (2, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t_rec)

        top = recommendations[0]
        missing = top.get("missing_skills", [])
        missing_names = ", ".join(m["name"] if isinstance(m, dict) else str(m) for m in missing[:10])
        story.append(Paragraph(f"Priority Skill Gaps for {top['title']}", h2_style))
        story.append(Paragraph(missing_names or "Great fit! Focus on deepening existing skills.", styles["Normal"]))
    else:
        story.append(Paragraph("No recommendations generated yet. Run the recommendation engine first.", styles["Normal"]))

    story.append(Spacer(1, 18))
    story.append(
        Paragraph(
            "<i>Disclaimer: Suitability scores are generated from training patterns and skill overlap. "
            "They serve as educational career guidance and do not guarantee employment outcomes.</i>",
            ParagraphStyle("Disc", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#6B7280")),
        )
    )

    doc.build(story)
    buffer.seek(0)
    return buffer
