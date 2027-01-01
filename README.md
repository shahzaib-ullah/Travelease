# TravelEase - Online Travel Agency (Sprint 01 + Sprint 02, complete product)

Flask + SQLite + vanilla JavaScript. Three roles: customer, provider, admin.

## Run
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000 (the database is created and seeded on first start).

## Demo accounts
| Role | Email | Password |
|---|---|---|
| Customer | customer@travelease.com | customer123 |
| Customer 2 | sara@travelease.com | customer123 |
| Provider | provider@travelease.com | provider123 |
| Provider 2 | provider2@travelease.com | provider123 |
| Admin | admin@travelease.com | admin123 |

Test card for the simulated payment: 4242 4242 4242 4242, any future expiry, any CVV.
Coupons: WELCOME10, SAVE1000 (SUMMER2025 expired, STAFF50 inactive).

## Modules
Authentication, password reset, profile; listings and admin approval; search and filters; booking with coupons;
payment and refunds; reviews and ratings; wishlist; email notifications (in-app inbox); provider bookings,
earnings and reviews; admin dashboard, users (block/unblock, CRUD), payments, coupons, review moderation.

## Tests
    python -m unittest discover -s tests      (38 tests)

## Helper scripts (docs/tools)
make_wireframes.py, make_wireframes_s2.py, make_screens_s2.py (needs the server running and Playwright), make_burndown.py, make_burndown_s2.py.
