
from functools import wraps

from flask import (
    Blueprint, session, redirect, url_for,
    flash, render_template, request, jsonify
)

from flask_app.database import get_db_connection


assessment_bp = Blueprint("assessment", __name__)


# --------------------------------------------------
# STUDENT ACCESS CONTROL
# --------------------------------------------------

def student_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):

        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))

        if session.get("role") != "student":
            flash("Only students can access assessments.", "error")
            return redirect(url_for("admin.dashboard"))

        return view(*args, **kwargs)

    return wrapped_view


# --------------------------------------------------
# COMMON RESULT CALCULATION
# --------------------------------------------------

def finish_attempt(cursor, attempt_id, total_questions, status):
    """
    Calculate the assessment result and update its final status.
    Used for both normal submission and timer expiry.
    """

    cursor.execute("""
        SELECT
            q.question_id,
            q.correct_option,
            q.marks,
            sr.response_id,
            sr.selected_option
        FROM attempt_questions aq
        JOIN questions q
            ON q.question_id = aq.question_id
        LEFT JOIN student_responses sr
            ON sr.attempt_id = aq.attempt_id
            AND sr.question_id = aq.question_id
        WHERE aq.attempt_id = %s
    """, (attempt_id,))

    rows = cursor.fetchall()

    correct = 0
    wrong = 0
    score = 0.0

    for row in rows:

        selected = row["selected_option"]

        is_correct = (
            selected is not None
            and selected == row["correct_option"]
        )

        marks = float(row["marks"] or 0) if is_correct else 0.0

        if is_correct:
            correct += 1
            score += marks

        elif selected is not None:
            wrong += 1

        if row["response_id"]:
            cursor.execute("""
                UPDATE student_responses
                SET is_correct = %s,
                    marks_obtained = %s
                WHERE response_id = %s
            """, (
                is_correct,
                marks,
                row["response_id"]
            ))

    percentage = (
        correct / total_questions * 100
        if total_questions else 0
    )

    cursor.execute("""
        UPDATE assessment_attempts
        SET correct_answers = %s,
            wrong_answers = %s,
            score_obtained = %s,
            score_percentage = %s,
            submitted_at = NOW(),
            attempt_status = %s
        WHERE attempt_id = %s
    """, (
        correct,
        wrong,
        score,
        percentage,
        status,
        attempt_id
    ))


# --------------------------------------------------
# START ASSESSMENT
# --------------------------------------------------

