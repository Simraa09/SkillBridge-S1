
import re
import smtplib
from email.message import EmailMessage

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session,
    current_app
)

from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash

from flask_app.database import get_db_connection


auth_bp = Blueprint("auth", __name__)


def validate_password(password):
    errors = []

    if len(password) < 8:
        errors.append("Password must contain at least 8 characters.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        errors.append("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        errors.append("Password must contain at least one number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Password must contain at least one special character.")

    return errors


def generate_reset_token(email):
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    return serializer.dumps(email, salt="password-reset-salt")


def send_reset_email(email, reset_link):
    message = EmailMessage()
    message["Subject"] = "SkillBridge - Password Reset"
    message["From"] = current_app.config["MAIL_DEFAULT_SENDER"]
    message["To"] = email

    message.set_content(f"""
Hello,

We received a request to reset your SkillBridge password.

Click the link below to create a new password:

{reset_link}

This link expires in 15 minutes.

If you did not request this password reset, please ignore this email.

Regards,
SkillBridge Team
""")

    with smtplib.SMTP(
        current_app.config["MAIL_SERVER"],
        current_app.config["MAIL_PORT"]
    ) as server:
        server.starttls()
        server.login(
            current_app.config["MAIL_USERNAME"],
            current_app.config["MAIL_PASSWORD"]
        )
        server.send_message(message)


# Registration
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([first_name, email, username, password, confirm_password]):
            flash("Please fill in all required fields.", "error")
            return render_template("auth/register.html")

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Please enter a valid email address.", "error")
            return render_template("auth/register.html")

        errors = validate_password(password)

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("auth/register.html")

        if password != confirm_password:
            flash("Password and confirm password do not match.", "error")
            return render_template("auth/register.html")

        connection = get_db_connection()

        if connection is None:
            flash("Unable to connect to the database.", "error")
            return render_template("auth/register.html")

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT user_id FROM users
                WHERE username = %s OR email = %s
            """, (username, email))

            if cursor.fetchone():
                flash("Username or email already exists.", "error")
                return render_template("auth/register.html")

            cursor.execute("""
                INSERT INTO users
                (first_name, last_name, email, username, password_hash, role)
                VALUES (%s, %s, %s, %s, %s, 'student')
            """, (
                first_name, last_name, email, username,
                generate_password_hash(password)
            ))

            connection.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("auth.login"))

        except Exception as e:
            connection.rollback()
            print("Registration Error:", e)
            flash("Registration failed. Please try again.", "error")

        finally:
            cursor.close()
            connection.close()

    return render_template("auth/register.html")


# Login
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter username and password.", "error")
            return render_template("auth/login.html")

        connection = get_db_connection()

        if connection is None:
            flash("Unable to connect to the database.", "error")
            return render_template("auth/login.html")

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT user_id, username, password_hash, role, is_active
                FROM users WHERE username = %s
            """, (username,))

            user = cursor.fetchone()

            if user and user["is_active"] and check_password_hash(
                user["password_hash"], password
            ):
                session.clear()
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                session["role"] = user["role"]

                if user["role"] == "admin":
                    return redirect(url_for("admin.dashboard"))

                return redirect(url_for("student.dashboard"))

            flash("Invalid username or password.", "error")

        except Exception as e:
            print("Login Error:", e)
            flash("Login failed. Please try again.", "error")

        finally:
            cursor.close()
            connection.close()

    return render_template("auth/login.html")


# Forgot Password
@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        if not email:
            flash("Please enter your registered email address.", "error")
            return render_template("auth/forgot_password.html")

        connection = get_db_connection()

        if connection is None:
            flash("Unable to process your request. Please try again.", "error")
            return render_template("auth/forgot_password.html")

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT email FROM users
                WHERE email = %s AND is_active = TRUE
            """, (email,))

            user = cursor.fetchone()

        finally:
            cursor.close()
            connection.close()

        if user:
            try:
                token = generate_reset_token(email)
                reset_link = url_for(
                    "auth.reset_password",
                    token=token,
                    _external=True
                )
                send_reset_email(email, reset_link)

            except Exception as e:
                print("Password Reset Email Error:", e)

        flash(
            "If an active account exists for this email, "
            "a password reset link will be sent.",
            "success"
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html")


# Reset Password
@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])

    try:
        email = serializer.loads(
            token,
            salt="password-reset-salt",
            max_age=900
        )
    except SignatureExpired:
        flash("This reset link has expired. Please request a new one.", "error")
        return redirect(url_for("auth.forgot_password"))
    except BadSignature:
        flash("Invalid password reset link.", "error")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = validate_password(password)

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("auth/reset_password.html", token=token)

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("auth/reset_password.html", token=token)

        connection = get_db_connection()

        if connection is None:
            flash("Unable to connect to the database.", "error")
            return render_template("auth/reset_password.html", token=token)

        cursor = connection.cursor()

        try:
            cursor.execute("""
                UPDATE users
                SET password_hash = %s
                WHERE email = %s AND is_active = TRUE
            """, (generate_password_hash(password), email))

            connection.commit()

            flash("Password reset successful! Please log in.", "success")
            return redirect(url_for("auth.login"))

        except Exception as e:
            connection.rollback()
            print("Password Reset Error:", e)
            flash("Unable to reset password. Please try again.", "error")

        finally:
            cursor.close()
            connection.close()

    return render_template("auth/reset_password.html", token=token)


# Logout
@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
