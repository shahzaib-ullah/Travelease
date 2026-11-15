# TravelEase - Online Travel Agency (Sprint 01)

Scrum semester project, Iteration 01 / Sprint 01. A partial working product with three roles
(Customer, Provider, Admin) and three modules (Authentication, Listings and Search, Booking).

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. The database (`travelease.db`) is created and seeded on first run.
Delete that file to reset the demo data.

## Demo accounts

| Role | Email | Password |
| --- | --- | --- |
| Customer | customer@travelease.com | customer123 |
| Provider | provider@travelease.com | provider123 |
| Admin | admin@travelease.com | admin123 |

## Run the tests

```bash
python -m unittest discover -s tests -v
```

16 tests cover FR-AUTH-01..04, FR-LST-01..04, FR-SRCH-01..04 and FR-BKG-01..04.

## Project structure

```
app.py                  Flask backend, REST API, SQLite schema and seed data
static/                 Frontend (index.html, style.css, app.js)
tests/test_api.py       Automated API tests
docs/wireframes/        10 low-fidelity wireframes with design-principle notes
docs/screenshots/       10 screenshots of the running app
docs/burndown/          Burn-down charts for Day 1, 3, 5, 7, 10 and the full sprint (SAMPLE data)
docs/tools/             Scripts that generate the wireframes and burn-down charts
submission/             Documents to submit (DOCX + PDF), START_HERE plan, viva notes, Trello card lists
```

## Sprint 01 stories implemented

US-01 Register, US-02 Login/Logout, US-03 Add listing, US-04 Edit/Delete listing,
US-05 Admin approve/reject, US-06 Search by destination and dates, US-07 Filter by price and rating,
US-08 Listing details, US-09 Book a trip, US-10 View and cancel bookings.

## Demo video script (about 3 minutes)

1. Show the Trello board and the sprint goal (20 s).
2. Register a new customer and show a validation error, then log in (30 s).
3. Search "hunza" with dates, apply price and rating filters, open the details page (40 s).
4. Book the trip, show the overlap error by booking the same dates again, open My Bookings, cancel (40 s).
5. Log in as provider, add a listing, show it as Pending (30 s).
6. Log in as admin, approve it, then search for it as a customer (30 s).
7. Run the unit tests in the terminal (10 s).

## Notes

- Payment is simulated in Sprint 01; online payment is planned for Iteration 02.
- The burn-down numbers in `docs/burndown/` are sample data. Replace `ACTUAL` in
  `docs/tools/make_burndown.py` with your real Trello numbers and re-run it.
