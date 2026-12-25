"""Student dashboard, profile management, and AJAX skill editor routes."""

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from database.db import execute, query_all, query_one
from routes.decorators import login_required

student_bp = Blueprint("student", __name__)

DOMAINS = [
    # IT & Computer Science
    "Data & Analytics",
    "Software Development",
    "Web Development",
    "AI & Machine Learning",
    "Database & Backend",
    "Testing & QA",
    "Cloud & DevOps",
    "Cybersecurity",
    "Design & Product",
    # Core Engineering
    "Mechanical Engineering",
    "Civil Engineering",
    "Electrical Engineering",
    "Electronics & Communication",
    "Chemical Engineering",
    # Business, Healthcare, Law, Creative & Education
    "Finance & Accounting",
    "Marketing & Sales",
    "Human Resources & Management",
    "Healthcare & Pharma",
    "Law & Legal",
    "Media & Creative",
    "Architecture & Design",
    "Education & Training",
]


@student_bp.route("/student/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    profile = query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
    student_skills = query_all(
        """
        SELECT s.skill_id AS id, s.skill_name AS name, s.category,
               ss.proficiency_level AS proficiency, ss.source
        FROM student_skills ss
        JOIN skills s ON s.skill_id = ss.skill_id
        WHERE ss.user_id = %s
        ORDER BY s.category, s.skill_name
        """,
        (user_id,),
    )

    latest_time = query_one(
        "SELECT MAX(recommended_at) AS latest FROM recommendations WHERE user_id = %s",
        (user_id,),
    )
    top_recs = []
    if latest_time and latest_time["latest"]:
        top_recs = query_all(
            """
            SELECT r.recommendation_id, r.career_id, r.match_score AS combined_score,
                   r.ml_confidence, r.similarity_score, r.skill_coverage,
                   c.career_name AS title, c.category, c.demand_level, c.avg_salary_lpa
            FROM recommendations r
            JOIN career_roles c ON c.career_id = r.career_id
            WHERE r.user_id = %s AND r.recommended_at = %s
            ORDER BY r.match_score DESC
            LIMIT 5
            """,
            (user_id, latest_time["latest"]),
        )

    prog_stats = query_one(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(AVG(percent_complete), 0) AS avg_pct,
            SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed
        FROM learning_progress
        WHERE user_id = %s
        """,
        (user_id,),
    )

    cat_counts = {}
    for sk in student_skills:
        label = (sk["category"] or "tool").replace("_", " ").title()
        cat_counts[label] = cat_counts.get(label, 0) + 1

    chart_data = {
        "rec_labels": [r["title"] for r in top_recs],
        "rec_scores": [float(r["combined_score"]) for r in top_recs],
        "cat_labels": list(cat_counts.keys()),
        "cat_counts": list(cat_counts.values()),
    }

    top_match = float(top_recs[0]["combined_score"]) if top_recs else 0.0
    readiness = float(top_recs[0]["skill_coverage"]) if top_recs else 0.0
    resume_score = int(profile["resume_score"]) if profile and profile.get("resume_score") else 0
    roadmap_pct = round(float(prog_stats["avg_pct"]), 1) if prog_stats else 0.0

    checklist = {
        "profile_done": bool(profile and profile.get("preferred_domain") and profile.get("interests")),
        "skills_done": len(student_skills) >= 3,
        "resume_done": bool(profile and profile.get("resume_filename")),
        "recs_done": len(top_recs) > 0,
        "roadmap_done": bool(prog_stats and prog_stats["total"] > 0),
    }

    return render_template(
        "student/dashboard.html",
        profile=profile,
        student_skills=student_skills,
        top_recs=top_recs,
        kpis={
            "top_match": round(top_match, 1),
            "readiness": round(readiness, 1),
            "resume_score": resume_score,
            "roadmap_pct": roadmap_pct,
            "skills_count": len(student_skills),
        },
        checklist=checklist,
        chart_data=chart_data,
    )


@student_bp.route("/student/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = session["user_id"]

    if request.method == "POST":
        education = request.form.get("degree", "BCA").strip()
        branch = request.form.get("branch", "Computer Applications").strip()
        grad_year_raw = request.form.get("graduation_year", "").strip()
        cgpa_raw = request.form.get("cgpa", "").strip()
        interests = request.form.get("interests", "").strip()
        experience_level = request.form.get("experience_level", "fresher")
        preferred_domain = request.form.get("preferred_domain", "").strip()
        bio = request.form.get("bio", "").strip()

        grad_year = int(grad_year_raw) if grad_year_raw.isdigit() else None
        try:
            cgpa = round(float(cgpa_raw), 2) if cgpa_raw else None
            if cgpa is not None and not (0.0 <= cgpa <= 10.0):
                raise ValueError("CGPA out of range")
        except ValueError:
            flash("CGPA must be a number between 0 and 10.", "danger")
            return redirect(url_for("student.profile"))

        if experience_level not in {"fresher", "internship", "junior"}:
            experience_level = "fresher"

        existing = query_one("SELECT profile_id FROM student_profiles WHERE user_id = %s", (user_id,))
        if existing:
            execute(
                """
                UPDATE student_profiles
                SET education=%s, branch=%s, graduation_year=%s, cgpa=%s, interests=%s,
                    experience_level=%s, preferred_domain=%s, bio=%s
                WHERE user_id=%s
                """,
                (education, branch, grad_year, cgpa, interests, experience_level, preferred_domain, bio, user_id),
            )
        else:
            execute(
                """
                INSERT INTO student_profiles
                    (user_id, education, branch, graduation_year, cgpa, interests, experience_level, preferred_domain, bio)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, education, branch, grad_year, cgpa, interests, experience_level, preferred_domain, bio),
            )

        flash("Profile updated successfully.", "success")
        return redirect(url_for("student.profile"))

    profile_row = query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
    all_skills = query_all("SELECT skill_id AS id, skill_name AS name, category FROM skills ORDER BY category, skill_name")
    my_skills = query_all(
        """
        SELECT s.skill_id AS id, s.skill_name AS name, s.category,
               ss.proficiency_level AS proficiency, ss.source
        FROM student_skills ss
        JOIN skills s ON s.skill_id = ss.skill_id
        WHERE ss.user_id = %s
        ORDER BY s.skill_name
        """,
        (user_id,),
    )
    return render_template(
        "student/profile.html",
        profile=profile_row,
        all_skills=all_skills,
        my_skills=my_skills,
        domains=DOMAINS,
    )


