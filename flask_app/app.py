
from flask import Flask
from flask_app.database import get_db_connection

from flask_app.routes.auth import auth_bp
from flask_app.routes.student import student_bp
from flask_app.routes.admin import admin_bp
from flask_app.routes.assessment import assessment_bp


app = Flask(__name__)
app.config.from_object("flask_app.config.Config")

app.register_blueprint(auth_bp)
app.register_blueprint(student_bp, url_prefix="/student")
app.register_blueprint(admin_bp, url_prefix="/admin")
app.register_blueprint(assessment_bp, url_prefix="/assessment")


@app.route("/")
def home():
    connection = get_db_connection()

    if connection:
        connection.close()
        return "SkillBridge Flask is connected to MySQL successfully!"

    return "Database connection failed. Please check configuration."


if __name__ == "__main__":
    app.run(debug=True)
