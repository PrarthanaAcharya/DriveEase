import base64
import os
import re
import traceback
from datetime import date
from decimal import Decimal
from html import escape
from pathlib import Path

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    render_template_string,
    request,
    session,
    url_for,
)
from mysql.connector import Error as MySQLConnectorError
from mysql.connector.errors import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from config import get_db_connection

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "FLASK_SECRET_KEY",
    "driveease-development-secret-key",
)


def database_error_detail(error):
    if (
        isinstance(error, RuntimeError)
        and str(error).startswith("MYSQL_PASSWORD is not set")
    ):
        return "MYSQL_PASSWORD is not available to Flask"

    mysql_error = error.__cause__
    if isinstance(mysql_error, MySQLConnectorError):
        return (
            f"MySQL error {mysql_error.errno} "
            f"(SQLSTATE {mysql_error.sqlstate})"
        )

    if isinstance(error, MySQLConnectorError):
        return (
            f"MySQL error {error.errno} "
            f"(SQLSTATE {error.sqlstate})"
        )

    return f"{type(error).__name__}; see the Flask terminal"


def show_page(template_name, title, message, vehicle_type=None):
    template_path = (
        Path(__file__).resolve().parent
        / "templates"
        / template_name
    )

    if template_path.is_file() and template_path.read_text(
        encoding="utf-8"
    ).strip():
        return render_template(
            template_name,
            title=title,
            message=message,
            vehicle_type=vehicle_type,
        )

    return render_template_string(
        """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{{ title }} - DriveEase</title>
        </head>
        <body>
            <header>
                <a href="{{ url_for('home') }}">DriveEase</a>
                <nav>
                    <a href="{{ url_for('home') }}">Home</a>
                    <a href="{{ url_for('vehicles') }}">Vehicles</a>
                    <a href="{{ url_for('about') }}">About Us</a>
                    <a href="{{ url_for('contact') }}">Contact</a>
                    <a href="{{ url_for('login') }}">Login</a>
                    <a href="{{ url_for('register') }}">Register</a>
                </nav>
            </header>
            <main>
                <h1>{{ title }}</h1>
                {% if vehicle_type %}
                    <p>Category: {{ vehicle_type }}</p>
                {% endif %}
                <p>{{ message }}</p>
            </main>
        </body>
        </html>
        """,
        title=title,
        message=message,
        vehicle_type=vehicle_type,
    )


