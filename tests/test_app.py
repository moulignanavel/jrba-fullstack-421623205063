import os

os.environ["DATABASE_PATH"] = "test_arena.db"  # tests use their own database
import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()  # fresh tables + seed data for every test
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


# AI-assisted (Gemini), checked by me
def test_courts_list_sport_filter_and_inactive_404(client):
    all_resp = client.get("/api/courts")
    assert all_resp.status_code == 200
    assert all_resp.get_json()["count"] == 5

    badminton_resp = client.get("/api/courts?sport=badminton")
    assert badminton_resp.status_code == 200
    assert badminton_resp.get_json()["count"] == 2

    inactive_resp = client.get("/api/courts/6")
    assert inactive_resp.status_code == 404
    assert inactive_resp.get_json() == {"error": "Court not found"}


def test_slots_multi_hour_cancelled_and_bad_date(client):
    slots_resp = client.get("/api/courts/1/slots?date=2026-12-12")
    assert slots_resp.status_code == 200
    slots = slots_resp.get_json()["slots"]
    assert len(slots) == 16
    unavailable = [s["hour"] for s in slots if not s["available"]]
    assert unavailable == [18, 19, 20]

    cancelled_resp = client.get("/api/courts/2/slots?date=2026-12-13")
    assert cancelled_resp.status_code == 200
    assert all(s["available"] for s in cancelled_resp.get_json()["slots"])

    bad_date = client.get("/api/courts/1/slots?date=2026-02-30")
    assert bad_date.status_code == 400
    assert "date" in bad_date.get_json()["details"]


def test_quote_peak_starts_at_18_t3(client):
    assert pricing.is_peak(18) is True
    # Weekday 6 PM on Badminton Court 2 (400 * 1.25 = 500 per hr, 2 hrs = 1000 + 180 GST = 1180)
    assert pricing.quote(400, "2026-12-14", 18, 2)["total"] == 1180

    # Weekend 6 PM on Turf A (matches seed booking 1)
    resp = client.get("/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2")
    assert resp.status_code == 200
    data = resp.get_json()
    assert [line["rate"] for line in data["lines"]] == [1600, 1600]
    assert data["subtotal"] == 3200
    assert data["gst"] == 576
    assert data["total"] == 3776


def test_quote_9pm_one_hour_allowed_and_past_close_rejected_t4(client):
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"

    ok_resp = client.get("/api/quote?court_id=4&date=2026-12-15&start_hour=21&hours=1")
    assert ok_resp.status_code == 200
    assert ok_resp.get_json()["total"] == 590

    bad_resp = client.get("/api/quote?court_id=3&date=2026-12-14&start_hour=20&hours=3")
    assert bad_resp.status_code == 400
    assert bad_resp.get_json()["details"] == {"slot": "Arena closes at 22:00"}


