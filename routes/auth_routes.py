"""Authentication routes adapted to users(user_id, name, email, password, role, is_active)."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import execute, query_one

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        education = request.form.get("degree", "BCA").strip() or "BCA"

        if not full_name or not email or not password:
            flash("All required fields must be filled.", "danger")
            return render_template("auth/register.html")

        if "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("auth/register.html")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        existing = query_one("SELECT user_id FROM users WHERE email = %s", (email,))
        if existing:
            flash("An account with this email already exists.", "warning")
            return render_template("auth/register.html")

        password_hash = generate_password_hash(password)
        user_id = execute(
            """
            INSERT INTO users (name, email, password, role, is_active)
            VALUES (%s, %s, %s, 'student', 1)
            """,
            (full_name, email, password_hash),
        )
        execute(
            """
            INSERT INTO student_profiles (user_id, education, branch, experience_level)
            VALUES (%s, %s, 'Computer Applications', 'fresher')
            """,
            (user_id, education),
        )

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = query_one(
            "SELECT user_id, name, email, password, role, is_active FROM users WHERE email = %s",
            (email,),
        )
        if not user or not check_password_hash(user["password"], password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")

        if not user.get("is_active", 1):
            flash("Your account has been deactivated. Contact the administrator.", "danger")
            return render_template("auth/login.html")

        session.clear()
        session["user_id"] = user["user_id"]
        session["user_name"] = user["name"]
        session["user_role"] = user["role"]

        flash(f"Welcome back, {user['name']}!", "success")
        if user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("student.dashboard"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))
