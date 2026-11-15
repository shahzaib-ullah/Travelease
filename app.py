"""TravelEase - Online Travel Agency
Sprint 01 partial product: Authentication, Listings & Search, Booking.

Run:  python app.py        (then open http://127.0.0.1:5000)
"""
import os
import re
import secrets
import sqlite3
from datetime import date, datetime
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("TRAVELEASE_DB", os.path.join(BASE_DIR, "travelease.db"))

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"), static_url_path="/static")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LISTING_TYPES = ("hotel", "package")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer','provider','admin')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    destination TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('hotel','package')),
    price REAL NOT NULL CHECK (price > 0),
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    rating REAL NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    check_in TEXT NOT NULL,
    check_out TEXT NOT NULL,
    guests INTEGER NOT NULL,
    total REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed','cancelled')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


# ----------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed=True):
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    if seed and db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        users = [
            ("Admin User", "admin@travelease.com", "admin123", "admin"),
            ("Hunza Travels", "provider@travelease.com", "provider123", "provider"),
            ("Ali Customer", "customer@travelease.com", "customer123", "customer"),
        ]
        for name, email, pw, role in users:
            db.execute(
                "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
                (name, email, generate_password_hash(pw), role),
            )
        provider_id = db.execute(
            "SELECT id FROM users WHERE email='provider@travelease.com'"
        ).fetchone()[0]
        listings = [
            ("Hunza Serene Inn", "Hunza", "hotel", 8500, 4, 4.6, "approved",
             "Mountain-view rooms in Karimabad with breakfast included and a short walk to Baltit Fort."),
            ("Skardu Lakes Package", "Skardu", "package", 22000, 6, 4.8, "approved",
             "4-day tour of Shangrila, Upper Kachura and Deosai with transport, guide and accommodation."),
            ("Murree Hills Resort", "Murree", "hotel", 6000, 4, 4.2, "approved",
             "Family resort on Mall Road side with heated rooms and a rooftop restaurant."),
            ("Swat Valley Tour", "Swat", "package", 15000, 8, 4.4, "approved",
             "3-day group tour of Malam Jabba, Kalam and Mahodand Lake with meals and transport."),
            ("Lahore Heritage Stay", "Lahore", "hotel", 4500, 3, 4.1, "approved",
             "Boutique stay near the Walled City, close to Badshahi Mosque and Food Street."),
            ("Naran Kaghan Adventure", "Naran", "package", 18000, 6, 4.7, "approved",
             "Saif-ul-Malook, Babusar Top and river rafting with camping options."),
            ("Islamabad City Suites", "Islamabad", "hotel", 7000, 2, 0, "pending",
             "Modern suites in F-7 with workspace and airport pickup (awaiting admin approval)."),
        ]
        for title, dest, typ, price, cap, rating, status, desc in listings:
            db.execute(
                "INSERT INTO listings (provider_id,title,destination,type,price,capacity,rating,description,status)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                (provider_id, title, dest, typ, price, cap, rating, desc, status),
            )
    db.commit()
    db.close()


# --------------------------------------------------------------------- auth
def current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    row = get_db().execute(
        "SELECT u.id,u.name,u.email,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?",
        (token,),
    ).fetchone()
    return dict(row) if row else None


