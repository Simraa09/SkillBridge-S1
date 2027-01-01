
from functools import wraps

from flask import (
    Blueprint, session, redirect,
    url_for, flash, render_template, request
)

from flask_app.database import get_db_connection
from openpyxl import load_workbook


admin_bp = Blueprint("admin", __name__)


# --------------------------------------------------
# ADMIN ACCESS CONTROL
# --------------------------------------------------

def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):

        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("Access denied. Admin permission required.", "error")
            return redirect(url_for("student.dashboard"))

        return view(*args, **kwargs)

    return wrapped_view


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@admin_bp.route("/dashboard")
@admin_required
def dashboard():

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("auth.login"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT COUNT(*) AS total FROM users WHERE role = 'student'"
        )
        total_students = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COUNT(*) AS total FROM domains WHERE is_active = TRUE"
        )
        total_domains = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COUNT(*) AS total FROM questions WHERE is_active = TRUE"
        )
        total_questions = cursor.fetchone()["total"]

        return render_template(
            "admin/dashboard.html",
            total_students=total_students,
            total_domains=total_domains,
            total_questions=total_questions
        )

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# ASSESSMENT CONFIGURATION
# --------------------------------------------------

@admin_bp.route("/assessments", methods=["GET", "POST"])
@admin_required
def manage_assessments():

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("admin.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        if request.method == "POST":

            domain_id = request.form.get("domain_id")

            try:
                domain_id = int(domain_id)
                easy = int(request.form.get("easy_count", 0))
                medium = int(request.form.get("medium_count", 0))
                hard = int(request.form.get("hard_count", 0))
                time_limit = int(
                    request.form.get("time_limit_minutes", 0)
                )

                if min(easy, medium, hard) < 0:
                    raise ValueError("Question counts cannot be negative.")

                total = easy + medium + hard

                if total <= 0:
                    raise ValueError("At least one question is required.")

                if time_limit <= 0:
                    raise ValueError("Time limit must be greater than zero.")

            except (ValueError, TypeError):
                flash("Please enter valid positive numbers.", "error")
                return redirect(url_for("admin.manage_assessments"))

            is_active = 1 if request.form.get("is_active") == "on" else 0

            cursor.execute("""
                SELECT domain_id
                FROM domains
                WHERE domain_id = %s AND is_active = TRUE
            """, (domain_id,))

            if not cursor.fetchone():
                flash("Invalid domain selected.", "error")
                return redirect(url_for("admin.manage_assessments"))

            # Check available active questions by difficulty.
            cursor.execute("""
                SELECT
                    difficulty,
                    COUNT(*) AS available
                FROM questions
                WHERE domain_id = %s
                  AND is_active = TRUE
                GROUP BY difficulty
            """, (domain_id,))

            available_rows = cursor.fetchall()

            available = {
                "Easy": 0,
                "Medium": 0,
                "Hard": 0
            }

            for row in available_rows:
                available[row["difficulty"]] = row["available"]

            if easy > available["Easy"]:
                flash(
                    f"Only {available['Easy']} active Easy questions are available.",
                    "error"
                )
                return redirect(url_for("admin.manage_assessments"))

            if medium > available["Medium"]:
                flash(
                    f"Only {available['Medium']} active Medium questions are available.",
                    "error"
                )
                return redirect(url_for("admin.manage_assessments"))

            if hard > available["Hard"]:
                flash(
                    f"Only {available['Hard']} active Hard questions are available.",
                    "error"
                )
                return redirect(url_for("admin.manage_assessments"))

            cursor.execute("""
                INSERT INTO assessment_configs (
                    domain_id,
                    question_count,
                    easy_count,
                    medium_count,
                    hard_count,
                    time_limit_minutes,
                    is_active
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)

                ON DUPLICATE KEY UPDATE
                    question_count = VALUES(question_count),
                    easy_count = VALUES(easy_count),
                    medium_count = VALUES(medium_count),
                    hard_count = VALUES(hard_count),
                    time_limit_minutes = VALUES(time_limit_minutes),
                    is_active = VALUES(is_active)
            """, (
                domain_id,
                total,
                easy,
                medium,
                hard,
                time_limit,
                is_active
            ))

            connection.commit()

            flash(
                "Assessment configuration saved successfully!",
                "success"
            )

            return redirect(url_for("admin.manage_assessments"))

        cursor.execute("""
            SELECT
                d.domain_id,
                d.domain_name,
                c.question_count,
                c.easy_count,
                c.medium_count,
                c.hard_count,
                c.time_limit_minutes,
                c.is_active
            FROM domains d
            LEFT JOIN assessment_configs c
                ON d.domain_id = c.domain_id
            WHERE d.is_active = TRUE
            ORDER BY d.domain_name
        """)

        configurations = cursor.fetchall()

        # Get available question counts for each domain.
        cursor.execute("""
            SELECT
                domain_id,
                difficulty,
                COUNT(*) AS available
            FROM questions
            WHERE is_active = TRUE
            GROUP BY domain_id, difficulty
        """)

        availability_rows = cursor.fetchall()

        availability = {}

        for row in availability_rows:
            domain_id = row["domain_id"]

            if domain_id not in availability:
                availability[domain_id] = {
                    "Easy": 0,
                    "Medium": 0,
                    "Hard": 0
                }

            availability[domain_id][row["difficulty"]] = row["available"]

        return render_template(
            "admin/assessments.html",
            configurations=configurations,
            availability=availability
        )

    except Exception as e:
        connection.rollback()
        print("Assessment Configuration Error:", e)
        flash(
            "Unable to load or save assessment configuration.",
            "error"
        )
        return redirect(url_for("admin.dashboard"))

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# MANAGE DOMAINS
# --------------------------------------------------

@admin_bp.route("/domains")
@admin_required
def manage_domains():

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("admin.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT domain_id, domain_name, description, is_active
            FROM domains
            ORDER BY domain_id DESC
        """)

        domains = cursor.fetchall()

        return render_template(
            "admin/domains.html",
            domains=domains
        )

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# ADD DOMAIN
# --------------------------------------------------

@admin_bp.route("/domains/add", methods=["POST"])
@admin_required
def add_domain():

    domain_name = request.form.get("domain_name", "").strip()
    description = request.form.get("description", "").strip()

    if not domain_name:
        flash("Domain name is required.", "error")
        return redirect(url_for("admin.manage_domains"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("admin.manage_domains"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT domain_id FROM domains WHERE domain_name = %s",
            (domain_name,)
        )

        if cursor.fetchone():
            flash("This domain already exists.", "error")

        else:
            cursor.execute("""
                INSERT INTO domains
                (domain_name, description, is_active)
                VALUES (%s, %s, TRUE)
            """, (domain_name, description))

            connection.commit()
            flash("Domain added successfully!", "success")

    except Exception as e:
        connection.rollback()
        flash("Unable to add domain. Please try again.", "error")
        print("Domain Error:", e)

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin.manage_domains"))


# --------------------------------------------------
# MANAGE QUESTIONS
# --------------------------------------------------

@admin_bp.route("/questions")
@admin_required
def manage_questions():

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("admin.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT domain_id, domain_name
            FROM domains
            WHERE is_active = TRUE
            ORDER BY domain_name
        """)

        domains = cursor.fetchall()

        cursor.execute("""
            SELECT q.*, d.domain_name
            FROM questions q
            JOIN domains d ON q.domain_id = d.domain_id
            ORDER BY q.question_id ASC
        """)

        questions = cursor.fetchall()

        return render_template(
            "admin/questions.html",
            domains=domains,
            questions=questions
        )

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# ADD QUESTION
# --------------------------------------------------

@admin_bp.route("/questions/add", methods=["POST"])
@admin_required
def add_question():

    domain_id = request.form.get("domain_id")
    question_text = request.form.get("question_text", "").strip()
    option_a = request.form.get("option_a", "").strip()
    option_b = request.form.get("option_b", "").strip()
    option_c = request.form.get("option_c", "").strip()
    option_d = request.form.get("option_d", "").strip()
    correct_option = request.form.get("correct_option")
    difficulty = request.form.get("difficulty")
    explanation = request.form.get("explanation", "").strip()

    if not all([
        domain_id, question_text, option_a, option_b,
        option_c, option_d, correct_option, difficulty
    ]):
        flash("Please fill all required fields.", "error")
        return redirect(url_for("admin.manage_questions"))

    if correct_option not in ["A", "B", "C", "D"]:
        flash("Invalid correct option.", "error")
        return redirect(url_for("admin.manage_questions"))

    if difficulty not in ["Easy", "Medium", "Hard"]:
        flash("Invalid difficulty level.", "error")
        return redirect(url_for("admin.manage_questions"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("admin.manage_questions"))

    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO questions (
                domain_id, question_text,
                option_a, option_b, option_c, option_d,
                correct_option, explanation, difficulty
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            domain_id, question_text,
            option_a, option_b, option_c, option_d,
            correct_option, explanation, difficulty
        ))

        connection.commit()
        flash("Question added successfully!", "success")

    except Exception as e:
        connection.rollback()
        print("Question Error:", e)
        flash("Unable to add question.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin.manage_questions"))


