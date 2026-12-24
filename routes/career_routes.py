"""Career recommendation, skill gap, comparison, JD matcher, and PDF report routes."""

import json
from flask import Blueprint, current_app, flash, redirect, render_template, request, send_file, session, url_for

from database.db import execute, query_all, query_one
from routes.decorators import login_required
from services.recommender import CareerRecommender
from services.report_generator import build_career_report_pdf
from services.resume_parser import match_skills_in_text
from services.skill_gap import compute_skill_gap

career_bp = Blueprint("career", __name__)


def _get_recommender() -> CareerRecommender:
    rec = current_app.extensions.get("recommender")
    if rec is None:
        rec = CareerRecommender(current_app.config["ML_ARTIFACTS_DIR"])
        rec.load()
        current_app.extensions["recommender"] = rec
    return rec


def _load_careers_and_requirements():
    careers = query_all(
        """
        SELECT career_id AS id, career_name AS title, category, description,
               avg_salary_lpa, demand_level, is_active
        FROM career_roles
        WHERE is_active = 1
        ORDER BY career_name
        """
    )
    req_rows = query_all(
        """
        SELECT cs.career_id, cs.skill_id, s.skill_name AS name, s.category,
               cs.required_level, cs.importance, cs.weight
        FROM career_skills cs
        JOIN skills s ON s.skill_id = cs.skill_id
        ORDER BY cs.career_id, cs.weight DESC, s.skill_name
        """
    )
    by_career = {}
    for row in req_rows:
        by_career.setdefault(row["career_id"], []).append(row)
    return careers, by_career


def _load_student_skills(user_id: int):
    return query_all(
        """
        SELECT s.skill_id, s.skill_name AS name, s.category,
               ss.proficiency_level AS proficiency, ss.source
        FROM student_skills ss
        JOIN skills s ON s.skill_id = ss.skill_id
        WHERE ss.user_id = %s
        ORDER BY s.skill_name
        """,
        (user_id,),
    )


def _load_latest_recommendations(user_id: int):
    latest = query_one(
        "SELECT MAX(recommended_at) AS latest FROM recommendations WHERE user_id = %s",
        (user_id,),
    )
    if not latest or not latest["latest"]:
        return []
    rows = query_all(
        """
        SELECT r.recommendation_id, r.career_id, r.match_score AS combined_score,
               r.ml_confidence, r.similarity_score, r.skill_coverage,
               r.matched_skills_json, r.missing_skills_json,
               c.career_name AS title, c.category, c.description, c.avg_salary_lpa, c.demand_level
        FROM recommendations r
        JOIN career_roles c ON c.career_id = r.career_id
        WHERE r.user_id = %s AND r.recommended_at = %s
        ORDER BY r.match_score DESC
        """,
        (user_id, latest["latest"]),
    )
    for row in rows:
        ms = row.get("matched_skills_json")
        xs = row.get("missing_skills_json")
        row["matched_skills"] = json.loads(ms) if isinstance(ms, str) else (ms or [])
        row["missing_skills"] = json.loads(xs) if isinstance(xs, str) else (xs or [])
    return rows