def test_quote_gst_half_up_rounding_t5(client):
    # Cricket Net (300) at 7 PM on Monday 2026-12-14 -> 375 subtotal, 67.5 GST -> 68
    q = pricing.quote(300, "2026-12-14", 19, 1)
    assert q == {"lines": [{"hour": 19, "rate": 375}], "subtotal": 375, "gst": 68, "total": 443}

    resp = client.get("/api/quote?court_id=5&date=2026-12-14&start_hour=19&hours=1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["subtotal"] == 375
    assert data["gst"] == 68
    assert data["total"] == 443


def test_quote_mixed_non_peak_and_peak_hours(client):
    # Weekday 5 PM (400) + 6 PM (500) = 900 + 162 GST = 1062
    resp = client.get("/api/quote?court_id=4&date=2026-12-14&start_hour=17&hours=2")
    assert resp.status_code == 200
    data = resp.get_json()
    assert [line["rate"] for line in data["lines"]] == [400, 500]
    assert data["total"] == 1062


def test_quote_rejects_missing_start_hour_and_inactive_court(client):
    bad_param = client.get("/api/quote?court_id=1&date=2026-12-14&start=18&hours=2")
    assert bad_param.status_code == 400
    assert "start_hour" in bad_param.get_json()["details"]

    inactive = client.get("/api/quote?court_id=6&date=2026-12-14&start_hour=18&hours=1")
    assert inactive.status_code == 404


def test_register_validation_duplicate_and_role_ignored(client):
    bad = client.post(
        "/api/auth/register",
        json={"name": "K", "email": "bad", "password": "short"},
    )
    assert bad.status_code == 400
    assert set(bad.get_json()["details"].keys()) == {"name", "email", "password"}

    ok = client.post(
        "/api/auth/register",
        json={"name": "Meena", "email": "MEENA@example.com", "password": "Password1", "role": "staff"},
    )
    assert ok.status_code == 201
    user = ok.get_json()["user"]
    assert user["role"] == "customer"
    assert user["email"] == "meena@example.com"
    assert "password_hash" not in user

    dup = client.post(
        "/api/auth/register",
        json={"name": "Meena 2", "email": "meena@example.com", "password": "Password1"},
    )
    assert dup.status_code == 409


def test_login_uniform_error_and_cookie_security(client):
    wrong_pw = login(client, "arun@example.com", "wrong")
    no_user = login(client, "nobody@example.com", "wrong")
    assert wrong_pw.status_code == 401
    assert no_user.status_code == 401
    assert wrong_pw.get_json() == no_user.get_json() == {"error": "Invalid email or password"}

    ok = login(client, "arun@example.com", "Arun@2026")
    assert ok.status_code == 200
    cookie_header = ok.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie_header
    assert "SameSite=Lax" in cookie_header


def test_booking_uses_server_price_and_blocks_overlap(client):
    login(client, "divya@example.com", "Divya@2026")
    created = client.post(
        "/api/bookings",
        json={"court_id": 4, "date": "2026-12-14", "start_hour": 18, "hours": 2, "amount": 1},
    )
    assert created.status_code == 201
    assert created.get_json()["amount"] == 1180

    overlap = client.post(
        "/api/bookings",
        json={"court_id": 4, "date": "2026-12-14", "start_hour": 19, "hours": 1},
    )
    assert overlap.status_code == 409
    assert overlap.get_json() == {"error": "Slot already booked"}


def test_admin_bookings_staff_only(client):
    assert client.get("/api/admin/bookings?date=2026-12-12").status_code == 401

    login(client, "arun@example.com", "Arun@2026")
    cust_resp = client.get("/api/admin/bookings?date=2026-12-12")
    assert cust_resp.status_code == 403
    assert cust_resp.get_json() == {"error": "Staff only"}

    login(client, "nandhini@aadukalam.in", "Staff@2026")
    staff_resp = client.get("/api/admin/bookings?date=2026-12-12")
    assert staff_resp.status_code == 200
    bookings = staff_resp.get_json()["bookings"]
    assert len(bookings) == 4
    assert all("customer_name" in item for item in bookings)


def test_logout_and_authentication_protection(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/bookings/mine").status_code == 401
    assert client.post("/api/bookings", json={}).status_code == 401

    login(client, "arun@example.com", "Arun@2026")
    assert client.get("/api/auth/me").status_code == 200

    logout_resp = client.post("/api/auth/logout")
    assert logout_resp.status_code == 200
    assert logout_resp.get_json() == {"status": "logged out"}
    assert client.get("/api/auth/me").status_code == 401


def test_booking_cancellation_and_ownership_protection(client):
    login(client, "arun@example.com", "Arun@2026")

    # Booking 3 belongs to Farhan S -> 403 Forbidden
    forbidden = client.post("/api/bookings/3/cancel")
    assert forbidden.status_code == 403
    assert forbidden.get_json() == {"error": "Not your booking"}

    # Booking 8 is already cancelled -> 409 Conflict
    already = client.post("/api/bookings/8/cancel")
    assert already.status_code == 409
    assert already.get_json() == {"error": "Booking already cancelled"}

    # Booking 1 belongs to Arun -> 200 OK
    ok = client.post("/api/bookings/1/cancel")
    assert ok.status_code == 200
    assert ok.get_json()["status"] == "cancelled"

