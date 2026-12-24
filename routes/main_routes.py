"""Public landing and utility routes."""

from flask import Blueprint, jsonify, redirect, render_template, session, url_for

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if session.get("user_id"):
        if session.get("user_role") == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("student.dashboard"))
    return render_template("main/index.html")


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok", "app": "CareerPath AI"})
