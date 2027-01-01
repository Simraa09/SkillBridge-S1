
from functools import wraps

from flask import (
    Blueprint, session, redirect,
    url_for, flash, render_template
)

from flask_app.database import get_db_connection


student_bp = Blueprint("student", __name__)


def student_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):

        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))

        if session.get("role") != "student":
            flash("Access denied.", "error")
            return redirect(url_for("auth.login"))

        return view(*args, **kwargs)

    return wrapped_view


@student_bp.route("/dashboard")
@student_required
def dashboard():

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("auth.login"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT domain_id, domain_name, description
            FROM domains
            WHERE is_active = TRUE
            ORDER BY domain_name
            """
        )

        domains = cursor.fetchall()

        return render_template(
            "student/dashboard.html",
            username=session.get("username"),
            domains=domains
        )

    finally:
        cursor.close()
        connection.close()
