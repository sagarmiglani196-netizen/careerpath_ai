"""Learning roadmap and progress tracker routes (uses learning_progress table)."""

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from database.db import execute, query_all, query_one
from routes.decorators import login_required

roadmap_bp = Blueprint("roadmap", __name__)


@roadmap_bp.route("/student/roadmap")
@roadmap_bp.route("/student/roadmap/<int:career_id>")
@login_required
def view_roadmap(career_id=None):
    user_id = session["user_id"]

    if career_id is None:
        top = query_one(
            """
            SELECT career_id FROM recommendations
            WHERE user_id = %s
            ORDER BY recommended_at DESC, match_score DESC
            LIMIT 1
            """,
            (user_id,),
        )
        if top:
            career_id = top["career_id"]
        else:
            first_career = query_one("SELECT career_id FROM career_roles WHERE is_active = 1 ORDER BY career_name LIMIT 1")
            if not first_career:
                flash("No career roles available yet.", "warning")
                return redirect(url_for("student.dashboard"))
            career_id = first_career["career_id"]

    career = query_one(
        "SELECT career_id AS id, career_name AS title, category, description FROM career_roles WHERE career_id = %s",
        (career_id,),
    )
    if not career:
        flash("Career role not found.", "danger")
        return redirect(url_for("career.view_recommendations"))

    all_careers = query_all("SELECT career_id AS id, career_name AS title FROM career_roles WHERE is_active = 1 ORDER BY career_name")

    skills = query_all(
        """
        SELECT s.skill_id, s.skill_name AS name, s.category, cs.required_level, cs.importance, cs.weight,
               ss.proficiency_level AS student_proficiency,
               p.status, p.percent_complete, p.notes, p.resource_id
        FROM career_skills cs
        JOIN skills s ON s.skill_id = cs.skill_id
        LEFT JOIN student_skills ss ON ss.skill_id = s.skill_id AND ss.user_id = %s
        LEFT JOIN learning_progress p ON p.skill_id = s.skill_id AND p.user_id = %s
        WHERE cs.career_id = %s
        ORDER BY FIELD(cs.importance, 'core', 'recommended', 'optional'), cs.weight DESC, s.skill_name
        """,
        (user_id, user_id, career_id),
    )

    skill_ids = [sk["skill_id"] for sk in skills]
    resources_by_skill = {}
    if skill_ids:
        placeholders = ",".join(["%s"] * len(skill_ids))
        rows = query_all(
            f"""
            SELECT resource_id AS id, skill_id, title, resource_url AS url,
                   provider, resource_type, difficulty, is_free
            FROM learning_resources
            WHERE skill_id IN ({placeholders})
            ORDER BY is_free DESC, title
            """,
            tuple(skill_ids),
        )
        for r in rows:
            resources_by_skill.setdefault(r["skill_id"], []).append(r)

    for sk in skills:
        sk["resources"] = resources_by_skill.get(sk["skill_id"], [])
        raw_status = (sk["status"] or "").lower().replace(" ", "_")
        if raw_status not in {"not_started", "in_progress", "completed"}:
            raw_status = "completed" if (sk["student_proficiency"] or "").lower() == "advanced" else "not_started"
        sk["status"] = raw_status
        sk["percent_complete"] = int(sk["percent_complete"] or 0)
        sk["notes"] = sk["notes"] or ""

    avg_pct = round(sum(sk["percent_complete"] for sk in skills) / len(skills), 1) if skills else 0.0
    completed_count = sum(1 for sk in skills if sk["status"] == "completed")

    return render_template(
        "student/roadmap.html",
        career=career,
        all_careers=all_careers,
        skills=skills,
        avg_pct=avg_pct,
        completed_count=completed_count,
    )


@roadmap_bp.route("/api/progress/update", methods=["POST"])
@login_required
def update_progress():
    user_id = session["user_id"]
    payload = request.get_json(silent=True) or {}

    try:
        skill_id = int(payload.get("skill_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid skill_id"}), 400

    status = payload.get("status", "not_started")
    if status not in {"not_started", "in_progress", "completed"}:
        return jsonify({"error": "Invalid status"}), 400

    try:
        percent = max(0, min(100, int(payload.get("percent_complete", 0))))
    except (TypeError, ValueError):
        percent = 0

    if status == "completed":
        percent = 100
    elif status == "not_started" and percent == 100:
        percent = 0

    notes = str(payload.get("notes", "")).strip()[:500]
    resource_id = payload.get("resource_id")
    if resource_id in ("", None):
        resource_id = None
    else:
        try:
            resource_id = int(resource_id)
        except (TypeError, ValueError):
            resource_id = None

    existing = query_one(
        "SELECT progress_id FROM learning_progress WHERE user_id = %s AND skill_id = %s",
        (user_id, skill_id),
    )
    if existing:
        execute(
            """
            UPDATE learning_progress
            SET resource_id=%s, status=%s, percent_complete=%s, notes=%s
            WHERE progress_id=%s
            """,
            (resource_id, status, percent, notes, existing["progress_id"]),
        )
    else:
        execute(
            """
            INSERT INTO learning_progress (user_id, skill_id, resource_id, status, percent_complete, notes)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (user_id, skill_id, resource_id, status, percent, notes),
        )
    return jsonify({"ok": True, "status": status, "percent_complete": percent})
