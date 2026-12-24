"""Resume PDF upload, PyMuPDF parsing, score breakdown, and skill sync routes."""

from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

from database.db import execute, query_all, query_one
from routes.decorators import login_required
from services.resume_parser import analyze_resume_text, extract_text_from_pdf, is_valid_pdf_file

resume_bp = Blueprint("resume", __name__)


def _allowed_extension(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"]


@resume_bp.route("/student/resume", methods=["GET", "POST"])
@login_required
def upload_resume():
    user_id = session["user_id"]
    profile = query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
    analysis = session.get("last_resume_analysis")

    if request.method == "POST":
        file = request.files.get("resume")
        if not file or file.filename == "":
            flash("Please choose a PDF file to upload.", "warning")
            return redirect(url_for("resume.upload_resume"))

        if not _allowed_extension(file.filename):
            flash("Only PDF files (.pdf) are allowed.", "danger")
            return redirect(url_for("resume.upload_resume"))

        original_name = secure_filename(file.filename)
        stored_name = f"{uuid4().hex}.pdf"
        save_path = Path(current_app.config["UPLOAD_FOLDER"]) / stored_name
        file.save(save_path)

        if not is_valid_pdf_file(save_path):
            save_path.unlink(missing_ok=True)
            flash("The uploaded file is not a valid PDF document.", "danger")
            return redirect(url_for("resume.upload_resume"))

        try:
            text = extract_text_from_pdf(save_path)
        except Exception as exc:
            save_path.unlink(missing_ok=True)
            flash(f"Could not read PDF text: {exc}", "danger")
            return redirect(url_for("resume.upload_resume"))

        if not text.strip():
            save_path.unlink(missing_ok=True)
            flash("No readable text found. Scanned image PDFs are not supported yet.", "warning")
            return redirect(url_for("resume.upload_resume"))

        catalog = query_all("SELECT skill_id AS id, skill_name AS name, category FROM skills ORDER BY skill_name")
        analysis = analyze_resume_text(text, catalog)

        if profile and profile.get("resume_filename"):
            old_path = Path(current_app.config["UPLOAD_FOLDER"]) / profile["resume_filename"]
            if old_path.exists() and old_path != save_path:
                old_path.unlink(missing_ok=True)

        if profile:
            execute(
                """
                UPDATE student_profiles
                SET resume_filename=%s, resume_original_name=%s,
                    resume_score=%s, resume_updated_at=NOW()
                WHERE user_id=%s
                """,
                (stored_name, original_name, analysis["score"], user_id),
            )
        else:
            execute(
                """
                INSERT INTO student_profiles
                    (user_id, resume_filename, resume_original_name, resume_score, resume_updated_at)
                VALUES (%s, %s, %s, %s, NOW())
                """,
                (user_id, stored_name, original_name, analysis["score"]),
            )

        session["last_resume_analysis"] = analysis
        flash(
            f"Resume analyzed! Score: {analysis['score']}/100 with {len(analysis['matched_skills'])} skills detected.",
            "success",
        )
        return redirect(url_for("resume.upload_resume"))

    existing_skill_ids = {
        row["skill_id"]
        for row in query_all("SELECT skill_id FROM student_skills WHERE user_id = %s", (user_id,))
    }
    return render_template(
        "student/resume_upload.html",
        profile=profile,
        analysis=analysis,
        existing_skill_ids=existing_skill_ids,
    )


@resume_bp.route("/student/resume/apply-skills", methods=["POST"])
@login_required
def apply_extracted_skills():
    user_id = session["user_id"]
    selected_ids = request.form.getlist("skill_ids")
    proficiency = request.form.get("default_proficiency", "intermediate")
    if proficiency not in {"beginner", "intermediate", "advanced"}:
        proficiency = "intermediate"

    added = 0
    for sid_str in selected_ids:
        if not sid_str.isdigit():
            continue
        sid = int(sid_str)
        exists = query_one("SELECT skill_id FROM skills WHERE skill_id = %s", (sid,))
        if not exists:
            continue
        execute(
            """
            INSERT INTO student_skills (user_id, skill_id, proficiency_level, source)
            VALUES (%s, %s, %s, 'resume')
            ON DUPLICATE KEY UPDATE source = IF(source='manual', source, 'resume')
            """,
            (user_id, sid, proficiency),
        )
        added += 1

    if added:
        flash(f"Synced {added} confirmed skill(s) to your profile.", "success")
    else:
        flash("No skills were selected to add.", "info")
    return redirect(url_for("resume.upload_resume"))
