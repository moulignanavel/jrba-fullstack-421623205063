# AI-assisted (Gemini), checked by me
import os

os.environ["DATABASE_PATH"] = "test_arena.db"
import pytest

import app as arena


@pytest.fixture
def client():
    arena.init_db()
    return arena.app.test_client()


def test_customer_booking_lifecycle(client):
    # 1. Register
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Karthik M",
            "email": "karthik@example.com",
            "password": "Karthik123",
            "role": "staff",
        },
    )
    assert reg.status_code == 201
    assert reg.get_json()["user"]["role"] == "customer"

    # 2. Me
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "karthik@example.com"

    # 3. Slots before booking
    slots_before = client.get("/api/courts/3/slots?date=2026-12-21")
    assert slots_before.status_code == 200
    slot_map = {s["hour"]: s["available"] for s in slots_before.get_json()["slots"]}
    assert slot_map[10] is True
    assert slot_map[11] is True

    # 4. Book 10 AM for 2 hours on Badminton Court 1 (400/hr -> 800 + 144 GST = 944)
    book = client.post(
        "/api/bookings",
        json={
            "court_id": 3,
            "date": "2026-12-21",
            "start_hour": 10,
            "hours": 2,
            "amount": 1,
        },
    )
    assert book.status_code == 201
    booking = book.get_json()
    assert booking["amount"] == 944
    booking_id = booking["id"]

    # 5. Slots now unavailable
    slots_during = client.get("/api/courts/3/slots?date=2026-12-21")
    slot_map_during = {s["hour"]: s["available"] for s in slots_during.get_json()["slots"]}
    assert slot_map_during[10] is False
    assert slot_map_during[11] is False

    # 6. My bookings includes the booking
    mine = client.get("/api/bookings/mine")
    assert mine.status_code == 200
    mine_ids = [b["id"] for b in mine.get_json()["bookings"]]
    assert booking_id in mine_ids

    # 7. Cancel the booking
    cancel = client.post(f"/api/bookings/{booking_id}/cancel")
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "cancelled"

    # 8. Slots free again
    slots_after = client.get("/api/courts/3/slots?date=2026-12-21")
    slot_map_after = {s["hour"]: s["available"] for s in slots_after.get_json()["slots"]}
    assert slot_map_after[10] is True
    assert slot_map_after[11] is True

    # 9. Logout
    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200

    # 10. My bookings now returns 401
    mine_after = client.get("/api/bookings/mine")
    assert mine_after.status_code == 401


def test_customer_cannot_cancel_other_booking(client):
    login = client.post(
        "/api/auth/login",
        json={"email": "arun@example.com", "password": "Arun@2026"},
    )
    assert login.status_code == 200

    # Booking 3 belongs to Farhan S
    cancel = client.post("/api/bookings/3/cancel")
    assert cancel.status_code == 403
    assert cancel.get_json() == {"error": "Not your booking"}
