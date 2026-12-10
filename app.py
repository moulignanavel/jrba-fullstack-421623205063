import os
import re
import sqlite3
from datetime import date

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ENV = os.environ.get("APP_ENV", "development")
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",  # staff
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

app = Flask(__name__)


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


if not os.path.exists(DATABASE_PATH):
    init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