@student_bp.route("/api/student/skills", methods=["POST"])
@login_required
def add_or_update_skill():
    user_id = session["user_id"]
    payload = request.get_json(silent=True) or {}
    skill_id = payload.get("skill_id")
    proficiency = payload.get("proficiency", "beginner")

    if proficiency not in {"beginner", "intermediate", "advanced"}:
        return jsonify({"error": "Invalid proficiency level."}), 400

    try:
        skill_id = int(skill_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid skill_id."}), 400

    skill = query_one(
        "SELECT skill_id AS id, skill_name AS name, category FROM skills WHERE skill_id = %s",
        (skill_id,),
    )
    if not skill:
        return jsonify({"error": "Skill not found."}), 404

    execute(
        """
        INSERT INTO student_skills (user_id, skill_id, proficiency_level, source)
        VALUES (%s, %s, %s, 'manual')
        ON DUPLICATE KEY UPDATE proficiency_level = VALUES(proficiency_level)
        """,
        (user_id, skill_id, proficiency),
    )
    return jsonify({"ok": True, "skill": {**skill, "proficiency": proficiency, "source": "manual"}})


@student_bp.route("/api/student/skills/<int:skill_id>", methods=["DELETE"])
@login_required
def delete_skill(skill_id):
    user_id = session["user_id"]
    execute(
        "DELETE FROM student_skills WHERE user_id = %s AND skill_id = %s",
        (user_id, skill_id),
    )
    return jsonify({"ok": True})
