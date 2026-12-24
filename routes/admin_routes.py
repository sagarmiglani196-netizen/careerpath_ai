"""Admin analytics dashboard and CRUD routes adapted to the user's schema."""

import json
from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.db import execute, query_all, query_one
from routes.decorators import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    stats = {
        "students": query_one("SELECT COUNT(*) AS c FROM users WHERE role='student'")["c"],
        "resumes": query_one("SELECT COUNT(*) AS c FROM student_profiles WHERE resume_filename IS NOT NULL")["c"],
        "recommendations": query_one("SELECT COUNT(*) AS c FROM recommendations")["c"],
        "careers": query_one("SELECT COUNT(*) AS c FROM career_roles WHERE is_active=1")["c"],
        "skills": query_one("SELECT COUNT(*) AS c FROM skills")["c"],
        "resources": query_one("SELECT COUNT(*) AS c FROM learning_resources")["c"],
    }

    top_careers = query_all(
        """
        SELECT c.career_name AS title, COUNT(*) AS cnt
        FROM recommendations r
        JOIN career_roles c ON c.career_id = r.career_id
        GROUP BY c.career_id, c.career_name
        ORDER BY cnt DESC
        LIMIT 8
        """
    )

    missing_rows = query_all("SELECT missing_skills_json FROM recommendations ORDER BY recommendation_id DESC LIMIT 200")
    gap_counts = {}
    for row in missing_rows:
        raw = row["missing_skills_json"]
        if not raw:
            continue
        items = json.loads(raw) if isinstance(raw, str) else raw
        for it in items:
            name = it.get("name") if isinstance(it, dict) else str(it)
            if name:
                gap_counts[name] = gap_counts.get(name, 0) + 1
    top_gaps = sorted(gap_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]

    chart_data = {
        "career_labels": [r["title"] for r in top_careers],
        "career_counts": [int(r["cnt"]) for r in top_careers],
        "gap_labels": [g[0] for g in top_gaps],
        "gap_counts": [int(g[1]) for g in top_gaps],
    }

    return render_template("admin/dashboard.html", stats=stats, chart_data=chart_data)


@admin_bp.route("/users", methods=["GET", "POST"])
@admin_required
def users():
    if request.method == "POST":
        user_id = request.form.get("user_id", type=int)
        action = request.form.get("action")
        if user_id and action in {"activate", "deactivate"}:
            new_state = 1 if action == "activate" else 0
            execute("UPDATE users SET is_active = %s WHERE user_id = %s AND role = 'student'", (new_state, user_id))
            flash(f"Student account {'activated' if new_state else 'deactivated'}.", "success")
        return redirect(url_for("admin.users"))

    rows = query_all(
        """
        SELECT u.user_id AS id, u.name AS full_name, u.email, u.is_active, u.created_at,
               sp.education AS degree, sp.preferred_domain, sp.resume_score,
               (SELECT COUNT(*) FROM student_skills ss WHERE ss.user_id = u.user_id) AS skills_count
        FROM users u
        LEFT JOIN student_profiles sp ON sp.user_id = u.user_id
        WHERE u.role = 'student'
        ORDER BY u.created_at DESC
        """
    )
    return render_template("admin/users.html", users=rows)