@career_bp.route("/student/recommendations/generate", methods=["POST"])
@login_required
def generate_recommendations():
    user_id = session["user_id"]
    profile = query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
    student_skills = _load_student_skills(user_id)

    if not student_skills:
        flash("Please add at least 1 skill (manually or via Resume Upload) before generating matches.", "warning")
        return redirect(url_for("student.profile"))

    careers, by_career = _load_careers_and_requirements()
    recommender = _get_recommender()
    ranked = recommender.recommend(profile, student_skills, careers, by_career)

    # Save top 6 recommendations in a single timestamp snapshot
    from datetime import datetime
    snap_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for item in ranked[:6]:
        execute(
            """
            INSERT INTO recommendations
                (user_id, career_id, match_score, recommended_at,
                 ml_confidence, similarity_score, skill_coverage,
                 matched_skills_json, missing_skills_json)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                item["career_id"],
                item["combined_score"],
                snap_time,
                item["ml_confidence"],
                item["similarity_score"],
                item["skill_coverage"],
                json.dumps(item["matched_skills"]),
                json.dumps(item["missing_skills"]),
            ),
        )

    if recommender.is_loaded:
        flash("Generated ML-powered career recommendations!", "success")
    else:
        flash(
            "ML model artifacts not trained yet — showing skill-coverage fallback scores. "
            "Run `python ml\\train_model.py` to enable full ML scoring.",
            "warning",
        )
    return redirect(url_for("career.view_recommendations"))


@career_bp.route("/student/recommendations")
@login_required
def view_recommendations():
    user_id = session["user_id"]
    recs = _load_latest_recommendations(user_id)
    recommender = _get_recommender()
    return render_template(
        "student/recommendations.html",
        recommendations=recs,
        model_loaded=recommender.is_loaded,
        metrics=recommender.metrics,
    )


@career_bp.route("/student/skill-gap/<int:career_id>")
@login_required
def skill_gap_detail(career_id):
    user_id = session["user_id"]
    career = query_one(
        """
        SELECT career_id AS id, career_name AS title, category, description, avg_salary_lpa, demand_level
        FROM career_roles WHERE career_id = %s
        """,
        (career_id,),
    )
    if not career:
        flash("Career role not found.", "danger")
        return redirect(url_for("career.view_recommendations"))

    req_skills = query_all(
        """
        SELECT cs.skill_id, s.skill_name AS name, s.category, cs.required_level, cs.importance, cs.weight
        FROM career_skills cs
        JOIN skills s ON s.skill_id = cs.skill_id
        WHERE cs.career_id = %s
        """,
        (career_id,),
    )
    student_skills = _load_student_skills(user_id)
    gap = compute_skill_gap(student_skills, req_skills)

    lvl_map = {"beginner": 1, "intermediate": 2, "advanced": 3}
    owned_map = {s["name"].lower(): lvl_map.get((s["proficiency"] or "beginner").lower(), 1) for s in student_skills}
    chart_labels = [r["name"] for r in req_skills]
    chart_required = [lvl_map.get((r["required_level"] or "intermediate").lower(), 2) for r in req_skills]
    chart_student = [owned_map.get(r["name"].lower(), 0) for r in req_skills]

    return render_template(
        "student/skill_gap.html",
        career=career,
        gap=gap,
        chart_data={
            "labels": chart_labels,
            "required": chart_required,
            "student": chart_student,
        },
    )


@career_bp.route("/student/compare")
@login_required
def compare_careers():
    user_id = session["user_id"]
    careers, by_career = _load_careers_and_requirements()
    student_skills = _load_student_skills(user_id)

    id_a = request.args.get("a", type=int)
    id_b = request.args.get("b", type=int)
    if careers and not id_a:
        id_a = careers[0]["id"]
    if len(careers) > 1 and not id_b:
        id_b = careers[1]["id"]

    by_id = {c["id"]: c for c in careers}
    comp_a = {"career": by_id[id_a], "gap": compute_skill_gap(student_skills, by_career.get(id_a, []))} if id_a in by_id else None
    comp_b = {"career": by_id[id_b], "gap": compute_skill_gap(student_skills, by_career.get(id_b, []))} if id_b in by_id else None

    return render_template(
        "student/compare_careers.html",
        careers=careers,
        id_a=id_a,
        id_b=id_b,
        comp_a=comp_a,
        comp_b=comp_b,
    )


@career_bp.route("/student/jd-matcher", methods=["GET", "POST"])
@login_required
def jd_matcher():
    user_id = session["user_id"]
    result = None
    jd_text = ""

    if request.method == "POST":
        jd_text = request.form.get("jd_text", "").strip()
        if not jd_text:
            flash("Please paste a job description to analyze.", "warning")
        else:
            catalog = query_all("SELECT skill_id AS id, skill_name AS name, category FROM skills ORDER BY skill_name")
            jd_skills = match_skills_in_text(jd_text, catalog)
            student_skills = _load_student_skills(user_id)
            student_names = {s["name"].lower() for s in student_skills}

            matched = [s for s in jd_skills if s["name"].lower() in student_names]
            missing = [s for s in jd_skills if s["name"].lower() not in student_names]
            score = round((len(matched) / len(jd_skills)) * 100.0, 1) if jd_skills else 0.0

            result = {
                "score": score,
                "total_found": len(jd_skills),
                "matched": matched,
                "missing": missing,
            }

    return render_template("student/jd_matcher.html", result=result, jd_text=jd_text)


@career_bp.route("/student/report/pdf")
@login_required
def download_pdf_report():
    user_id = session["user_id"]
    profile = query_one("SELECT * FROM student_profiles WHERE user_id = %s", (user_id,))
    skills = _load_student_skills(user_id)
    recs = _load_latest_recommendations(user_id)

    pdf_buffer = build_career_report_pdf(
        user_name=session.get("user_name", "Student"),
        profile=profile,
        skills=skills,
        recommendations=recs,
    )
    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name="CareerPath_AI_Report.pdf",
        mimetype="application/pdf",
    )
