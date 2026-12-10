# Aadukalam Sports Arena – Sports Court Booking System

**Live App:** [Add your Render URL here after deploying, e.g. `https://jrba-fullstack-<RegisterNumber>.onrender.com`](https://render.com)

A full-stack sports court booking web application for **Aadukalam Sports Arena** (Salem), built with **Python Flask**, **SQLite**, and **HTML5 / CSS3 / Vanilla JavaScript**.

---

## How to Run Locally (Windows PowerShell)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Start the development server:**
   ```powershell
   python app.py
   ```
4. **Open in your browser:**
   `http://127.0.0.1:5000`

### Running Automated Tests
```powershell
python -m pytest -v
node --test tests/quote.test.js
```

---

## Environment Variables

See [`.env.example`](.env.example) for safe sample values. Never commit `.env` or your production `SECRET_KEY`.

| Variable | Default (Dev) | Purpose | Production Requirement |
|---|---|---|---|
| `APP_ENV` | `development` | Application environment (`development` or `production`) | Set to `production` on Render (enables `SESSION_COOKIE_SECURE=True`) |
| `SECRET_KEY` | `dev-only-secret` | Signs Flask session cookies | **Required** random secret on host; app raises `RuntimeError` if missing or default in production |
| `DATABASE_PATH` | `arena.db` | Path to the SQLite database file | Uses `arena.db` (or `test_arena.db` in pytest) |

---

## API Endpoints

| Method & Path | Access | Description |
|---|---|---|
| `GET /` | Public | Serves the booking web application (`static/index.html`) |
| `GET /api/health` | Public | Returns `{"status": "ok", "env": APP_ENV}` |
| `GET /api/courts` | Public | Lists active courts (optional `?sport=` case-insensitive filter) |
| `GET /api/courts/<id>` | Public | Returns one active court (`404` if missing or inactive) |
| `GET /api/courts/<id>/slots?date=YYYY-MM-DD` | Public | Returns 16 hourly slots (`6`–`21`) and availability for a date |
| `GET /api/quote` | Public | Returns server-calculated hourly breakdown, `subtotal`, `gst`, and `total` |
| `POST /api/auth/register` | Public | Registers a new customer (ignores submitted `role`) and logs them in |
| `POST /api/auth/login` | Public | Authenticates email/password and sets `HttpOnly`, `SameSite=Lax` session cookie |
| `POST /api/auth/logout` | Public | Clears the session cookie |
| `GET /api/auth/me` | Login | Returns the currently logged-in user |
| `POST /api/bookings` | Login | Creates a booking using server-calculated pricing (`409` on overlap) |
| `GET /api/bookings/mine` | Login | Lists bookings belonging to the logged-in user |
| `POST /api/bookings/<id>/cancel` | Login | Cancels a booking (owner or staff only; `403` otherwise) |
| `GET /api/admin/bookings?date=YYYY-MM-DD` | Staff | Lists all bookings on a date with `customer_name` (`403` for customers) |