@admin_bp.route("/careers", methods=["GET", "POST"])
@admin_required
def careers():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            title = request.form.get("title", "").strip()
            category = request.form.get("category", "").strip()
            description = request.form.get("description", "").strip()
            salary = request.form.get("avg_salary_lpa", "").strip()
            demand = request.form.get("demand_level", "medium")
            if title and category and description:
                execute(
                    """
                    INSERT INTO career_roles (career_name, category, description, avg_salary_lpa, demand_level, is_active)
                    VALUES (%s, %s, %s, %s, %s, 1)
                    """,
                    (title, category, description, salary, demand),
                )
                flash(f"Added career role: {title}", "success")
            else:
                flash("Title, category, and description are required.", "danger")
        elif action == "toggle":
            cid = request.form.get("career_id", type=int)
            if cid:
                execute("UPDATE career_roles SET is_active = IF(is_active=1, 0, 1) WHERE career_id = %s", (cid,))
                flash("Updated career role status.", "info")
        elif action == "add_skill":
            cid = request.form.get("career_id", type=int)
            sid = request.form.get("skill_id", type=int)
            level = request.form.get("required_level", "intermediate")
            importance = request.form.get("importance", "recommended")
            weight = {"core": 3, "recommended": 2, "optional": 1}.get(importance, 2)
            if cid and sid:
                execute(
                    """
                    INSERT INTO career_skills (career_id, skill_id, required_level, importance, weight)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE required_level=VALUES(required_level),
                        importance=VALUES(importance), weight=VALUES(weight)
                    """,
                    (cid, sid, level, importance, weight),
                )
                flash("Mapped skill to career role.", "success")
        return redirect(url_for("admin.careers"))

    career_rows = query_all(
        """
        SELECT career_id AS id, career_name AS title, category, description,
               avg_salary_lpa, demand_level, is_active
        FROM career_roles ORDER BY career_name
        """
    )
    skill_rows = query_all("SELECT skill_id AS id, skill_name AS name, category FROM skills ORDER BY skill_name")
    counts = {
        r["career_id"]: r["cnt"]
        for r in query_all("SELECT career_id, COUNT(*) AS cnt FROM career_skills GROUP BY career_id")
    }
    return render_template("admin/careers.html", careers=career_rows, skills=skill_rows, skill_counts=counts)


@admin_bp.route("/skills", methods=["GET", "POST"])
@admin_required
def skills():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            name = request.form.get("name", "").strip()
            category = request.form.get("category", "tool")
            desc = request.form.get("description", "").strip()
            if name:
                execute(
                    "INSERT IGNORE INTO skills (skill_name, category, description) VALUES (%s, %s, %s)",
                    (name, category, desc),
                )
                flash(f"Added skill: {name}", "success")
        elif action == "delete":
            sid = request.form.get("skill_id", type=int)
            if sid:
                execute("DELETE FROM skills WHERE skill_id = %s", (sid,))
                flash("Skill deleted.", "info")
        return redirect(url_for("admin.skills"))

    rows = query_all("SELECT skill_id AS id, skill_name AS name, category, description FROM skills ORDER BY category, skill_name")
    return render_template("admin/skills.html", skills=rows)


@admin_bp.route("/resources", methods=["GET", "POST"])
@admin_required
def resources():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            skill_id = request.form.get("skill_id", type=int)
            title = request.form.get("title", "").strip()
            provider = request.form.get("provider", "").strip()
            url = request.form.get("url", "").strip()
            rtype = request.form.get("resource_type", "course")
            diff = request.form.get("difficulty", "beginner")
            is_free = 1 if request.form.get("is_free") else 0
            if skill_id and title and provider and url:
                execute(
                    """
                    INSERT INTO learning_resources
                        (skill_id, title, resource_url, provider, resource_type, difficulty, is_free)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (skill_id, title, url, provider, rtype, diff, is_free),
                )
                flash(f"Added resource: {title}", "success")
            else:
                flash("Skill, title, provider, and URL are required.", "danger")
        elif action == "delete":
            rid = request.form.get("resource_id", type=int)
            if rid:
                execute("DELETE FROM learning_resources WHERE resource_id = %s", (rid,))
                flash("Learning resource removed.", "info")
        return redirect(url_for("admin.resources"))

    rows = query_all(
        """
        SELECT lr.resource_id AS id, lr.title, lr.resource_url AS url,
               lr.provider, lr.resource_type, lr.difficulty, lr.is_free,
               s.skill_name
        FROM learning_resources lr
        JOIN skills s ON s.skill_id = lr.skill_id
        ORDER BY s.skill_name, lr.title
        """
    )
    skill_rows = query_all("SELECT skill_id AS id, skill_name AS name FROM skills ORDER BY skill_name")
    return render_template("admin/resources.html", resources=rows, skills=skill_rows)
