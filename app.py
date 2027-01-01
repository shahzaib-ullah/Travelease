"""TravelEase - Online Travel Agency
Complete product (Sprint 01 + Sprint 02):
  M1 Authentication (register, login, profile, password reset)
  M2 Listings and Search (provider CRUD, admin approval, search, wishlist)
  M3 Booking (book, cancel, provider bookings, email confirmation)
  M4 Payments (online payment, coupons, refunds, earnings)
  M5 Reviews and Admin (reviews, user management, dashboard)

Run:  python app.py        (then open http://127.0.0.1:5000)
"""
import os
import re
import secrets
import smtplib
import sqlite3
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("TRAVELEASE_DB", os.path.join(BASE_DIR, "travelease.db"))

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"), static_url_path="/static")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LISTING_TYPES = ("hotel", "package")
PAY_METHODS = ("card", "jazzcash", "easypaisa")
REFUND_DAYS = 2       # full refund when cancelled at least this many days before check-in
RATING_WEIGHT = 3     # the provider's starting rating counts like 3 reviews
RESET_MINUTES = 30    # password reset link lifetime
# Demo mode: e-mails are stored in the database (and shown in the Emails page). The reset link is
# also returned to the browser because no real mail server is attached. Set TRAVELEASE_DEMO=0 and
# SMTP_HOST (+ SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM) to send real e-mails.
DEMO_MODE = os.environ.get("TRAVELEASE_DEMO", "1") == "1"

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
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER REFERENCES bookings(id) ON DELETE SET NULL,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    type TEXT NOT NULL CHECK (type IN ('payment','refund')),
    method TEXT NOT NULL,
    amount REAL NOT NULL,
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS coupons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    discount_type TEXT NOT NULL CHECK (discount_type IN ('percent','fixed')),
    value REAL NOT NULL CHECK (value > 0),
    expires_on TEXT,
    max_uses INTEGER,
    used_count INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS wishlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    listing_id INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, listing_id)
);
CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    to_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS password_resets (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0
);
"""

# Columns added in Sprint 02. They are added to an existing Sprint 01 database automatically.
MIGRATIONS = [
    ("users", "blocked", "INTEGER NOT NULL DEFAULT 0"),
    ("users", "phone", "TEXT NOT NULL DEFAULT ''"),
    ("listings", "base_rating", "REAL"),
    ("listings", "review_count", "INTEGER NOT NULL DEFAULT 0"),
    ("bookings", "payment_status", "TEXT NOT NULL DEFAULT 'unpaid'"),
    ("bookings", "subtotal", "REAL"),
    ("bookings", "discount", "REAL NOT NULL DEFAULT 0"),
    ("bookings", "coupon_code", "TEXT NOT NULL DEFAULT ''"),
]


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


def days(n):
    """ISO date n days from today (used for seeded demo data)."""
    return (date.today() + timedelta(days=n)).isoformat()


def stamp(n):
    """Timestamp n days from now, in the format SQLite uses for created_at."""
    return (datetime.now() + timedelta(days=n)).strftime("%Y-%m-%d %H:%M:%S")


def migrate(db):
    """Adds the Sprint 02 columns to a database that was created in Sprint 01."""
    for table, column, ddl in MIGRATIONS:
        cols = [r[1] for r in db.execute(f"PRAGMA table_info({table})").fetchall()]
        if column not in cols:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
    db.execute("UPDATE listings SET base_rating = rating WHERE base_rating IS NULL")
    db.execute("UPDATE bookings SET subtotal = total WHERE subtotal IS NULL")


def recalc_rating(db, listing_id):
    """Listing rating = provider's starting rating (weight 3) blended with customer reviews."""
    base = db.execute("SELECT COALESCE(base_rating, 0) FROM listings WHERE id=?", (listing_id,)).fetchone()
    if not base:
        return
    n, total = db.execute("SELECT COUNT(*), COALESCE(SUM(rating),0) FROM reviews WHERE listing_id=?",
                          (listing_id,)).fetchone()
    base = base[0]
    if n == 0:
        rating = base
    elif base > 0:
        rating = (base * RATING_WEIGHT + total) / (RATING_WEIGHT + n)
    else:
        rating = total / n
    db.execute("UPDATE listings SET rating=?, review_count=? WHERE id=?", (round(rating, 1), n, listing_id))