@assessment_bp.route("/start/<int:domain_id>")
@student_required
def start_assessment(domain_id):

    user_id = session["user_id"]
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("student.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        # Lock the student row to prevent simultaneous starts.
        cursor.execute("""
            SELECT user_id
            FROM users
            WHERE user_id = %s
            FOR UPDATE
        """, (user_id,))

        if not cursor.fetchone():
            flash("Student account not found.", "error")
            return redirect(url_for("auth.login"))

        cursor.execute("""
            SELECT domain_id
            FROM domains
            WHERE domain_id = %s
              AND is_active = TRUE
        """, (domain_id,))

        if not cursor.fetchone():
            flash("Domain not found.", "error")
            return redirect(url_for("student.dashboard"))

        # Check for an existing unfinished attempt.
        cursor.execute("""
            SELECT
                attempt_id,
                total_questions,
                deadline_at,
                deadline_at <= NOW() AS is_expired
            FROM assessment_attempts
            WHERE user_id = %s
              AND domain_id = %s
              AND attempt_status = 'In Progress'
            ORDER BY attempt_id DESC
            LIMIT 1
        """, (user_id, domain_id))

        existing = cursor.fetchone()

        if existing:

            if existing["is_expired"]:
                finish_attempt(
                    cursor,
                    existing["attempt_id"],
                    existing["total_questions"],
                    "Expired"
                )
                connection.commit()

                return redirect(url_for(
                    "assessment.result",
                    attempt_id=existing["attempt_id"]
                ))

            return redirect(url_for(
                "assessment.take_assessment",
                attempt_id=existing["attempt_id"]
            ))

        # Load active assessment configuration.
        cursor.execute("""
            SELECT *
            FROM assessment_configs
            WHERE domain_id = %s
              AND is_active = TRUE
        """, (domain_id,))

        config = cursor.fetchone()

        if not config:
            flash("Assessment is not configured.", "error")
            return redirect(url_for("student.dashboard"))

        required = {
            "Easy": config["easy_count"],
            "Medium": config["medium_count"],
            "Hard": config["hard_count"]
        }

        selected_questions = []

        # Select unused questions for this student.
        for difficulty, count in required.items():

            if count == 0:
                continue

            cursor.execute("""
                SELECT q.question_id
                FROM questions q
                WHERE q.domain_id = %s
                  AND q.difficulty = %s
                  AND q.is_active = TRUE

                  AND NOT EXISTS (
                      SELECT 1
                      FROM attempt_questions aq
                      JOIN assessment_attempts aa
                          ON aa.attempt_id = aq.attempt_id
                      WHERE aa.user_id = %s
                        AND aq.question_id = q.question_id
                  )

                ORDER BY RAND()
                LIMIT %s
            """, (
                domain_id,
                difficulty,
                user_id,
                count
            ))

            rows = cursor.fetchall()

            if len(rows) < count:
                flash(
                    f"Not enough unused {difficulty} questions. "
                    "Please contact the administrator.",
                    "error"
                )
                return redirect(url_for("student.dashboard"))

            selected_questions.extend(
                row["question_id"] for row in rows
            )

        if len(selected_questions) != config["question_count"]:
            flash(
                "Assessment question configuration is incorrect.",
                "error"
            )
            return redirect(url_for("student.dashboard"))

        # Create assessment attempt.
        cursor.execute("""
            INSERT INTO assessment_attempts (
                user_id,
                domain_id,
                total_questions,
                started_at,
                deadline_at,
                attempt_status
            )
            VALUES (
                %s,
                %s,
                %s,
                NOW(),
                DATE_ADD(NOW(), INTERVAL %s MINUTE),
                'In Progress'
            )
        """, (
            user_id,
            domain_id,
            config["question_count"],
            config["time_limit_minutes"]
        ))

        attempt_id = cursor.lastrowid

        # Save selected questions in their display order.
        for order, question_id in enumerate(
            selected_questions,
            start=1
        ):

            cursor.execute("""
                INSERT INTO attempt_questions (
                    attempt_id,
                    question_id,
                    question_order
                )
                VALUES (%s, %s, %s)
            """, (
                attempt_id,
                question_id,
                order
            ))

        connection.commit()

        return redirect(url_for(
            "assessment.take_assessment",
            attempt_id=attempt_id
        ))

    except Exception as error:
        connection.rollback()
        print("Assessment Start Error:", error)

        flash(
            "Unable to start assessment. Please try again.",
            "error"
        )

        return redirect(url_for("student.dashboard"))

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# TAKE / RESUME ASSESSMENT
# --------------------------------------------------

@assessment_bp.route("/take/<int:attempt_id>")
@student_required
def take_assessment(attempt_id):

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("student.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT
                aa.*,
                d.domain_name,
                aa.deadline_at <= NOW() AS is_expired
            FROM assessment_attempts aa
            JOIN domains d
                ON d.domain_id = aa.domain_id
            WHERE aa.attempt_id = %s
              AND aa.user_id = %s
        """, (
            attempt_id,
            session["user_id"]
        ))

        attempt = cursor.fetchone()

        if not attempt:
            flash("Assessment attempt not found.", "error")
            return redirect(url_for("student.dashboard"))

        if attempt["attempt_status"] != "In Progress":
            return redirect(url_for(
                "assessment.result",
                attempt_id=attempt_id
            ))

        # Enforce expiry on the server.
        if attempt["is_expired"]:

            finish_attempt(
                cursor,
                attempt_id,
                attempt["total_questions"],
                "Expired"
            )

            connection.commit()

            return redirect(url_for(
                "assessment.result",
                attempt_id=attempt_id
            ))

        cursor.execute("""
            SELECT
                q.question_id,
                q.question_text,
                q.option_a,
                q.option_b,
                q.option_c,
                q.option_d,
                aq.question_order
            FROM attempt_questions aq
            JOIN questions q
                ON q.question_id = aq.question_id
            WHERE aq.attempt_id = %s
            ORDER BY aq.question_order
        """, (attempt_id,))

        questions = cursor.fetchall()

        cursor.execute("""
            SELECT question_id, selected_option
            FROM student_responses
            WHERE attempt_id = %s
        """, (attempt_id,))

        answers = {
            row["question_id"]: row["selected_option"]
            for row in cursor.fetchall()
        }

        return render_template(
            "assessment/take.html",
            attempt=attempt,
            questions=questions,
            answers=answers
        )

    except Exception as error:
        connection.rollback()
        print("Assessment Load Error:", error)

        flash("Unable to load assessment.", "error")
        return redirect(url_for("student.dashboard"))

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# SAVE ANSWER (AUTOSAVE)
# --------------------------------------------------

@assessment_bp.route("/save-answer", methods=["POST"])
@student_required
def save_answer():

    data = request.get_json(silent=True) or {}

    try:
        attempt_id = int(data.get("attempt_id"))
        question_id = int(data.get("question_id"))
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Invalid assessment or question."
        }), 400

    selected_option = data.get("selected_option")

    if selected_option not in ["A", "B", "C", "D"]:
        return jsonify({
            "success": False,
            "message": "Invalid option."
        }), 400

    connection = get_db_connection()

    if connection is None:
        return jsonify({
            "success": False,
            "message": "Database connection failed."
        }), 500

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT attempt_id, total_questions
            FROM assessment_attempts
            WHERE attempt_id = %s
              AND user_id = %s
              AND attempt_status = 'In Progress'
              AND deadline_at > NOW()
        """, (
            attempt_id,
            session["user_id"]
        ))

        attempt = cursor.fetchone()

        if not attempt:
            return jsonify({
                "success": False,
                "message": "Assessment expired or unavailable."
            }), 403

        cursor.execute("""
            SELECT question_id
            FROM attempt_questions
            WHERE attempt_id = %s
              AND question_id = %s
        """, (
            attempt_id,
            question_id
        ))

        if not cursor.fetchone():
            return jsonify({
                "success": False,
                "message": "Invalid question."
            }), 400

        cursor.execute("""
            SELECT response_id
            FROM student_responses
            WHERE attempt_id = %s
              AND question_id = %s
        """, (
            attempt_id,
            question_id
        ))

        existing = cursor.fetchone()

        if existing:

            cursor.execute("""
                UPDATE student_responses
                SET selected_option = %s,
                    is_correct = NULL,
                    marks_obtained = 0
                WHERE response_id = %s
            """, (
                selected_option,
                existing["response_id"]
            ))

        else:

            cursor.execute("""
                INSERT INTO student_responses (
                    attempt_id,
                    question_id,
                    selected_option
                )
                VALUES (%s, %s, %s)
            """, (
                attempt_id,
                question_id,
                selected_option
            ))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Answer saved."
        })

    except Exception as error:
        connection.rollback()
        print("Answer Save Error:", error)

        return jsonify({
            "success": False,
            "message": "Unable to save answer."
        }), 500

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# SUBMIT ASSESSMENT
# --------------------------------------------------

