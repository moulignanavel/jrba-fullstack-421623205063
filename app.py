from functools import wraps
import os
import re
import sqlite3
from datetime import date

from flask import Flask, g, jsonify, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import pricing

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ENV = os.environ.get("APP_ENV", "development")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret")
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")

if APP_ENV == "production" and (not SECRET_KEY or SECRET_KEY == "dev-only-secret"):
    raise RuntimeError("SECRET_KEY must be set in production")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",  # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if APP_ENV == "production":
    app.config["SESSION_COOKIE_SECURE"] = True


# AI-assisted (Gemini), checked by me
def get_db():
    """Open a SQLite connection with Row access and foreign key enforcement."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# AI-assisted (Gemini), checked by me
def init_db():
    """Create tables from schema.sql, load seed.sql, and hash seed passwords."""
    conn = get_db()
    try:
        with open(os.path.join(BASE_DIR, "schema.sql"), "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        with open(os.path.join(BASE_DIR, "seed.sql"), "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        for email, password in SEED_PASSWORDS.items():
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email),
            )
        conn.commit()
    finally:
        conn.close()


def validate_date(value):
    """Return an error string if value is not a real YYYY-MM-DD date, else None."""
    if not value or not isinstance(value, str) or not DATE_RE.match(value):
        return "Date must be in YYYY-MM-DD format"
    try:
        date.fromisoformat(value)
    except ValueError:
        return "Invalid calendar date"
    return None


def is_json_int(value):
    """Return True only if value is an integer (excluding booleans and strings)."""
    return isinstance(value, int) and not isinstance(value, bool)


def parse_query_int(raw):
    """Parse an integer query string parameter, or return None if invalid."""
    if not isinstance(raw, str):
        return None
    stripped = raw.strip()
    if not re.fullmatch(r"-?\d+", stripped):
        return None
    return int(stripped)


def validate_booking_inputs(court_id, play_date, start_hour, hours):
    """Validate court_id, date, start_hour, hours, and arena slot rules."""
    details = {}
    if not is_json_int(court_id) or court_id <= 0:
        details["court_id"] = "court_id must be a positive integer"

    date_err = validate_date(play_date)
    if date_err:
        details["date"] = date_err

    if not is_json_int(start_hour) or start_hour < 6 or start_hour > 21:
        details["start_hour"] = "start_hour must be an integer between 6 and 21"

    if not is_json_int(hours) or hours < 1 or hours > 3:
        details["hours"] = "hours must be an integer between 1 and 3"

    if details:
        return details

    slot_err = pricing.check_slot(start_hour, hours)
    if slot_err:
        return {"slot": slot_err}
    return None


def get_json_body():
    """Return a dict from the JSON request body, or None if missing/invalid."""
    if not request.is_json:
        return None
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def public_user(row):
    """Convert a user row into a safe dict without password_hash."""
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
    }


def fetch_booking_by_id(conn, booking_id):
    """Fetch a single booking joined with its court name, or None."""
    return conn.execute(
        """
        SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
               b.play_date, b.start_hour, b.hours, b.amount, b.status
        FROM bookings b
        JOIN courts c ON b.court_id = c.id
        WHERE b.id = ?
        """,
        (booking_id,),
    ).fetchone()


def load_session_user():
    """Load the currently logged-in user from session['user_id'], or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return row
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
def login_required(view):
    """Require a valid logged-in session user or return 401."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = load_session_user()
        if user is None:
            return jsonify({"error": "Login required"}), 401
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


# AI-assisted (Gemini), checked by me
def staff_required(view):
    """Require a logged-in staff user (401 if unauthenticated, 403 if customer)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = load_session_user()
        if user is None:
            return jsonify({"error": "Login required"}), 401
        if user["role"] != "staff":
            return jsonify({"error": "Staff only"}), 403
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


# AI-assisted (Gemini), checked by me
@app.errorhandler(404)
def handle_not_found(_err):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(405)
def handle_method_not_allowed(_err):
    return jsonify({"error": "Method not allowed"}), 405


@app.errorhandler(500)
def handle_internal_error(_err):
    return jsonify({"error": "Internal server error"}), 500