def require_role(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return jsonify(error="Please log in first."), 401
            if roles and user["role"] not in roles:
                return jsonify(error="You do not have permission to do this."), 403
            g.user = user
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def error(message, status=400, fields=None):
    body = {"error": message}
    if fields:
        body["fields"] = fields
    return jsonify(body), status


# --------------------------------------------------------------- validation
def parse_date(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def validate_listing(data):
    """Returns (clean_dict, field_errors)."""
    errors = {}
    title = str(data.get("title", "")).strip()
    destination = str(data.get("destination", "")).strip()
    typ = str(data.get("type", "")).strip().lower()
    description = str(data.get("description", "")).strip()
    if not title:
        errors["title"] = "Title is required."
    if not destination:
        errors["destination"] = "Destination is required."
    if typ not in LISTING_TYPES:
        errors["type"] = "Type must be hotel or package."
    try:
        price = float(data.get("price"))
        if price <= 0:
            raise ValueError
    except (TypeError, ValueError):
        price = None
        errors["price"] = "Price must be a number greater than 0."
    try:
        capacity = int(data.get("capacity"))
        if capacity <= 0:
            raise ValueError
    except (TypeError, ValueError):
        capacity = None
        errors["capacity"] = "Capacity must be a whole number greater than 0."
    if not description:
        errors["description"] = "Description is required."
    clean = dict(title=title, destination=destination, type=typ, price=price,
                 capacity=capacity, description=description)
    return clean, errors


def is_available(db, listing_id, check_in, check_out, exclude_booking=None):
    row = db.execute(
        "SELECT COUNT(*) FROM bookings WHERE listing_id=? AND status='confirmed'"
        " AND ? < check_out AND ? > check_in",
        (listing_id, check_in, check_out),
    ).fetchone()
    return row[0] == 0


# ------------------------------------------------------------------- routes
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    role = str(data.get("role", "customer")).strip().lower()
    errors = {}
    if not name:
        errors["name"] = "Name is required."
    if not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address."
    if len(password) < 6:
        errors["password"] = "Password must be at least 6 characters."
    if role not in ("customer", "provider"):
        errors["role"] = "Role must be customer or provider."
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        return error("Email already registered.", 409, {"email": "Email already registered."})
    db.execute(
        "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
        (name, email, generate_password_hash(password), role),
    )
    db.commit()
    return jsonify(message="Account created. You can now log in."), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return error("Invalid email or password.", 401)
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions (token,user_id) VALUES (?,?)", (token, user["id"]))
    db.commit()
    return jsonify(token=token, user={"id": user["id"], "name": user["name"],
                                      "email": user["email"], "role": user["role"]})


@app.post("/api/logout")
@require_role()
def logout():
    token = request.headers.get("Authorization", "")[7:].strip()
    db = get_db()
    db.execute("DELETE FROM sessions WHERE token=?", (token,))
    db.commit()
    return jsonify(message="Logged out.")


@app.get("/api/me")
@require_role()
def me():
    return jsonify(user=g.user)


# ---- public listings & search
@app.get("/api/listings")
def search_listings():
    args = request.args
    destination = args.get("destination", "").strip()
    typ = args.get("type", "").strip().lower()
    check_in_raw, check_out_raw = args.get("check_in", ""), args.get("check_out", "")
    max_price, min_rating = args.get("max_price", ""), args.get("min_rating", "")

    check_in = check_out = None
    if check_in_raw or check_out_raw:
        check_in, check_out = parse_date(check_in_raw), parse_date(check_out_raw)
        if not check_in or not check_out:
            return error("Enter both check-in and check-out dates.", 400,
                         {"dates": "Enter both check-in and check-out dates."})
        if check_out <= check_in:
            return error("Check-out must be after check-in.", 400,
                         {"dates": "Check-out must be after check-in."})
        if check_in < date.today():
            return error("Check-in cannot be in the past.", 400,
                         {"dates": "Check-in cannot be in the past."})

    sql = ("SELECT l.*, u.name AS provider_name FROM listings l JOIN users u ON u.id=l.provider_id"
           " WHERE l.status='approved'")
    params = []
    if destination:
        sql += " AND (LOWER(l.destination) LIKE ? OR LOWER(l.title) LIKE ?)"
        like = f"%{destination.lower()}%"
        params += [like, like]
    if typ in LISTING_TYPES:
        sql += " AND l.type=?"
        params.append(typ)
    if max_price:
        try:
            sql += " AND l.price<=?"
            params.append(float(max_price))
        except ValueError:
            return error("Maximum price must be a number.", 400, {"max_price": "Must be a number."})
    if min_rating:
        try:
            sql += " AND l.rating>=?"
            params.append(float(min_rating))
        except ValueError:
            return error("Minimum rating must be a number.", 400, {"min_rating": "Must be a number."})
    sql += " ORDER BY l.rating DESC, l.price ASC"

    db = get_db()
    rows = [dict(r) for r in db.execute(sql, params).fetchall()]
    if check_in:
        rows = [r for r in rows if is_available(db, r["id"], check_in.isoformat(), check_out.isoformat())]
    return jsonify(listings=rows, count=len(rows))


@app.get("/api/listings/<int:listing_id>")
def listing_detail(listing_id):
    db = get_db()
    row = db.execute(
        "SELECT l.*, u.name AS provider_name FROM listings l JOIN users u ON u.id=l.provider_id WHERE l.id=?",
        (listing_id,),
    ).fetchone()
    if not row:
        return error("Listing not found.", 404)
    listing = dict(row)
    if listing["status"] != "approved":
        user = current_user()
        if not user or (user["role"] != "admin" and user["id"] != listing["provider_id"]):
            return error("Listing not found.", 404)
    booked = db.execute(
        "SELECT check_in, check_out FROM bookings WHERE listing_id=? AND status='confirmed'"
        " AND check_out >= ? ORDER BY check_in",
        (listing_id, date.today().isoformat()),
    ).fetchall()
    listing["booked_ranges"] = [dict(b) for b in booked]
    return jsonify(listing=listing)


# ---- provider
@app.get("/api/provider/listings")
@require_role("provider")
def provider_listings():
    rows = get_db().execute(
        "SELECT * FROM listings WHERE provider_id=? ORDER BY id DESC", (g.user["id"],)
    ).fetchall()
    return jsonify(listings=[dict(r) for r in rows])


@app.post("/api/provider/listings")
@require_role("provider")
def create_listing():
    clean, errors = validate_listing(request.get_json(silent=True) or {})
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db = get_db()
    cur = db.execute(
        "INSERT INTO listings (provider_id,title,destination,type,price,capacity,description,status)"
        " VALUES (?,?,?,?,?,?,?,'pending')",
        (g.user["id"], clean["title"], clean["destination"], clean["type"],
         clean["price"], clean["capacity"], clean["description"]),
    )
    db.commit()
    return jsonify(message="Listing submitted for admin approval.", id=cur.lastrowid), 201


def owned_listing(db, listing_id):
    row = db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
    if not row:
        return None, error("Listing not found.", 404)
    if row["provider_id"] != g.user["id"]:
        return None, error("You can only change your own listings.", 403)
    return row, None


@app.put("/api/provider/listings/<int:listing_id>")
@require_role("provider")
def update_listing(listing_id):
    db = get_db()
    _row, err = owned_listing(db, listing_id)
    if err:
        return err
    clean, errors = validate_listing(request.get_json(silent=True) or {})
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    # An edited listing goes back to pending so the admin can re-check it.
    db.execute(
        "UPDATE listings SET title=?,destination=?,type=?,price=?,capacity=?,description=?,status='pending'"
        " WHERE id=?",
        (clean["title"], clean["destination"], clean["type"], clean["price"],
         clean["capacity"], clean["description"], listing_id),
    )
    db.commit()
    return jsonify(message="Listing updated and sent for re-approval.")


@app.delete("/api/provider/listings/<int:listing_id>")
@require_role("provider")
def delete_listing(listing_id):
    db = get_db()
    _row, err = owned_listing(db, listing_id)
    if err:
        return err
    active = db.execute(
        "SELECT COUNT(*) FROM bookings WHERE listing_id=? AND status='confirmed' AND check_out >= ?",
        (listing_id, date.today().isoformat()),
    ).fetchone()[0]
    if active:
        return error("This listing has upcoming bookings and cannot be deleted.", 409)
    db.execute("DELETE FROM listings WHERE id=?", (listing_id,))
    db.commit()
    return jsonify(message="Listing deleted.")


# ---- admin
@app.get("/api/admin/listings")
@require_role("admin")
def admin_listings():
    status = request.args.get("status", "").strip().lower()
    sql = ("SELECT l.*, u.name AS provider_name FROM listings l JOIN users u ON u.id=l.provider_id")
    params = []
    if status in ("pending", "approved", "rejected"):
        sql += " WHERE l.status=?"
        params.append(status)
    sql += " ORDER BY CASE l.status WHEN 'pending' THEN 0 ELSE 1 END, l.id DESC"
    rows = get_db().execute(sql, params).fetchall()
    return jsonify(listings=[dict(r) for r in rows])


def set_status(listing_id, status):
    db = get_db()
    if not db.execute("SELECT 1 FROM listings WHERE id=?", (listing_id,)).fetchone():
        return error("Listing not found.", 404)
    db.execute("UPDATE listings SET status=? WHERE id=?", (status, listing_id))
    db.commit()
    return jsonify(message=f"Listing {status}.")


@app.post("/api/admin/listings/<int:listing_id>/approve")
@require_role("admin")
def approve_listing(listing_id):
    return set_status(listing_id, "approved")


@app.post("/api/admin/listings/<int:listing_id>/reject")
@require_role("admin")
def reject_listing(listing_id):
    return set_status(listing_id, "rejected")


# ---- bookings (mock payment: booking is confirmed immediately in Sprint 01)
@app.post("/api/bookings")
@require_role("customer")
def create_booking():
    data = request.get_json(silent=True) or {}
    errors = {}
    try:
        listing_id = int(data.get("listing_id"))
    except (TypeError, ValueError):
        return error("Listing is required.", 400)
    check_in, check_out = parse_date(data.get("check_in")), parse_date(data.get("check_out"))
    if not check_in:
        errors["check_in"] = "Enter a valid check-in date."
    if not check_out:
        errors["check_out"] = "Enter a valid check-out date."
    if check_in and check_out:
        if check_out <= check_in:
            errors["check_out"] = "Check-out must be after check-in."
        elif check_in < date.today():
            errors["check_in"] = "Check-in cannot be in the past."
    try:
        guests = int(data.get("guests"))
        if guests <= 0:
            raise ValueError
    except (TypeError, ValueError):
        guests = None
        errors["guests"] = "Guests must be a whole number greater than 0."
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)

    db = get_db()
    listing = db.execute("SELECT * FROM listings WHERE id=? AND status='approved'", (listing_id,)).fetchone()
    if not listing:
        return error("Listing not found or not available.", 404)
    if guests > listing["capacity"]:
        return error(f"This listing allows at most {listing['capacity']} guests.", 400,
                     {"guests": f"Maximum {listing['capacity']} guests."})
    if not is_available(db, listing_id, check_in.isoformat(), check_out.isoformat()):
        return error("These dates are already booked. Please choose other dates.", 409,
                     {"check_in": "Dates not available."})
    nights = (check_out - check_in).days
    total = nights * listing["price"]
    cur = db.execute(
        "INSERT INTO bookings (listing_id,customer_id,check_in,check_out,guests,total,status)"
        " VALUES (?,?,?,?,?,?,'confirmed')",
        (listing_id, g.user["id"], check_in.isoformat(), check_out.isoformat(), guests, total),
    )
    db.commit()
    return jsonify(message="Booking confirmed!", id=cur.lastrowid, nights=nights, total=total), 201


@app.get("/api/bookings")
@require_role("customer")
def my_bookings():
    rows = get_db().execute(
        "SELECT b.*, l.title, l.destination, l.type FROM bookings b JOIN listings l ON l.id=b.listing_id"
        " WHERE b.customer_id=? ORDER BY b.id DESC",
        (g.user["id"],),
    ).fetchall()
    return jsonify(bookings=[dict(r) for r in rows])


@app.post("/api/bookings/<int:booking_id>/cancel")
@require_role("customer")
def cancel_booking(booking_id):
    db = get_db()
    row = db.execute("SELECT * FROM bookings WHERE id=? AND customer_id=?",
                     (booking_id, g.user["id"])).fetchone()
    if not row:
        return error("Booking not found.", 404)
    if row["status"] != "confirmed":
        return error("Only confirmed bookings can be cancelled.", 409)
    db.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
    db.commit()
    return jsonify(message="Booking cancelled.")


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