@assessment_bp.route("/submit/<int:attempt_id>", methods=["POST"])
@student_required
def submit_assessment(attempt_id):

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("student.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT
                attempt_id,
                total_questions,
                deadline_at <= NOW() AS is_expired
            FROM assessment_attempts
            WHERE attempt_id = %s
              AND user_id = %s
              AND attempt_status = 'In Progress'
            FOR UPDATE
        """, (
            attempt_id,
            session["user_id"]
        ))

        attempt = cursor.fetchone()

        if not attempt:
            flash(
                "Assessment is already submitted or unavailable.",
                "error"
            )

            return redirect(url_for("student.dashboard"))

        status = (
            "Expired"
            if attempt["is_expired"]
            else "Completed"
        )

        finish_attempt(
            cursor,
            attempt_id,
            attempt["total_questions"],
            status
        )

        connection.commit()

        return redirect(url_for(
            "assessment.result",
            attempt_id=attempt_id
        ))

    except Exception as error:
        connection.rollback()
        print("Assessment Submit Error:", error)

        flash("Unable to submit assessment.", "error")
        return redirect(url_for("student.dashboard"))

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# VIEW RESULT
# --------------------------------------------------

@assessment_bp.route("/result/<int:attempt_id>")
@student_required
def result(attempt_id):

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("student.dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT
                aa.*,
                d.domain_name
            FROM assessment_attempts aa
            JOIN domains d
                ON d.domain_id = aa.domain_id
            WHERE aa.attempt_id = %s
              AND aa.user_id = %s
        """, (
            attempt_id,
            session["user_id"]
        ))

        attempt = cursor.fetchone()

        if not attempt:
            flash("Result not found.", "error")
            return redirect(url_for("student.dashboard"))

        # Do not display an unfinished attempt as a final result.
        if attempt["attempt_status"] == "In Progress":
            return redirect(url_for(
                "assessment.take_assessment",
                attempt_id=attempt_id
            ))

        return render_template(
            "assessment/result.html",
            attempt=attempt
        )

    except Exception as error:
        print("Assessment Result Error:", error)

        flash("Unable to load assessment result.", "error")
        return redirect(url_for("student.dashboard"))

    finally:
        cursor.close()
        connection.close()