def make_vehicle_placeholder_image(vehicle):
    category = str(vehicle["category"])
    model = escape(str(vehicle["model"]))
    icons = {
        "Car": "🚗",
        "Bike": "🏍️",
        "Scooter": "🛵",
    }
    icon = icons.get(category, "🚘")

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500">
        <defs>
            <linearGradient id="background" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stop-color="#dce9ff"/>
                <stop offset="100%" stop-color="#f7f9fd"/>
            </linearGradient>
        </defs>
        <rect width="800" height="500" rx="32" fill="url(#background)"/>
        <circle cx="400" cy="205" r="125" fill="#ffffff" opacity="0.85"/>
        <text x="400" y="245" text-anchor="middle"
              font-family="Arial, sans-serif" font-size="145">{icon}</text>
        <text x="400" y="390" text-anchor="middle"
              font-family="Arial, sans-serif" font-size="34"
              font-weight="700" fill="#10233f">{model}</text>
        <text x="400" y="438" text-anchor="middle"
              font-family="Arial, sans-serif" font-size="22"
              fill="#526071">{escape(category)}</text>
    </svg>
    """

    encoded_svg = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded_svg}"


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/vehicles")
def vehicles():
    print("FLASK MYSQL PASSWORD SET:", bool(os.getenv("MYSQL_PASSWORD")))
    category_names = {
        "All": None,
        "Cars": "Car",
        "Car": "Car",
        "Bikes": "Bike",
        "Bike": "Bike",
        "Scooters": "Scooter",
        "Scooter": "Scooter",
    }

    requested_category = request.args.get(
        "category",
        request.args.get("type", "All"),
    )

    if requested_category not in category_names:
        return "Invalid vehicle category.", 400

    database_category = category_names[requested_category]

    if requested_category == "Car":
        selected_category = "Cars"
    elif requested_category == "Bike":
        selected_category = "Bikes"
    elif requested_category == "Scooter":
        selected_category = "Scooters"
    else:
        selected_category = requested_category

    query = """
        SELECT vehicle_id, model, `type` AS category,
               registration_no, price_per_day, status
        FROM Vehicle
        WHERE status = %s
    """
    parameters = ["Available"]

    if database_category:
        query += " AND `type` = %s"
        parameters.append(database_category)

    query += " ORDER BY model"

    connection = None
    cursor = None
    vehicle_list = []
    error_message = None
    response_status = 200

    try:
        print("DEBUG: Vehicles route started")

        connection = get_db_connection()
        print("DEBUG: Database connected")

        cursor = connection.cursor(dictionary=True)
        print("DEBUG: Cursor created")

        print("DEBUG: Query:", query)
        print("DEBUG: Parameters:", parameters)

        cursor.execute(query, tuple(parameters))
        print("DEBUG: Query executed")

        vehicle_list = cursor.fetchall()
        print("DEBUG: Vehicles found:", len(vehicle_list))
    
    except Exception as error:
        print("VEHICLES ROUTE ERROR:", repr(error))
        app.logger.exception("Could not load available vehicles")
        error_message = "Vehicles could not be loaded. Please try again later."
        if app.debug:
            error_message = (
                f"{error_message} ({database_error_detail(error)}.)"
            )
        response_status = 500
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    return render_template(
        "vehicles.html",
        vehicles=vehicle_list,
        selected_category=selected_category,
        categories=("All", "Cars", "Bikes", "Scooters"),
        error_message=error_message,
    ), response_status


@app.route("/cars")
def cars():
    return redirect(url_for("vehicles", category="Cars"))


@app.route("/bikes")
def bikes():
    return redirect(url_for("vehicles", category="Bikes"))


@app.route("/scooters")
def scooters():
    return redirect(url_for("vehicles", category="Scooters"))


@app.route("/vehicle/<int:vehicle_id>")
def vehicle_details(vehicle_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT vehicle_id, model, `type` AS category,
                   registration_no, price_per_day, status
            FROM Vehicle
            WHERE vehicle_id = %s
            """,
            (vehicle_id,),
        )
        vehicle = cursor.fetchone()
    except Exception:
        app.logger.exception("Could not load vehicle details")
        return (
            "<h1>Vehicle details are temporarily unavailable.</h1>"
            "<p>Please try again later.</p>",
            500,
        )
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    if vehicle is None:
        return "<h1>Vehicle not found.</h1>", 404

    details_template = (
        Path(__file__).resolve().parent
        / "templates"
        / "vehicle_details.html"
    )

    if details_template.is_file() and details_template.read_text(
        encoding="utf-8"
    ).strip():
        return render_template("vehicle_details.html", vehicle=vehicle)

    return render_template_string(
        """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{{ vehicle.model }} - DriveEase</title>
        </head>
        <body>
            <main>
                <p><a href="{{ url_for('vehicles') }}">← Back to vehicles</a></p>
                <h1>{{ vehicle.model }}</h1>
                <p>Brand: Not stored in the Vehicle table</p>
                <p>Model: {{ vehicle.model }}</p>
                <p>Category: {{ vehicle.category }}</p>
                <p>Registration number: {{ vehicle.registration_no }}</p>
                <p>Price per day: ₹{{ vehicle.price_per_day }}</p>
                <p>Status: {{ vehicle.status }}</p>
            </main>
        </body>
        </html>
        """,
        vehicle=vehicle,
    )


