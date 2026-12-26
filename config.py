import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error


load_dotenv(Path(__file__).resolve().parent / ".env")


def get_db_connection():
    mysql_password = os.getenv("MYSQL_PASSWORD")

    if not mysql_password:
        raise RuntimeError(
            "MYSQL_PASSWORD is not set in the environment or project .env file"
        )

    try:
        connection = mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "localhost"),
            user=os.getenv("MYSQL_USER", "root"),
            password=mysql_password,
            database=os.getenv("MYSQL_DATABASE", "vehiclerentaldb"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
        )

        if not connection.is_connected():
            connection.close()
            raise RuntimeError("MySQL connection was not established")

        return connection

    except Error as error:
        raise RuntimeError(
            f"Could not connect to MySQL: {error}"
        ) from error