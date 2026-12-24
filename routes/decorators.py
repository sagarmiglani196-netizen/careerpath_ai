"""Authentication and role-based access control decorators."""

from functools import wraps
from flask import flash, redirect, session, url_for


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in as an administrator.", "warning")
            return redirect(url_for("auth.login"))
        if session.get("user_role") != "admin":
            flash("You do not have permission to access the admin panel.", "danger")
            return redirect(url_for("student.dashboard"))
        return view(*args, **kwargs)

    return wrapped