def seed_sprint2(db):
    """Demo data for the Sprint 02 modules. Runs once, when there are no coupons yet."""
    if db.execute("SELECT COUNT(*) FROM coupons").fetchone()[0] > 0:
        return

    def uid(email):
        row = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        return row[0] if row else None

    for name, email, pw, role in [("Sara Khan", "sara@travelease.com", "customer123", "customer"),
                                  ("Karakoram Tours", "provider2@travelease.com", "provider123", "provider")]:
        if not uid(email):
            db.execute("INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
                       (name, email, generate_password_hash(pw), role))
    ali, sara, p2 = uid("customer@travelease.com"), uid("sara@travelease.com"), uid("provider2@travelease.com")

    extra = [
        ("Chitral Kalash Valley Tour", "Chitral", "package", 16000, 6, 4.5, "approved",
         "3-day cultural tour of the Kalash valleys with local guide, jeep transport and homestay."),
        ("Karachi Seaview Hotel", "Karachi", "hotel", 9500, 3, 4.0, "approved",
         "Sea-facing rooms near Clifton Beach with a pool, gym and airport shuttle."),
        ("Fairy Meadows Trek Package", "Fairy Meadows", "package", 20000, 6, 4.7, "approved",
         "3-day guided trek with Nanga Parbat views, jeep transfers, camping gear and meals included."),
        ("Quetta Orchard Lodge", "Quetta", "hotel", 5500, 4, 0, "pending",
         "Quiet lodge surrounded by fruit orchards (awaiting admin approval)."),
    ]
    for title, dest, typ, price, cap, rating, status, desc in extra:
        db.execute("INSERT INTO listings (provider_id,title,destination,type,price,capacity,rating,base_rating,"
                   "description,status) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (p2, title, dest, typ, price, cap, rating, rating, desc, status))

    for code, typ, value, expires, max_uses, active in [
        ("WELCOME10", "percent", 10, days(365), None, 1),
        ("SAVE1000", "fixed", 1000, days(90), 50, 1),
        ("SUMMER2025", "percent", 20, "2025-08-31", None, 1),
        ("STAFF50", "percent", 50, None, 5, 0),
    ]:
        db.execute("INSERT INTO coupons (code,discount_type,value,expires_on,max_uses,active) VALUES (?,?,?,?,?,?)",
                   (code, typ, value, expires, max_uses, active))

    def add_booking(customer, title, start, nights, guests, paid, method, made, review=None):
        listing = db.execute("SELECT id, price FROM listings WHERE title=?", (title,)).fetchone()
        total = nights * listing[1]
        cur = db.execute(
            "INSERT INTO bookings (listing_id,customer_id,check_in,check_out,guests,subtotal,discount,coupon_code,"
            "total,status,payment_status,created_at) VALUES (?,?,?,?,?,?,0,'',?,'confirmed',?,?)",
            (listing[0], customer, days(start), days(start + nights), guests, total, total,
             "paid" if paid else "unpaid", stamp(made)))
        bid = cur.lastrowid
        if paid:
            db.execute("INSERT INTO payments (booking_id,customer_id,type,method,amount,reference,created_at)"
                       " VALUES (?,?,'payment',?,?,?,?)",
                       (bid, customer, method, total, "PAY-" + secrets.token_hex(4).upper(), stamp(made)))
        if review:
            db.execute("INSERT INTO reviews (listing_id,booking_id,customer_id,rating,comment,created_at)"
                       " VALUES (?,?,?,?,?,?)", (listing[0], bid, customer, review[0], review[1], stamp(start + nights + 1)))
            recalc_rating(db, listing[0])
        return bid

    add_booking(sara, "Skardu Lakes Package", -60, 3, 4, True, "card", -70,
                (4, "Great guide and amazing views, but the drive is long. Book early."))
    add_booking(ali, "Hunza Serene Inn", -40, 3, 2, True, "card", -45,
                (5, "Beautiful rooms and very friendly staff. The Baltit Fort view was worth it."))
    add_booking(ali, "Murree Hills Resort", -20, 2, 3, True, "jazzcash", -25)
    add_booking(sara, "Lahore Heritage Stay", -10, 2, 2, True, "easypaisa", -15)
    add_booking(ali, "Naran Kaghan Adventure", 20, 3, 4, False, "", -1)
    add_booking(ali, "Swat Valley Tour", 30, 2, 5, True, "card", -2)

    for subject, body in [
        ("Booking confirmed - Naran Kaghan Adventure",
         "Dear Ali,\n\nYour booking is confirmed.\nTrip: Naran Kaghan Adventure\nPlease complete payment from "
         "My Bookings to secure your dates.\n\nTravelEase"),
        ("Welcome to TravelEase", "Dear Ali,\n\nThanks for joining TravelEase. Search a trip, book it and pay "
                                  "securely online.\n\nTravelEase"),
    ]:
        db.execute("INSERT INTO emails (user_id,to_email,subject,body) VALUES (?,?,?,?)",
                   (ali, "customer@travelease.com", subject, body))


def init_db(seed=True):
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    migrate(db)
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
    migrate(db)
    if seed:
        seed_sprint2(db)
    db.commit()
    db.close()


# --------------------------------------------------------------------- auth
def current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    row = get_db().execute(
        "SELECT u.id,u.name,u.email,u.role,u.phone FROM sessions s JOIN users u ON u.id=s.user_id"
        " WHERE s.token=? AND u.blocked=0",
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


# ------------------------------------------------------- e-mail, coupons, payments
def send_email(db, user_id, to_email, subject, body):
    """Saves the e-mail (shown in the Emails page) and sends it by SMTP when SMTP_HOST is configured."""
    db.execute("INSERT INTO emails (user_id,to_email,subject,body) VALUES (?,?,?,?)",
               (user_id, to_email, subject, body))
    host = os.environ.get("SMTP_HOST")
    if not host:
        return
    try:
        msg = EmailMessage()
        msg["From"] = os.environ.get("SMTP_FROM", "noreply@travelease.local")
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=10) as smtp:
            smtp.starttls()
            if os.environ.get("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            smtp.send_message(msg)
    except Exception as exc:  # a mail problem must never break a booking
        app.logger.warning("E-mail to %s was saved but not sent: %s", to_email, exc)


def apply_coupon(db, code, subtotal):
    """Returns (coupon_row, discount, error_message)."""
    row = db.execute("SELECT * FROM coupons WHERE UPPER(code)=UPPER(?)", (str(code).strip(),)).fetchone()
    if not row or not row["active"]:
        return None, 0, "Invalid coupon code."
    if row["expires_on"] and row["expires_on"] < date.today().isoformat():
        return None, 0, "This coupon has expired."
    if row["max_uses"] is not None and row["used_count"] >= row["max_uses"]:
        return None, 0, "This coupon has reached its usage limit."
    if row["discount_type"] == "percent":
        discount = round(subtotal * row["value"] / 100.0, 2)
    else:
        discount = min(float(row["value"]), float(subtotal))
    return row, discount, None


def luhn_ok(number):
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def valid_expiry(text):
    m = re.fullmatch(r"(0[1-9]|1[0-2])/(\d{2})", text)
    if not m:
        return False
    today = date.today()
    return (2000 + int(m.group(2)), int(m.group(1))) >= (today.year, today.month)


def refund_eligible(check_in_iso):
    return date.fromisoformat(check_in_iso) - date.today() >= timedelta(days=REFUND_DAYS)


def money(n):
    return f"PKR {float(n):,.0f}"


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
    if user["blocked"]:
        return error("Your account has been blocked. Please contact the administrator.", 403)
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions (token,user_id) VALUES (?,?)", (token, user["id"]))
    db.commit()
    return jsonify(token=token, user={"id": user["id"], "name": user["name"], "email": user["email"],
                                      "role": user["role"], "phone": user["phone"]})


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
    wished = set()
    user = current_user()
    if user and user["role"] == "customer":
        wished = {r[0] for r in db.execute("SELECT listing_id FROM wishlist WHERE customer_id=?", (user["id"],))}
    for r in rows:
        r["wishlisted"] = r["id"] in wished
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
    reviews = db.execute(
        "SELECT r.id, r.rating, r.comment, r.created_at, u.name AS customer_name FROM reviews r"
        " JOIN users u ON u.id=r.customer_id WHERE r.listing_id=? ORDER BY r.id DESC LIMIT 20", (listing_id,)
    ).fetchall()
    listing["reviews"] = [dict(r) for r in reviews]
    user = current_user()
    listing["wishlisted"] = bool(user and user["role"] == "customer" and db.execute(
        "SELECT 1 FROM wishlist WHERE customer_id=? AND listing_id=?", (user["id"], listing_id)).fetchone())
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
    owner = db.execute("SELECT u.id, u.email, l.title FROM listings l JOIN users u ON u.id=l.provider_id"
                       " WHERE l.id=?", (listing_id,)).fetchone()
    send_email(db, owner["id"], owner["email"], f"Your listing was {status}: {owner['title']}",
               f"Hello,\n\nYour listing \"{owner['title']}\" has been {status} by the administrator.\n\nTravelEase")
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
    subtotal = nights * listing["price"]
    discount, coupon_code = 0.0, ""
    raw_code = str(data.get("coupon_code", "")).strip()
    if raw_code:
        coupon, discount, msg = apply_coupon(db, raw_code, subtotal)
        if msg:
            return error(msg, 400, {"coupon_code": msg})
        coupon_code = coupon["code"]
        db.execute("UPDATE coupons SET used_count=used_count+1 WHERE id=?", (coupon["id"],))
    total = subtotal - discount
    cur = db.execute(
        "INSERT INTO bookings (listing_id,customer_id,check_in,check_out,guests,subtotal,discount,coupon_code,"
        "total,status,payment_status) VALUES (?,?,?,?,?,?,?,?,?,'confirmed','unpaid')",
        (listing_id, g.user["id"], check_in.isoformat(), check_out.isoformat(), guests,
         subtotal, discount, coupon_code, total),
    )
    booking_id = cur.lastrowid
    details = (f"Trip: {listing['title']} ({listing['destination']})\nDates: {check_in} to {check_out} "
               f"({nights} night(s))\nGuests: {guests}\nTotal: {money(total)}"
               + (f" (coupon {coupon_code} saved {money(discount)})" if coupon_code else ""))
    send_email(db, g.user["id"], g.user["email"], f"Booking confirmed - {listing['title']}",
               f"Dear {g.user['name']},\n\nYour booking #{booking_id} is confirmed.\n{details}\n\n"
               "Please complete the payment from My Bookings to secure your dates.\n\nTravelEase")
    provider = db.execute("SELECT id, email FROM users WHERE id=?", (listing["provider_id"],)).fetchone()
    send_email(db, provider["id"], provider["email"], f"New booking - {listing['title']}",
               f"You have a new booking #{booking_id} from {g.user['name']}.\n{details}\n\nTravelEase")
    db.commit()
    return jsonify(message="Booking confirmed! Please complete the payment to secure your dates.",
                   id=booking_id, nights=nights, subtotal=subtotal, discount=discount, total=total), 201


@app.get("/api/bookings")
@require_role("customer")
def my_bookings():
    rows = get_db().execute(
        "SELECT b.*, l.title, l.destination, l.type, r.id AS review_id FROM bookings b"
        " JOIN listings l ON l.id=b.listing_id LEFT JOIN reviews r ON r.booking_id=b.id"
        " WHERE b.customer_id=? ORDER BY b.id DESC",
        (g.user["id"],),
    ).fetchall()
    today = date.today().isoformat()
    out = []
    for r in rows:
        b = dict(r)
        active = b["status"] == "confirmed"
        b["completed"] = active and b["check_out"] <= today
        b["can_pay"] = active and b["payment_status"] == "unpaid" and b["check_out"] > today
        b["can_cancel"] = active and b["check_out"] > today
        b["refundable"] = b["can_cancel"] and b["payment_status"] == "paid" and refund_eligible(b["check_in"])
        b["can_review"] = b["completed"] and b["review_id"] is None
        out.append(b)
    return jsonify(bookings=out, refund_days=REFUND_DAYS)


@app.post("/api/bookings/<int:booking_id>/cancel")
@require_role("customer")
def cancel_booking(booking_id):
    db = get_db()
    row = db.execute("SELECT b.*, l.title FROM bookings b JOIN listings l ON l.id=b.listing_id"
                     " WHERE b.id=? AND b.customer_id=?", (booking_id, g.user["id"])).fetchone()
    if not row:
        return error("Booking not found.", 404)
    if row["status"] != "confirmed":
        return error("Only confirmed bookings can be cancelled.", 409)
    if row["check_out"] <= date.today().isoformat():
        return error("Completed trips cannot be cancelled.", 409)
    db.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
    if row["coupon_code"]:
        db.execute("UPDATE coupons SET used_count=MAX(used_count-1,0) WHERE code=?", (row["coupon_code"],))
    message, refund = "Booking cancelled.", 0
    if row["payment_status"] == "paid":
        if refund_eligible(row["check_in"]):
            refund = row["total"]
            last = db.execute("SELECT method FROM payments WHERE booking_id=? AND type='payment' ORDER BY id DESC",
                              (booking_id,)).fetchone()
            db.execute("INSERT INTO payments (booking_id,customer_id,type,method,amount,reference)"
                       " VALUES (?,?,'refund',?,?,?)",
                       (booking_id, g.user["id"], last[0] if last else "card", refund,
                        "RF-" + secrets.token_hex(4).upper()))
            db.execute("UPDATE bookings SET payment_status='refunded' WHERE id=?", (booking_id,))
            message = f"Booking cancelled. A refund of {money(refund)} has been issued."
            send_email(db, g.user["id"], g.user["email"], f"Refund issued - {row['title']}",
                       f"Dear {g.user['name']},\n\nYour booking #{booking_id} was cancelled and {money(refund)} "
                       "has been refunded to your original payment method.\n\nTravelEase")
        else:
            message = (f"Booking cancelled. No refund is due because the check-in date is less than "
                       f"{REFUND_DAYS} days away.")
    db.commit()
    return jsonify(message=message, refund=refund)


@app.delete("/api/bookings/<int:booking_id>")
@require_role("customer")
def delete_booking(booking_id):
    db = get_db()
    row = db.execute("SELECT * FROM bookings WHERE id=? AND customer_id=?", (booking_id, g.user["id"])).fetchone()
    if not row:
        return error("Booking not found.", 404)
    if row["status"] != "cancelled":
        return error("Only cancelled bookings can be removed from your list.", 409)
    if row["payment_status"] != "unpaid":
        return error("This booking has payment records, so it is kept in your history.", 409)
    db.execute("DELETE FROM bookings WHERE id=?", (booking_id,))
    db.commit()
    return jsonify(message="Booking removed from your list.")


# ================================================================ SPRINT 02
# ---- payments (simulated gateway: no real money moves and card numbers are never stored)
@app.post("/api/coupons/check")
@require_role("customer")
def check_coupon():
    data = request.get_json(silent=True) or {}
    code = str(data.get("code", "")).strip()
    try:
        subtotal = float(data.get("subtotal"))
    except (TypeError, ValueError):
        subtotal = 0.0
    if not code:
        return error("Enter a coupon code.", 400, {"coupon_code": "Enter a coupon code."})
    coupon, discount, msg = apply_coupon(get_db(), code, subtotal)
    if msg:
        return error(msg, 400, {"coupon_code": msg})
    return jsonify(code=coupon["code"], discount=discount, total=subtotal - discount,
                   message=f"Coupon applied: you save {money(discount)}.")


@app.post("/api/bookings/<int:booking_id>/pay")
@require_role("customer")
def pay_booking(booking_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    b = db.execute("SELECT b.*, l.title FROM bookings b JOIN listings l ON l.id=b.listing_id"
                   " WHERE b.id=? AND b.customer_id=?", (booking_id, g.user["id"])).fetchone()
    if not b:
        return error("Booking not found.", 404)
    if b["status"] != "confirmed":
        return error("Only active bookings can be paid.", 409)
    if b["payment_status"] == "paid":
        return error("This booking is already paid.", 409)
    if b["check_out"] <= date.today().isoformat():
        return error("This trip is already over.", 409)
    method = str(data.get("method", "")).strip().lower()
    errors, detail = {}, ""
    if method not in PAY_METHODS:
        errors["method"] = "Choose a payment method."
    elif method == "card":
        number = re.sub(r"[\s-]", "", str(data.get("card_number", "")))
        if not (number.isdigit() and len(number) == 16 and luhn_ok(number)):
            errors["card_number"] = "Enter a valid 16-digit card number."
        if not valid_expiry(str(data.get("expiry", "")).strip()):
            errors["expiry"] = "Enter a valid future expiry date (MM/YY)."
        cvv = str(data.get("cvv", "")).strip()
        if not (cvv.isdigit() and len(cvv) in (3, 4)):
            errors["cvv"] = "CVV must be 3 or 4 digits."
        if len(str(data.get("card_name", "")).strip()) < 2:
            errors["card_name"] = "Enter the name on the card."
        detail = "card ending " + number[-4:]
    else:
        wallet = re.sub(r"[\s-]", "", str(data.get("wallet_number", "")))
        if not re.fullmatch(r"03\d{9}", wallet):
            errors["wallet_number"] = "Enter a valid mobile number such as 03001234567."
        detail = f"{method} account {wallet[:4]}***{wallet[-3:]}"
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    reference = "PAY-" + secrets.token_hex(4).upper()
    db.execute("INSERT INTO payments (booking_id,customer_id,type,method,amount,reference) VALUES (?,?,'payment',?,?,?)",
               (booking_id, g.user["id"], method, b["total"], reference))
    db.execute("UPDATE bookings SET payment_status='paid' WHERE id=?", (booking_id,))
    send_email(db, g.user["id"], g.user["email"], f"Payment receipt - {b['title']}",
               f"Dear {g.user['name']},\n\nWe received {money(b['total'])} for booking #{booking_id} ({b['title']}) "
               f"using {detail}.\nReference: {reference}\n\nTravelEase")
    db.commit()
    return jsonify(message="Payment successful. Your booking is paid.", reference=reference, amount=b["total"])


@app.get("/api/payments")
@require_role("customer", "provider", "admin")
def list_payments():
    role, db = g.user["role"], get_db()
    sql = ("SELECT p.*, u.name AS customer_name, l.title AS listing_title FROM payments p"
           " JOIN users u ON u.id=p.customer_id LEFT JOIN bookings b ON b.id=p.booking_id"
           " LEFT JOIN listings l ON l.id=b.listing_id")
    if role == "customer":
        rows = db.execute(sql + " WHERE p.customer_id=? ORDER BY p.id DESC", (g.user["id"],)).fetchall()
    elif role == "provider":
        rows = db.execute(sql + " WHERE l.provider_id=? ORDER BY p.id DESC", (g.user["id"],)).fetchall()
    else:
        rows = db.execute(sql + " ORDER BY p.id DESC").fetchall()
    items = [dict(r) for r in rows]
    paid = sum(i["amount"] for i in items if i["type"] == "payment")
    refunded = sum(i["amount"] for i in items if i["type"] == "refund")
    return jsonify(payments=items, summary={"paid": paid, "refunded": refunded, "net": paid - refunded})


# ---- coupons (admin CRUD)
def validate_coupon(db, data, creating, coupon_id=None):
    errors = {}
    code = str(data.get("code", "")).strip().upper()
    if not re.fullmatch(r"[A-Z0-9_-]{3,20}", code):
        errors["code"] = "Code must be 3-20 letters, numbers, - or _."
    elif db.execute("SELECT 1 FROM coupons WHERE code=? AND id IS NOT ?", (code, coupon_id)).fetchone():
        errors["code"] = "This code already exists."
    typ = str(data.get("discount_type", "")).strip().lower()
    if typ not in ("percent", "fixed"):
        errors["discount_type"] = "Choose percent or fixed amount."
    try:
        value = float(data.get("value"))
        if value <= 0 or (typ == "percent" and value > 100):
            raise ValueError
    except (TypeError, ValueError):
        value = None
        errors["value"] = "Percent must be 1-100; a fixed amount must be above 0."
    expires = str(data.get("expires_on") or "").strip()
    if expires:
        d = parse_date(expires)
        if not d:
            errors["expires_on"] = "Enter a valid date."
        elif creating and d < date.today():
            errors["expires_on"] = "Expiry date cannot be in the past."
    max_uses = str(data.get("max_uses") or "").strip()
    if max_uses:
        try:
            max_uses = int(max_uses)
            if max_uses <= 0:
                raise ValueError
        except ValueError:
            errors["max_uses"] = "Usage limit must be a whole number above 0."
    clean = dict(code=code, discount_type=typ, value=value, expires_on=expires or None,
                 max_uses=max_uses if max_uses != "" else None, active=1 if data.get("active", True) else 0)
    return clean, errors


@app.get("/api/admin/coupons")
@require_role("admin")
def list_coupons():
    rows = get_db().execute("SELECT * FROM coupons ORDER BY id DESC").fetchall()
    return jsonify(coupons=[dict(r) for r in rows])


@app.post("/api/admin/coupons")
@require_role("admin")
def create_coupon():
    db = get_db()
    clean, errors = validate_coupon(db, request.get_json(silent=True) or {}, True)
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    cur = db.execute("INSERT INTO coupons (code,discount_type,value,expires_on,max_uses,active) VALUES (?,?,?,?,?,?)",
                     (clean["code"], clean["discount_type"], clean["value"], clean["expires_on"],
                      clean["max_uses"], clean["active"]))
    db.commit()
    return jsonify(message="Coupon created.", id=cur.lastrowid), 201


@app.put("/api/admin/coupons/<int:coupon_id>")
@require_role("admin")
def update_coupon(coupon_id):
    db = get_db()
    if not db.execute("SELECT 1 FROM coupons WHERE id=?", (coupon_id,)).fetchone():
        return error("Coupon not found.", 404)
    clean, errors = validate_coupon(db, request.get_json(silent=True) or {}, False, coupon_id)
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db.execute("UPDATE coupons SET code=?,discount_type=?,value=?,expires_on=?,max_uses=?,active=? WHERE id=?",
               (clean["code"], clean["discount_type"], clean["value"], clean["expires_on"],
                clean["max_uses"], clean["active"], coupon_id))
    db.commit()
    return jsonify(message="Coupon updated.")


@app.delete("/api/admin/coupons/<int:coupon_id>")
@require_role("admin")
def delete_coupon(coupon_id):
    db = get_db()
    if not db.execute("SELECT 1 FROM coupons WHERE id=?", (coupon_id,)).fetchone():
        return error("Coupon not found.", 404)
    db.execute("DELETE FROM coupons WHERE id=?", (coupon_id,))
    db.commit()
    return jsonify(message="Coupon deleted.")


# ---- reviews
def validate_review(data):
    errors = {}
    try:
        rating = int(data.get("rating"))
        if not 1 <= rating <= 5:
            raise ValueError
    except (TypeError, ValueError):
        rating = None
        errors["rating"] = "Choose a rating from 1 to 5 stars."
    comment = str(data.get("comment", "")).strip()
    if len(comment) < 3:
        errors["comment"] = "Please write a short comment (at least 3 characters)."
    elif len(comment) > 500:
        errors["comment"] = "Comment must be 500 characters or fewer."
    return rating, comment, errors


@app.get("/api/listings/<int:listing_id>/reviews")
def listing_reviews(listing_id):
    rows = get_db().execute(
        "SELECT r.id, r.rating, r.comment, r.created_at, u.name AS customer_name FROM reviews r"
        " JOIN users u ON u.id=r.customer_id WHERE r.listing_id=? ORDER BY r.id DESC", (listing_id,)).fetchall()
    return jsonify(reviews=[dict(r) for r in rows])


@app.post("/api/reviews")
@require_role("customer")
def create_review():
    data = request.get_json(silent=True) or {}
    try:
        booking_id = int(data.get("booking_id"))
    except (TypeError, ValueError):
        return error("Booking is required.", 400)
    db = get_db()
    b = db.execute("SELECT * FROM bookings WHERE id=? AND customer_id=?", (booking_id, g.user["id"])).fetchone()
    if not b:
        return error("Booking not found.", 404)
    if b["status"] != "confirmed" or b["check_out"] > date.today().isoformat():
        return error("You can review a trip only after it is completed.", 409)
    if db.execute("SELECT 1 FROM reviews WHERE booking_id=?", (booking_id,)).fetchone():
        return error("You have already reviewed this trip.", 409)
    rating, comment, errors = validate_review(data)
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    cur = db.execute("INSERT INTO reviews (listing_id,booking_id,customer_id,rating,comment) VALUES (?,?,?,?,?)",
                     (b["listing_id"], booking_id, g.user["id"], rating, comment))
    recalc_rating(db, b["listing_id"])
    db.commit()
    return jsonify(message="Thank you! Your review has been published.", id=cur.lastrowid), 201


@app.put("/api/reviews/<int:review_id>")
@require_role("customer")
def update_review(review_id):
    db = get_db()
    r = db.execute("SELECT * FROM reviews WHERE id=? AND customer_id=?", (review_id, g.user["id"])).fetchone()
    if not r:
        return error("Review not found.", 404)
    rating, comment, errors = validate_review(request.get_json(silent=True) or {})
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db.execute("UPDATE reviews SET rating=?, comment=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
               (rating, comment, review_id))
    recalc_rating(db, r["listing_id"])
    db.commit()
    return jsonify(message="Review updated.")


@app.delete("/api/reviews/<int:review_id>")
@require_role("customer", "admin")
def delete_review(review_id):
    db = get_db()
    r = db.execute("SELECT * FROM reviews WHERE id=?", (review_id,)).fetchone()
    if not r or (g.user["role"] == "customer" and r["customer_id"] != g.user["id"]):
        return error("Review not found.", 404)
    db.execute("DELETE FROM reviews WHERE id=?", (review_id,))
    recalc_rating(db, r["listing_id"])
    db.commit()
    return jsonify(message="Review deleted.")


REVIEW_SQL = ("SELECT r.*, l.title AS listing_title, u.name AS customer_name FROM reviews r"
              " JOIN listings l ON l.id=r.listing_id JOIN users u ON u.id=r.customer_id")


@app.get("/api/my/reviews")
@require_role("customer")
def my_reviews():
    rows = get_db().execute(REVIEW_SQL + " WHERE r.customer_id=? ORDER BY r.id DESC", (g.user["id"],)).fetchall()
    return jsonify(reviews=[dict(r) for r in rows])


@app.get("/api/provider/reviews")
@require_role("provider")
def provider_reviews():
    rows = get_db().execute(REVIEW_SQL + " WHERE l.provider_id=? ORDER BY r.id DESC", (g.user["id"],)).fetchall()
    return jsonify(reviews=[dict(r) for r in rows])


@app.get("/api/admin/reviews")
@require_role("admin")
def admin_reviews():
    rows = get_db().execute(REVIEW_SQL + " ORDER BY r.id DESC").fetchall()
    return jsonify(reviews=[dict(r) for r in rows])


# ---- wishlist
@app.get("/api/wishlist")
@require_role("customer")
def get_wishlist():
    rows = get_db().execute(
        "SELECT l.*, u.name AS provider_name, w.created_at AS saved_at FROM wishlist w"
        " JOIN listings l ON l.id=w.listing_id JOIN users u ON u.id=l.provider_id"
        " WHERE w.customer_id=? ORDER BY w.id DESC", (g.user["id"],)).fetchall()
    return jsonify(listings=[dict(r, wishlisted=True) for r in rows])


@app.post("/api/wishlist")
@require_role("customer")
def add_wishlist():
    data = request.get_json(silent=True) or {}
    try:
        listing_id = int(data.get("listing_id"))
    except (TypeError, ValueError):
        return error("Listing is required.", 400)
    db = get_db()
    if not db.execute("SELECT 1 FROM listings WHERE id=? AND status='approved'", (listing_id,)).fetchone():
        return error("Listing not found.", 404)
    if db.execute("SELECT 1 FROM wishlist WHERE customer_id=? AND listing_id=?", (g.user["id"], listing_id)).fetchone():
        return error("Already in your wishlist.", 409)
    db.execute("INSERT INTO wishlist (customer_id,listing_id) VALUES (?,?)", (g.user["id"], listing_id))
    db.commit()
    return jsonify(message="Added to your wishlist."), 201


@app.delete("/api/wishlist/<int:listing_id>")
@require_role("customer")
def remove_wishlist(listing_id):
    db = get_db()
    cur = db.execute("DELETE FROM wishlist WHERE customer_id=? AND listing_id=?", (g.user["id"], listing_id))
    db.commit()
    if cur.rowcount == 0:
        return error("This trip is not in your wishlist.", 404)
    return jsonify(message="Removed from your wishlist.")


# ---- provider: bookings and earnings
@app.get("/api/provider/bookings")
@require_role("provider")
def provider_bookings():
    db = get_db()
    rows = db.execute(
        "SELECT b.*, l.title, l.destination, u.name AS customer_name, u.email AS customer_email FROM bookings b"
        " JOIN listings l ON l.id=b.listing_id JOIN users u ON u.id=b.customer_id"
        " WHERE l.provider_id=? ORDER BY b.check_in DESC", (g.user["id"],)).fetchall()
    pay = db.execute(
        "SELECT p.type, COALESCE(SUM(p.amount),0) FROM payments p JOIN bookings b ON b.id=p.booking_id"
        " JOIN listings l ON l.id=b.listing_id WHERE l.provider_id=? GROUP BY p.type", (g.user["id"],)).fetchall()
    sums = {r[0]: r[1] for r in pay}
    bookings = [dict(r) for r in rows]
    active = [b for b in bookings if b["status"] == "confirmed"]
    return jsonify(bookings=bookings, summary={
        "total_bookings": len(bookings), "active": len(active),
        "cancelled": len(bookings) - len(active),
        "awaiting_payment": len([b for b in active if b["payment_status"] == "unpaid"]),
        "earned": sums.get("payment", 0), "refunded": sums.get("refund", 0),
        "net": sums.get("payment", 0) - sums.get("refund", 0)})


# ---- admin: users
def user_row(r):
    d = dict(r)
    d.pop("password_hash", None)
    return d


@app.get("/api/admin/users")
@require_role("admin")
def admin_users():
    q = request.args.get("q", "").strip().lower()
    role = request.args.get("role", "").strip().lower()
    sql = ("SELECT u.id,u.name,u.email,u.role,u.phone,u.blocked,u.created_at,"
           " (SELECT COUNT(*) FROM bookings b WHERE b.customer_id=u.id) AS bookings,"
           " (SELECT COUNT(*) FROM listings l WHERE l.provider_id=u.id) AS listings FROM users u WHERE 1=1")
    params = []
    if q:
        sql += " AND (LOWER(u.name) LIKE ? OR LOWER(u.email) LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if role in ("customer", "provider", "admin"):
        sql += " AND u.role=?"
        params.append(role)
    rows = get_db().execute(sql + " ORDER BY u.id", params).fetchall()
    return jsonify(users=[dict(r) for r in rows])


def validate_user(db, data, creating, user_id=None):
    errors = {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    role = str(data.get("role", "")).strip().lower()
    password = str(data.get("password", ""))
    if not name:
        errors["name"] = "Name is required."
    if not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address."
    elif db.execute("SELECT 1 FROM users WHERE email=? AND id IS NOT ?", (email, user_id)).fetchone():
        errors["email"] = "Email already registered."
    if role not in ("customer", "provider", "admin"):
        errors["role"] = "Choose a role."
    if (creating or password) and len(password) < 6:
        errors["password"] = "Password must be at least 6 characters."
    return dict(name=name, email=email, role=role, password=password), errors


@app.post("/api/admin/users")
@require_role("admin")
def admin_create_user():
    db = get_db()
    clean, errors = validate_user(db, request.get_json(silent=True) or {}, True)
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    cur = db.execute("INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
                     (clean["name"], clean["email"], generate_password_hash(clean["password"]), clean["role"]))
    db.commit()
    return jsonify(message="User created.", id=cur.lastrowid), 201


@app.put("/api/admin/users/<int:user_id>")
@require_role("admin")
def admin_update_user(user_id):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not target:
        return error("User not found.", 404)
    clean, errors = validate_user(db, request.get_json(silent=True) or {}, False, user_id)
    if not errors and user_id == g.user["id"] and clean["role"] != "admin":
        errors["role"] = "You cannot remove your own admin role."
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db.execute("UPDATE users SET name=?, email=?, role=? WHERE id=?",
               (clean["name"], clean["email"], clean["role"], user_id))
    if clean["password"]:
        db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(clean["password"]), user_id))
        db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    db.commit()
    return jsonify(message="User updated.")


def set_blocked(user_id, blocked):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not target:
        return error("User not found.", 404)
    if target["role"] == "admin":
        return error("Administrator accounts cannot be blocked.", 409)
    db.execute("UPDATE users SET blocked=? WHERE id=?", (1 if blocked else 0, user_id))
    if blocked:
        db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    db.commit()
    return jsonify(message="User blocked." if blocked else "User unblocked.")


@app.post("/api/admin/users/<int:user_id>/block")
@require_role("admin")
def block_user(user_id):
    return set_blocked(user_id, True)


@app.post("/api/admin/users/<int:user_id>/unblock")
@require_role("admin")
def unblock_user(user_id):
    return set_blocked(user_id, False)


@app.delete("/api/admin/users/<int:user_id>")
@require_role("admin")
def admin_delete_user(user_id):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not target:
        return error("User not found.", 404)
    if target["role"] == "admin":
        return error("Administrator accounts cannot be deleted.", 409)
    used = db.execute(
        "SELECT (SELECT COUNT(*) FROM listings WHERE provider_id=?) + (SELECT COUNT(*) FROM bookings WHERE customer_id=?)"
        " + (SELECT COUNT(*) FROM reviews WHERE customer_id=?) + (SELECT COUNT(*) FROM payments WHERE customer_id=?)",
        (user_id, user_id, user_id, user_id)).fetchone()[0]
    if used:
        return error("This user has listings, bookings or payments. Block the account instead of deleting it.", 409)
    for sql in ("DELETE FROM sessions WHERE user_id=?", "DELETE FROM emails WHERE user_id=?",
                "DELETE FROM password_resets WHERE user_id=?", "DELETE FROM wishlist WHERE customer_id=?"):
        db.execute(sql, (user_id,))
    db.execute("DELETE FROM users WHERE id=?", (user_id,))
    db.commit()
    return jsonify(message="User deleted.")


# ---- admin: dashboard
@app.get("/api/admin/dashboard")
@require_role("admin")
def admin_dashboard():
    db = get_db()
    one = lambda sql, *a: db.execute(sql, a).fetchone()[0]  # noqa: E731
    users = {r[0]: r[1] for r in db.execute("SELECT role, COUNT(*) FROM users GROUP BY role")}
    listings = {r[0]: r[1] for r in db.execute("SELECT status, COUNT(*) FROM listings GROUP BY status")}
    gross = one("SELECT COALESCE(SUM(amount),0) FROM payments WHERE type='payment'")
    refunds = one("SELECT COALESCE(SUM(amount),0) FROM payments WHERE type='refund'")
    top = db.execute(
        "SELECT l.destination, COUNT(*) AS bookings, COALESCE(SUM(b.total),0) AS revenue FROM bookings b"
        " JOIN listings l ON l.id=b.listing_id WHERE b.status='confirmed' GROUP BY l.destination"
        " ORDER BY bookings DESC, revenue DESC LIMIT 5").fetchall()
    monthly = db.execute(
        "SELECT substr(created_at,1,7) AS month, COUNT(*) AS bookings, COALESCE(SUM(total),0) AS value"
        " FROM bookings WHERE status='confirmed' GROUP BY month ORDER BY month DESC LIMIT 6").fetchall()
    recent = db.execute(
        "SELECT b.id, b.total, b.status, b.payment_status, b.created_at, l.title, u.name AS customer_name"
        " FROM bookings b JOIN listings l ON l.id=b.listing_id JOIN users u ON u.id=b.customer_id"
        " ORDER BY b.id DESC LIMIT 6").fetchall()
    return jsonify(
        users={"customer": users.get("customer", 0), "provider": users.get("provider", 0),
               "admin": users.get("admin", 0), "blocked": one("SELECT COUNT(*) FROM users WHERE blocked=1")},
        listings={"approved": listings.get("approved", 0), "pending": listings.get("pending", 0),
                  "rejected": listings.get("rejected", 0)},
        bookings={"total": one("SELECT COUNT(*) FROM bookings"),
                  "active": one("SELECT COUNT(*) FROM bookings WHERE status='confirmed'"),
                  "cancelled": one("SELECT COUNT(*) FROM bookings WHERE status='cancelled'"),
                  "awaiting_payment": one("SELECT COUNT(*) FROM bookings WHERE status='confirmed' AND payment_status='unpaid'")},
        revenue={"gross": gross, "refunds": refunds, "net": gross - refunds},
        reviews={"count": one("SELECT COUNT(*) FROM reviews"),
                 "average": round(one("SELECT COALESCE(AVG(rating),0) FROM reviews"), 1)},
        top_destinations=[dict(r) for r in top],
        monthly=[dict(r) for r in reversed(monthly)],
        recent=[dict(r) for r in recent])


# ---- e-mails (the in-app inbox of notifications)
@app.get("/api/emails")
@require_role()
def my_emails():
    rows = get_db().execute("SELECT * FROM emails WHERE user_id=? ORDER BY id DESC LIMIT 100",
                            (g.user["id"],)).fetchall()
    return jsonify(emails=[dict(r) for r in rows], demo_mode=DEMO_MODE)


@app.delete("/api/emails/<int:email_id>")
@require_role()
def delete_email(email_id):
    db = get_db()
    cur = db.execute("DELETE FROM emails WHERE id=? AND user_id=?", (email_id, g.user["id"]))
    db.commit()
    if cur.rowcount == 0:
        return error("Email not found.", 404)
    return jsonify(message="Email deleted.")


# ---- profile and password
@app.put("/api/me")
@require_role()
def update_profile():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    errors = {}
    if not name:
        errors["name"] = "Name is required."
    if phone and not re.fullmatch(r"03\d{9}", phone):
        errors["phone"] = "Enter a mobile number such as 03001234567 or leave it empty."
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db = get_db()
    db.execute("UPDATE users SET name=?, phone=? WHERE id=?", (name, phone, g.user["id"]))
    db.commit()
    return jsonify(message="Profile updated.", user=dict(g.user, name=name, phone=phone))


@app.post("/api/me/password")
@require_role()
def change_password():
    data = request.get_json(silent=True) or {}
    current, new = str(data.get("current_password", "")), str(data.get("new_password", ""))
    db = get_db()
    row = db.execute("SELECT password_hash FROM users WHERE id=?", (g.user["id"],)).fetchone()
    errors = {}
    if not check_password_hash(row["password_hash"], current):
        errors["current_password"] = "Current password is incorrect."
    if len(new) < 6:
        errors["new_password"] = "New password must be at least 6 characters."
    elif new == current:
        errors["new_password"] = "New password must be different from the current one."
    if errors:
        return error("Please fix the highlighted fields.", 400, errors)
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new), g.user["id"]))
    db.commit()
    return jsonify(message="Password changed.")