@app.route("/booking", methods=["GET", "POST"])
def booking():
    if "customer_id" not in session:
        return redirect(url_for("login"))

    is_post = request.method == "POST"
    submitted_values = request.form if is_post else request.args
    vehicle_id_value = submitted_values.get("vehicle_id", "")

    try:
        vehicle_id = int(vehicle_id_value)
        if vehicle_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return "<h1>Please select a valid vehicle.</h1>", 400

    pickup_value = request.form.get("pickup_date", "") if is_post else ""
    return_value = request.form.get("return_date", "") if is_post else ""
    today = date.today().isoformat()

    vehicle = None
    error_message = None
    booking_confirmation = None
    response_status = 200
    connection = None
    cursor = None
    transaction_started = False

    def show_booking_page(status_code=200):
        return render_template(
            "booking.html",
            vehicle=vehicle,
            vehicle_image=make_vehicle_placeholder_image(vehicle),
            today=today,
            pickup_date=pickup_value,
            return_date=return_value,
            error_message=error_message,
            booking_confirmation=booking_confirmation,
        ), status_code

    try:
        connection = get_db_connection()

        if is_post:
            connection.start_transaction()
            transaction_started = True

        cursor = connection.cursor(dictionary=True)

        vehicle_query = """
            SELECT vehicle_id, model, `type` AS category,
                   registration_no, price_per_day, status
            FROM Vehicle
            WHERE vehicle_id = %s
        """
        if is_post:
            # Lock the vehicle row so competing booking attempts serialize.
            vehicle_query += " FOR UPDATE"

        cursor.execute(vehicle_query, (vehicle_id,))
        vehicle = cursor.fetchone()

        if vehicle is None:
            error_message = "Vehicle not found."
            response_status = 404
            if transaction_started:
                connection.rollback()
                transaction_started = False

        elif vehicle["status"] != "Available":
            error_message = "This vehicle is not currently available."
            response_status = 409
            if transaction_started:
                connection.rollback()
                transaction_started = False

        elif is_post:
            response_status = 200

            if not pickup_value or not return_value:
                error_message = "Choose both pickup and return dates."
                response_status = 400
            elif (
                not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pickup_value)
                or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", return_value)
            ):
                error_message = "Enter valid pickup and return dates."
                response_status = 400
            else:
                try:
                    pickup_date = date.fromisoformat(pickup_value)
                    return_date = date.fromisoformat(return_value)
                except ValueError:
                    error_message = "Enter valid pickup and return dates."
                    response_status = 400

            if error_message is None and pickup_date < date.today():
                error_message = "Pickup date cannot be in the past."
                response_status = 400

            if (
                error_message is None
                and return_date <= pickup_date
            ):
                error_message = "Return date must be later than pickup date."
                response_status = 400

            if error_message is not None:
                connection.rollback()
                transaction_started = False
            else:
                cursor.execute(
                    """
                    SELECT booking_id
                    FROM Booking
                    WHERE vehicle_id = %s
                      AND booking_status IN ('Pending', 'Confirmed')
                      AND start_date < %s
                      AND end_date > %s
                    FOR UPDATE
                    """,
                    (vehicle_id, return_date, pickup_date),
                )

                if cursor.fetchone() is not None:
                    error_message = (
                        "This vehicle is already booked for some or all "
                        "of those dates."
                    )
                    response_status = 409
                    connection.rollback()
                    transaction_started = False
                else:
                    rental_days = (return_date - pickup_date).days
                    total_amount = (
                        Decimal(str(vehicle["price_per_day"])) * rental_days
                    )

                    cursor.execute(
                        """
                        INSERT INTO Booking (
                            customer_id,
                            vehicle_id,
                            start_date,
                            end_date,
                            total_amount,
                            booking_status
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            session["customer_id"],
                            vehicle_id,
                            pickup_date,
                            return_date,
                            total_amount,
                            "Pending",
                        ),
                    )

                    booking_confirmation = {
                        "booking_id": cursor.lastrowid,
                        "start_date": pickup_date.isoformat(),
                        "end_date": return_date.isoformat(),
                        "rental_days": rental_days,
                        "total_amount": total_amount,
                        "booking_status": "Pending",
                    }

                    connection.commit()
                    transaction_started = False

    except Exception:
        app.logger.exception("Could not create or load booking")

        if transaction_started and connection is not None:
            try:
                connection.rollback()
                transaction_started = False
            except Exception:
                app.logger.exception("Could not roll back booking transaction")

        error_message = "We could not process the booking. Please try again."
        response_status = 500

    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    if vehicle is None:
        return f"<h1>{error_message}</h1>", response_status

    return show_booking_page(response_status)
@app.route("/payment/<int:booking_id>", methods=["GET", "POST"])
def payment(booking_id):
    if "customer_id" not in session:
        return redirect(url_for("login"))

    payment_methods = ("UPI", "Credit Card", "Debit Card", "Cash")
    selected_method = (
        request.form.get("payment_method", "")
        if request.method == "POST"
        else ""
    )

    connection = None
    cursor = None
    transaction_started = False
    booking = None
    payment_record = None
    payment_message = None
    error_message = None
    response_status = 200

    try:
        connection = get_db_connection()

        if request.method == "POST":
            connection.start_transaction()
            transaction_started = True

        cursor = connection.cursor(dictionary=True)

        booking_query = """
            SELECT b.booking_id, b.customer_id, b.vehicle_id,
                   b.start_date, b.end_date, b.total_amount,
                   b.booking_status, v.model AS vehicle_name,
                   v.registration_no
            FROM Booking AS b
            JOIN Vehicle AS v ON v.vehicle_id = b.vehicle_id
            WHERE b.booking_id = %s
              AND b.customer_id = %s
        """
        if request.method == "POST":
            booking_query += " FOR UPDATE"

        cursor.execute(
            booking_query,
            (booking_id, session["customer_id"]),
        )
        booking = cursor.fetchone()

        if booking is None:
            error_message = "Booking not found."
            response_status = 404
            if transaction_started:
                connection.rollback()
                transaction_started = False
        else:
            payment_query = """
                SELECT payment_id, booking_id, amount, payment_date,
                       payment_status, payment_method
                FROM Payment
                WHERE booking_id = %s
                  AND payment_status = 'Paid'
            """
            if request.method == "POST":
                payment_query += " FOR UPDATE"

            cursor.execute(payment_query, (booking_id,))
            payment_record = cursor.fetchone()

            if payment_record is not None:
                payment_message = (
                    "This booking has already been successfully paid. "
                    "No duplicate payment was created."
                )
                if transaction_started:
                    connection.rollback()
                    transaction_started = False

            elif request.method == "POST":
                if selected_method not in payment_methods:
                    error_message = "Select a valid payment method."
                    response_status = 400
                    connection.rollback()
                    transaction_started = False
                else:
                    cursor.execute(
                        """
                        INSERT INTO Payment (
                            booking_id,
                            amount,
                            payment_date,
                            payment_status,
                            payment_method
                        )
                        VALUES (%s, %s, CURRENT_TIMESTAMP, %s, %s)
                        """,
                        (
                            booking["booking_id"],
                            booking["total_amount"],
                            "Paid",
                            selected_method,
                        ),
                    )
                    payment_id = cursor.lastrowid

                    cursor.execute(
                        """
                        SELECT payment_id, booking_id, amount, payment_date,
                               payment_status, payment_method
                        FROM Payment
                        WHERE payment_id = %s
                        """,
                        (payment_id,),
                    )
                    payment_record = cursor.fetchone()

                    connection.commit()
                    transaction_started = False
                    payment_message = "Simulated payment successful."

    except Exception:
        app.logger.exception("Could not process payment")

        if transaction_started and connection is not None:
            try:
                connection.rollback()
                transaction_started = False
            except Exception:
                app.logger.exception("Could not roll back payment transaction")

        error_message = (
            "Payment could not be completed. Please try again later."
        )
        response_status = 500

    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    return render_template(
        "payment.html",
        booking=booking,
        payment=payment_record,
        payment_methods=payment_methods,
        selected_method=selected_method,
        payment_message=payment_message,
        error_message=error_message,
    ), response_status


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html", email="")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    if not email or not password:
        return render_template(
            "login.html",
            email=email,
            error_message="Enter your email and password.",
        ), 400

    if not app.config["SECRET_KEY"]:
        app.logger.error("FLASK_SECRET_KEY environment variable is not set")
        return render_template(
            "login.html",
            email=email,
            error_message="Login is temporarily unavailable. Please try again later.",
        ), 500

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT customer_id, name, `password` AS password_hash
            FROM Customer
            WHERE email = %s
            LIMIT 1
            """,
            (email,),
        )
        customer = cursor.fetchone()
    except Exception as error:
        app.logger.exception("Could not look up customer for login")
        error_message = (
            "Login is temporarily unavailable. Please try again later."
        )
        if app.debug:
            error_message = (
                f"{error_message} ({database_error_detail(error)}.)"
            )
        return render_template(
            "login.html",
            email=email,
            error_message=error_message,
        ), 500
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    password_matches = False

    if customer is not None:
        try:
            password_matches = check_password_hash(
                customer["password_hash"],
                password,
            )
        except (TypeError, ValueError):
            app.logger.exception(
                "Invalid stored password hash for customer ID %s",
                customer["customer_id"],
            )

    if not password_matches:
        return render_template(
            "login.html",
            email=email,
            error_message="Invalid email or password.",
        ), 401

    session.clear()
    session["customer_id"] = customer["customer_id"]
    session["customer_name"] = customer["name"]

    return redirect(url_for("home"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template(
            "register.html",
            name="",
            email="",
            phone="",
            licence_no="",
        )

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    licence_no = request.form.get("licence_no", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    form_values = {
        "name": name,
        "email": email,
        "phone": phone,
        "licence_no": licence_no,
    }

    def show_error(message, status_code=400):
        return render_template(
            "register.html",
            **form_values,
            error_message=message,
        ), status_code

    if not all((name, email, phone, licence_no, password, confirm_password)):
        return show_error("Please complete all fields.")

    if len(name) > 150:
        return show_error("Full name must be 150 characters or fewer.")

    if len(email) > 255 or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email,
    ):
        return show_error("Enter a valid email address.")

    if len(phone) > 30 or not re.fullmatch(r"[0-9+().\-\s]{7,30}", phone):
        return show_error("Enter a valid phone number.")

    if len(licence_no) > 50:
        return show_error("Licence number must be 50 characters or fewer.")

    if len(password) < 8:
        return show_error("Password must be at least 8 characters long.")

    if len(password) > 128:
        return show_error("Password must be 128 characters or fewer.")

    if password != confirm_password:
        return show_error("Password and confirmation do not match.")

    if not app.config["SECRET_KEY"]:
        app.logger.error("FLASK_SECRET_KEY environment variable is not set")
        return show_error(
            "Registration is temporarily unavailable. Please try again later.",
            500,
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT 1 FROM Customer WHERE email = %s LIMIT 1",
            (email,),
        )
        if cursor.fetchone():
            return show_error("That email address is already registered.", 409)

        cursor.execute(
            "SELECT 1 FROM Customer WHERE licence_no = %s LIMIT 1",
            (licence_no,),
        )
        if cursor.fetchone():
            return show_error("That licence number is already registered.", 409)

        password_hash = generate_password_hash(password)

        print("Attempting to insert customer into the database.")
        cursor.execute(
            """
            INSERT INTO Customer (name, phone, email, licence_no, `password`)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, phone, email, licence_no, password_hash),
        )
        connection.commit()
        print("Customer registration committed successfully.")

    except IntegrityError:
        traceback.print_exc()
        if connection is not None:
            connection.rollback()
        app.logger.info("Registration rejected due to a duplicate customer value")
        return show_error(
            "That email address or licence number is already registered.",
            409,
        )
    except Exception:
        traceback.print_exc()
        if connection is not None:
            connection.rollback()
        app.logger.exception("Could not register customer")
        return show_error(
            "Registration is temporarily unavailable. Please try again later.",
            500,
        )
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    flash("Registration successful. Please log in.", "success")
    return redirect(url_for("login"))


@app.route("/about")
def about():
    return show_page(
        "about.html",
        "About Us",
        "DriveEase makes vehicle rentals easy, affordable, and reliable.",
    )


@app.route("/contact")
def contact():
    return show_page(
        "contact.html",
        "Contact",
        "Email: support@driveease.com | Phone: +91 98765 43210",
    )

if __name__ == "__main__":
    print("\n--- REGISTERED ROUTES ---")
    for route in app.url_map.iter_rules():
        print(route)

    app.run(host="localhost", port=5000, debug=True)