@app.errorhandler(Exception)
def handle_unexpected_error(err):
    if isinstance(err, HTTPException):
        return jsonify({"error": err.name}), err.code
    return jsonify({"error": "Internal server error"}), 500


@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "env": APP_ENV})


# AI-assisted (Gemini), checked by me
@app.route("/api/courts")
def list_courts():
    sport = request.args.get("sport", "").strip()
    conn = get_db()
    try:
        if sport:
            rows = conn.execute(
                """
                SELECT id, name, sport, price_per_hour
                FROM courts
                WHERE is_active = 1 AND LOWER(sport) = LOWER(?)
                ORDER BY id ASC
                """,
                (sport,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, name, sport, price_per_hour
                FROM courts
                WHERE is_active = 1
                ORDER BY id ASC
                """
            ).fetchall()
        courts = [dict(row) for row in rows]
        return jsonify({"count": len(courts), "courts": courts})
    finally:
        conn.close()


@app.route("/api/courts/<int:court_id>")
def get_court(court_id):
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT id, name, sport, price_per_hour
            FROM courts
            WHERE id = ? AND is_active = 1
            """,
            (court_id,),
        ).fetchone()
        if row is None:
            return jsonify({"error": "Court not found"}), 404
        return jsonify(dict(row))
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.route("/api/courts/<int:court_id>/slots")
def get_court_slots(court_id):
    play_date = request.args.get("date", "").strip()
    conn = get_db()
    try:
        court = conn.execute(
            "SELECT id FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        date_err = validate_date(play_date)
        if date_err:
            return jsonify({"error": "Validation failed", "details": {"date": date_err}}), 400

        booked_rows = conn.execute(
            """
            SELECT start_hour, hours
            FROM bookings
            WHERE court_id = ? AND play_date = ? AND status = 'booked'
            """,
            (court_id, play_date),
        ).fetchall()

        occupied = set()
        for row in booked_rows:
            for hour in range(row["start_hour"], row["start_hour"] + row["hours"]):
                occupied.add(hour)

        slots = [{"hour": hour, "available": hour not in occupied} for hour in range(6, 22)]
        return jsonify({"court_id": court_id, "date": play_date, "slots": slots})
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.route("/api/quote")
def get_quote():
    court_id = parse_query_int(request.args.get("court_id"))
    play_date = request.args.get("date", "").strip()
    start_hour = parse_query_int(request.args.get("start_hour"))
    hours = parse_query_int(request.args.get("hours"))

    details = validate_booking_inputs(court_id, play_date, start_hour, hours)
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        court = conn.execute(
            "SELECT id, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        breakdown = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)
        return jsonify(
            {
                "court_id": court_id,
                "date": play_date,
                "start_hour": start_hour,
                "hours": hours,
                "lines": breakdown["lines"],
                "subtotal": breakdown["subtotal"],
                "gst": breakdown["gst"],
                "total": breakdown["total"],
            }
        )
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = get_json_body()
    if data is None:
        return jsonify({"error": "Request body must be JSON"}), 400

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    details = {}
    clean_name = name.strip() if isinstance(name, str) else ""
    if len(clean_name) < 2 or len(clean_name) > 60:
        details["name"] = "Name must be between 2 and 60 characters"

    clean_email = email.strip().lower() if isinstance(email, str) else ""
    if not clean_email or not EMAIL_RE.match(clean_email):
        details["email"] = "Valid email address is required"

    if (
        not isinstance(password, str)
        or len(password) < 8
        or not any(ch.isalpha() for ch in password)
        or not any(ch.isdigit() for ch in password)
    ):
        details["password"] = "Password must be at least 8 characters with a letter and a digit"

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
        if existing is not None:
            return jsonify({"error": "Email already registered"}), 409

        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (?, ?, ?, 'customer')
            """,
            (clean_name, clean_email, generate_password_hash(password)),
        )
        conn.commit()
        user_row = conn.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    finally:
        conn.close()

    session.clear()
    session["user_id"] = user_row["id"]
    return jsonify({"user": public_user(user_row)}), 201


# AI-assisted (Gemini), checked by me
@app.route("/api/auth/login", methods=["POST"])
def login():
    data = get_json_body()
    if data is None:
        return jsonify({"error": "Request body must be JSON"}), 400

    email = data.get("email")
    password = data.get("password")

    details = {}
    clean_email = email.strip().lower() if isinstance(email, str) else ""
    if not clean_email:
        details["email"] = "Email is required"
    if not isinstance(password, str):
        details["password"] = "Password is required"
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        user_row = conn.execute(
            "SELECT id, name, email, password_hash, role FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
    finally:
        conn.close()

    if user_row is None or not check_password_hash(user_row["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session.clear()
    session["user_id"] = user_row["id"]
    return jsonify({"user": public_user(user_row)})


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "logged out"})


@app.route("/api/auth/me")
@login_required
def auth_me():
    return jsonify({"user": public_user(g.current_user)})


# AI-assisted (Gemini), checked by me
@app.route("/api/bookings", methods=["POST"])
@login_required
def create_booking():
    data = get_json_body()
    if data is None:
        return jsonify({"error": "Request body must be JSON"}), 400

    court_id = data.get("court_id")
    play_date = data.get("date")
    start_hour = data.get("start_hour")
    hours = data.get("hours")

    details = validate_booking_inputs(court_id, play_date, start_hour, hours)
    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    conn = get_db()
    try:
        court = conn.execute(
            "SELECT id, name, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        clash = conn.execute(
            """
            SELECT id
            FROM bookings
            WHERE court_id = ?
              AND play_date = ?
              AND status = 'booked'
              AND start_hour < ?
              AND (start_hour + hours) > ?
            """,
            (court_id, play_date, start_hour + hours, start_hour),
        ).fetchone()
        if clash is not None:
            return jsonify({"error": "Slot already booked"}), 409

        # Always compute booking price on the server; ignore any amount sent by the client.
        amount = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)["total"]

        cursor = conn.execute(
            """
            INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount, status)
            VALUES (?, ?, ?, ?, ?, ?, 'booked')
            """,
            (g.current_user["id"], court_id, play_date, start_hour, hours, amount),
        )
        conn.commit()
        booking_row = fetch_booking_by_id(conn, cursor.lastrowid)
        return jsonify(dict(booking_row)), 201
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.route("/api/bookings/mine")
@login_required
def my_bookings():
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
                   b.play_date, b.start_hour, b.hours, b.amount, b.status
            FROM bookings b
            JOIN courts c ON b.court_id = c.id
            WHERE b.user_id = ?
            ORDER BY b.play_date ASC, b.start_hour ASC, b.id ASC
            """,
            (g.current_user["id"],),
        ).fetchall()
        bookings = [dict(row) for row in rows]
        return jsonify({"count": len(bookings), "bookings": bookings})
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.route("/api/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    conn = get_db()
    try:
        booking = fetch_booking_by_id(conn, booking_id)
        if booking is None:
            return jsonify({"error": "Booking not found"}), 404

        if booking["user_id"] != g.current_user["id"] and g.current_user["role"] != "staff":
            return jsonify({"error": "Not your booking"}), 403

        if booking["status"] == "cancelled":
            return jsonify({"error": "Booking already cancelled"}), 409

        conn.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE id = ?",
            (booking_id,),
        )
        conn.commit()

        updated = fetch_booking_by_id(conn, booking_id)
        return jsonify(dict(updated))
    finally:
        conn.close()


# AI-assisted (Gemini), checked by me
@app.route("/api/admin/bookings")
@staff_required
def admin_bookings():
    play_date = request.args.get("date", "").strip()
    date_err = validate_date(play_date)
    if date_err:
        return jsonify({"error": "Validation failed", "details": {"date": date_err}}), 400

    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT b.id, b.user_id, u.name AS customer_name, b.court_id, c.name AS court_name,
                   b.play_date, b.start_hour, b.hours, b.amount, b.status
            FROM bookings b
            JOIN users u ON b.user_id = u.id
            JOIN courts c ON b.court_id = c.id
            WHERE b.play_date = ?
            ORDER BY b.court_id ASC, b.start_hour ASC, b.id ASC
            """,
            (play_date,),
        ).fetchall()
        bookings = [dict(row) for row in rows]
        return jsonify({"count": len(bookings), "date": play_date, "bookings": bookings})
    finally:
        conn.close()


if not os.path.exists(DATABASE_PATH):
    init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