# ---- forgot / reset password
@app.post("/api/forgot-password")
def forgot_password():
    email = str((request.get_json(silent=True) or {}).get("email", "")).strip().lower()
    if not EMAIL_RE.match(email):
        return error("Enter a valid email address.", 400, {"email": "Enter a valid email address."})
    db = get_db()
    reply = {"message": "If this email is registered, a password reset link has been sent."}
    user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if user and not user["blocked"]:
        token = secrets.token_urlsafe(24)
        expires = (datetime.now() + timedelta(minutes=RESET_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
        db.execute("INSERT INTO password_resets (token,user_id,expires_at) VALUES (?,?,?)", (token, user["id"], expires))
        link = request.host_url.rstrip("/") + "/#/reset?token=" + token
        send_email(db, user["id"], user["email"], "Reset your TravelEase password",
                   f"Hello {user['name']},\n\nOpen this link to choose a new password (valid for "
                   f"{RESET_MINUTES} minutes):\n{link}\n\nIf you did not ask for this, ignore this email.\n\nTravelEase")
        db.commit()
        if DEMO_MODE:
            reply["demo_link"] = "#/reset?token=" + token
    return jsonify(reply)


@app.post("/api/reset-password")
def reset_password():
    data = request.get_json(silent=True) or {}
    token, password = str(data.get("token", "")), str(data.get("password", ""))
    if len(password) < 6:
        return error("Password must be at least 6 characters.", 400, {"password": "Password must be at least 6 characters."})
    db = get_db()
    row = db.execute("SELECT * FROM password_resets WHERE token=?", (token,)).fetchone()
    if not row or row["used"]:
        return error("This reset link is invalid or has already been used.", 400)
    if row["expires_at"] < datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        return error("This reset link has expired. Please request a new one.", 400)
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), row["user_id"]))
    db.execute("UPDATE password_resets SET used=1 WHERE token=?", (token,))
    db.execute("DELETE FROM sessions WHERE user_id=?", (row["user_id"],))
    db.commit()
    return jsonify(message="Password changed. You can now log in with your new password.")


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
