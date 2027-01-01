
import re
from getpass import getpass

from werkzeug.security import generate_password_hash
from flask_app.database import get_db_connection


print("\n--- SkillBridge Admin Account Setup ---")

first_name = input("Enter first name: ").strip()
last_name = input("Enter last name: ").strip()
email = input("Enter email: ").strip().lower()
username = input("Choose admin username: ").strip()

password = getpass("Create password: ")
confirm_password = getpass("Confirm password: ")

if not all([first_name, email, username, password, confirm_password]):
    print("Error: All fields are required.")
    raise SystemExit

if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
    print("Error: Enter a valid email address.")
    raise SystemExit

errors = []

if len(password) < 8:
    errors.append("At least 8 characters required.")
if not re.search(r"[A-Z]", password):
    errors.append("At least one uppercase letter required.")
if not re.search(r"[a-z]", password):
    errors.append("At least one lowercase letter required.")
if not re.search(r"\d", password):
    errors.append("At least one number required.")
if not re.search(r"[^A-Za-z0-9]", password):
    errors.append("At least one special character required.")

if errors:
    for error in errors:
        print("-", error)
    raise SystemExit

if password != confirm_password:
    print("Error: Passwords do not match.")
    raise SystemExit

connection = get_db_connection()

if connection is None:
    print("Database connection failed.")
    raise SystemExit

cursor = connection.cursor(dictionary=True)

try:
    cursor.execute(
        "SELECT user_id FROM users WHERE username = %s OR email = %s",
        (username, email)
    )

    if cursor.fetchone():
        print("Error: Username or email already exists.")
    else:
        password_hash = generate_password_hash(password)

        cursor.execute(
            """
            INSERT INTO users
            (first_name, last_name, email, username, password_hash, role)
            VALUES (%s, %s, %s, %s, %s, 'admin')
            """,
            (first_name, last_name, email, username, password_hash)
        )

        connection.commit()
        print("\nAdmin account created successfully!")

except Exception as error:
    connection.rollback()
    print("Admin creation failed:", error)

finally:
    cursor.close()
    connection.close()
