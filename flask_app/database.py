
import mysql.connector
from flask_app.config import Config


def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DATABASE,
            port=Config.MYSQL_PORT
        )

        return connection

    except mysql.connector.Error as error:
        print("Database connection error:", error)
        return None