# --------------------------------------------------
# IMPORT QUESTIONS FROM EXCEL
# --------------------------------------------------

@admin_bp.route("/questions/import", methods=["GET", "POST"])
@admin_required
def import_questions():

    if request.method == "POST":

        domain_id = request.form.get("domain_id")
        file = request.files.get("excel_file")

        if not domain_id or not file or file.filename == "":
            flash("Please select a domain and Excel file.", "error")
            return redirect(url_for("admin.import_questions"))

        if not file.filename.lower().endswith(".xlsx"):
            flash("Only .xlsx files are allowed.", "error")
            return redirect(url_for("admin.import_questions"))

        connection = get_db_connection()

        if connection is None:
            flash("Database connection failed.", "error")
            return redirect(url_for("admin.import_questions"))

        cursor = connection.cursor()

        try:
            workbook = load_workbook(
                file,
                read_only=True,
                data_only=True
            )

            sheet = workbook.active

            headers = [
                str(cell.value).strip().lower()
                if cell.value is not None else ""
                for cell in sheet[1]
            ]

            required_headers = [
                "question_text", "option_a", "option_b",
                "option_c", "option_d", "correct_option",
                "difficulty"
            ]

            if not all(header in headers for header in required_headers):
                flash(
                    "Excel file has incorrect column headings.",
                    "error"
                )
                return redirect(url_for("admin.import_questions"))

            positions = {
                name: headers.index(name)
                for name in required_headers
            }

            imported = 0

            for row_number, row in enumerate(
                sheet.iter_rows(min_row=2, values_only=True),
                start=2
            ):

                if not any(value is not None for value in row):
                    continue

                values = {
                    name: row[index] if index < len(row) else None
                    for name, index in positions.items()
                }

                question_text = values["question_text"]

                options = [
                    values["option_a"],
                    values["option_b"],
                    values["option_c"],
                    values["option_d"]
                ]

                correct = values["correct_option"]
                difficulty = values["difficulty"]

                if not question_text or any(not option for option in options):
                    raise ValueError(
                        f"Missing question or option in Excel row {row_number}."
                    )

                correct = str(correct).strip().upper()
                difficulty = str(difficulty).strip().title()

                if correct not in ["A", "B", "C", "D"]:
                    raise ValueError(
                        f"Invalid correct_option in row {row_number}."
                    )

                if difficulty not in ["Easy", "Medium", "Hard"]:
                    raise ValueError(
                        f"Invalid difficulty in row {row_number}."
                    )

                cursor.execute("""
                    INSERT INTO questions (
                        domain_id, question_text,
                        option_a, option_b, option_c, option_d,
                        correct_option, difficulty
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    domain_id,
                    str(question_text).strip(),
                    *[str(option).strip() for option in options],
                    correct,
                    difficulty
                ))

                imported += 1

            if imported == 0:
                raise ValueError(
                    "No questions found in the Excel file."
                )

            connection.commit()

            flash(
                f"{imported} questions imported successfully!",
                "success"
            )

        except Exception as e:
            connection.rollback()
            flash(f"Import failed: {str(e)}", "error")
            print("Excel Import Error:", e)

        finally:
            if "workbook" in locals():
                workbook.close()

            cursor.close()
            connection.close()

        return redirect(url_for("admin.import_questions"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("admin.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT domain_id, domain_name
            FROM domains
            WHERE is_active = TRUE
            ORDER BY domain_name
        """)

        domains = cursor.fetchall()

        return render_template(
            "admin/import_questions.html",
            domains=domains
        )

    finally:
        cursor.close()
        connection.close()
