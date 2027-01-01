"""Generates the low-fidelity wireframes (PNG) with design-principle annotations.
Run: python docs/tools/make_wireframes.py   (needs Pillow + matplotlib for the font)
"""
import os
import matplotlib
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wireframes")
os.makedirs(OUT, exist_ok=True)
FONT = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans.ttf")
BOLD = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
f = lambda s, b=False: ImageFont.truetype(BOLD if b else FONT, s)  # noqa: E731

W, H, WF_W = 1180, 720, 800
INK, PAPER, GREY, LIGHT, ACC, RED = "#333333", "#fbfbf8", "#9a9a9a", "#ececec", "#e0782b", "#c0392b"


class Sheet:
    def __init__(self, title, subtitle):
        self.img = Image.new("RGB", (W, H), "#ffffff")
        self.d = ImageDraw.Draw(self.img)
        d = self.d
        d.rectangle([0, 0, W, 46], fill="#2f3e46")
        d.text((18, 11), title, font=f(18, True), fill="#ffffff")
        d.text((W - 18, 14), "Low-fidelity wireframe", font=f(13), fill="#cfd8dc", anchor="ra")
        d.rectangle([20, 62, WF_W, H - 20], fill=PAPER, outline=INK, width=2)  # screen
        d.text((WF_W + 24, 62), "Design principles applied", font=f(15, True), fill=INK)
        d.line([WF_W + 24, 86, W - 20, 86], fill=GREY)
        self.note_y = 98
        self.sub = subtitle

    # primitives (coordinates relative to the screen frame)
    def X(self, x): return 20 + x
    def Y(self, y): return 62 + y

    def box(self, x, y, w, h, label="", fill="#ffffff", outline=INK, size=12, bold=False, anchor="mm", color=INK, dash=False):
        x0, y0 = self.X(x), self.Y(y)
        self.d.rectangle([x0, y0, x0 + w, y0 + h], fill=fill, outline=outline, width=2 if not dash else 1)
        if label:
            if anchor == "mm":
                self.d.text((x0 + w / 2, y0 + h / 2), label, font=f(size, bold), fill=color, anchor="mm")
            else:
                self.d.text((x0 + 8, y0 + h / 2), label, font=f(size, bold), fill=color, anchor="lm")

    def placeholder(self, x, y, w, h, label="image"):
        self.box(x, y, w, h, "", fill=LIGHT)
        x0, y0 = self.X(x), self.Y(y)
        self.d.line([x0, y0, x0 + w, y0 + h], fill=GREY)
        self.d.line([x0, y0 + h, x0 + w, y0], fill=GREY)
        self.d.text((x0 + w / 2, y0 + h / 2), label, font=f(11), fill=INK, anchor="mm")

    def text(self, x, y, s, size=13, bold=False, color=INK, anchor="la"):
        self.d.text((self.X(x), self.Y(y)), s, font=f(size, bold), fill=color, anchor=anchor)

    def button(self, x, y, w, h, s, primary=True, danger=False):
        fill = "#d9d9d9" if primary else "#ffffff"
        self.box(x, y, w, h, s, fill=RED if danger else fill, color="#ffffff" if danger else INK, bold=True, size=12)

    def field(self, x, y, w, label, value="", error=""):
        self.text(x, y, label, 11, True)
        self.box(x, y + 16, w, 28, value, fill="#ffffff", anchor="lm", size=11, color=GREY, outline=RED if error else INK)
        if error:
            self.text(x, y + 47, error, 10, False, RED)

    def navbar(self, items, who=None):
        self.box(0, 0, WF_W - 20, 44, "", fill="#dfe6e9")
        self.text(14, 12, "TravelEase", 16, True)
        xx = WF_W - 40
        for it in reversed(items):
            wd = self.d.textlength(it, font=f(12)) + 18
            xx -= wd
            self.text(xx, 14, it, 12)
        if who:
            self.d.text((xx - 18, self.Y(15)), who, font=f(11), fill=GREY, anchor="ra")

    def marker(self, x, y, n):
        cx, cy = self.X(x), self.Y(y)
        self.d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=ACC, outline="#ffffff", width=2)
        self.d.text((cx, cy), str(n), font=f(12, True), fill="#ffffff", anchor="mm")

    def note(self, n, principle, text):
        x = WF_W + 24
        self.d.ellipse([x, self.note_y, x + 22, self.note_y + 22], fill=ACC)
        self.d.text((x + 11, self.note_y + 11), str(n), font=f(12, True), fill="#ffffff", anchor="mm")
        self.d.text((x + 32, self.note_y), principle, font=f(13, True), fill=INK)
        yy = self.note_y + 20
        for line in wrap(text, 38):
            self.d.text((x + 32, yy), line, font=f(12), fill="#444444")
            yy += 17
        self.note_y = yy + 12

    def save(self, name):
        self.d.text((20, H - 14), self.sub, font=f(11), fill=GREY, anchor="lm")
        self.img.save(os.path.join(OUT, name))


def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def card(s, x, y, title="Hunza Serene Inn", place="Hunza | up to 4 guests", rating="4.6", price="PKR 8,500 / night"):
    s.box(x, y, 232, 218, "", fill="#ffffff")
    s.placeholder(x + 8, y + 8, 216, 78)
    s.text(x + 10, y + 96, title, 13, True)
    s.text(x + 10, y + 117, place, 11, color="#555555")
    s.text(x + 10, y + 136, "* " + rating, 11)
    s.text(x + 10, y + 154, price, 12, True)
    s.button(x + 10, y + 180, 212, 28, "View details", primary=False)


def search_form(s, y=70, error=""):
    s.box(16, y - 10, 748, 150, "", fill="#f0f0ea")
    s.text(30, y, "Find your next trip", 17, True)
    s.field(30, y + 34, 150, "Destination", "e.g. Hunza")
    s.field(196, y + 34, 120, "Check-in", "dd/mm/yyyy")
    s.field(332, y + 34, 120, "Check-out", "dd/mm/yyyy", error)
    s.field(468, y + 34, 90, "Type", "Any")
    s.field(572, y + 34, 90, "Max price", "Any")
    s.field(676, y + 34, 70, "Rating", "Any")
    s.button(30, y + 100, 130, 30, "Search")


# --------------------------------------------------------------- screens
def s01():
    s = Sheet("Screen 1 - Home and Search (US-06, US-07)", "Maps to FR-SRCH-01, FR-SRCH-03")
    s.navbar(["Search trips", "Login", "Register"])
    search_form(s)
    s.text(16, 235, "6 trip(s) found", 11, color=GREY)
    for i in range(3):
        card(s, 16 + i * 250, 260)
    s.marker(6, 8, 1); s.marker(8, 66, 2); s.marker(8, 255, 3)
    s.note(1, "Consistency", "Same top navigation on every page, so users always know where they are and how to move.")
    s.note(2, "Proximity / grouping", "All search and filter inputs sit in one panel, with one clear primary Search button.")
    s.note(3, "Recognition over recall", "Result cards show image, place, rating and price together so options compare at a glance.")
    s.note(4, "Hierarchy", "Title and price are bold; secondary details are lighter.")
    s.marker(14, 356, 4)
    s.save("01_home_search.png")


def s02():
    s = Sheet("Screen 2 - Search error and empty state (US-06)", "Maps to FR-SRCH-02")
    s.navbar(["Search trips", "My Bookings", "Logout"], "Ali (customer)")
    search_form(s, error="Check-out must be after check-in")
    s.box(16, 235, 748, 40, "Check-out must be after check-in.", fill="#fdecea", outline=RED, anchor="lm", color=RED)
    s.box(16, 300, 748, 170, "", fill="#ffffff")
    s.text(390, 350, "No trips found", 20, True, anchor="ma")
    s.text(390, 388, "Try a different destination, dates or filters.", 13, color="#555555", anchor="ma")
    s.button(330, 420, 120, 30, "Clear filters", primary=False)
    s.marker(342, 100, 1); s.marker(8, 255, 2); s.marker(8, 310, 3)
    s.note(1, "Error prevention", "The error is shown next to the exact field, in red with text, before any search runs.")
    s.note(2, "Visibility of system status", "A banner repeats the problem so the user is never left guessing.")
    s.note(3, "Help users recover", "The empty state explains what to try next and offers a Clear filters action.")
    s.save("02_search_error_empty.png")


def s03():
    s = Sheet("Screen 3 - Listing details and booking (US-08, US-09)", "Maps to FR-SRCH-04, FR-BKG-01, FR-BKG-02")
    s.navbar(["Search trips", "My Bookings", "Logout"], "Ali (customer)")
    s.text(16, 58, "< Back to search", 12, color="#1a5f7a")
    s.box(16, 84, 460, 520, "", fill="#ffffff")
    s.text(30, 96, "Hunza Serene Inn", 20, True)
    s.box(370, 98, 90, 24, "Approved", fill=LIGHT, size=11)
    s.placeholder(30, 136, 432, 120, "photo")
    s.text(30, 270, "Hunza | Hotel | by Hunza Travels", 12, color="#555555")
    s.text(30, 294, "* 4.6", 13)
    s.text(30, 318, "PKR 8,500 / night", 17, True)
    s.text(30, 352, "Capacity: up to 4 guests", 13)
    for i, line in enumerate(["Mountain-view rooms with breakfast", "included and a short walk to Baltit Fort."]):
        s.text(30, 384 + i * 20, line, 13)
    s.text(30, 450, "Already booked: 2026-12-05 to 2026-12-08", 11, color=GREY)
    s.box(496, 84, 268, 380, "", fill="#ffffff")
    s.text(510, 96, "Book this trip", 17, True)
    s.field(510, 134, 240, "Check-in", "dd/mm/yyyy")
    s.field(510, 196, 240, "Check-out", "dd/mm/yyyy")
    s.field(510, 258, 240, "Guests", "2")
    s.text(510, 330, "3 night(s) = PKR 25,500", 15, True)
    s.button(510, 366, 240, 36, "Confirm booking")
    s.text(510, 416, "Payment is simulated in Sprint 01.", 10, color=GREY)
    s.marker(470, 96, 1); s.marker(500, 100, 2); s.marker(500, 340, 3); s.marker(756, 384, 4)
    s.note(1, "Match with the real world", "Price, rating and capacity use everyday wording, and the type is shown as a plain label.")
    s.note(2, "Visibility of system status", "The sidebar form is always visible next to the details, so booking is one step away.")
    s.note(3, "Feedback", "Total price is calculated live as the user changes dates, before they commit.")
    s.note(4, "Clear call to action", "Only one strong primary button on the page: Confirm booking.")
    s.save("03_listing_booking.png")


def s04():
    s = Sheet("Screen 4 - Login with error (US-02)", "Maps to FR-AUTH-03, FR-AUTH-04")
    s.navbar(["Search trips", "Login", "Register"])
    s.box(200, 70, 380, 370, "", fill="#ffffff")
    s.text(220, 86, "Log in", 20, True)
    s.box(220, 126, 340, 34, "Invalid email or password.", fill="#fdecea", outline=RED, anchor="lm", color=RED, size=12)
    s.field(220, 176, 340, "Email", "you@example.com")
    s.field(220, 244, 340, "Password", "........")
    s.button(220, 318, 340, 38, "Log in")
    s.text(220, 372, "New here? Create an account", 12, color="#1a5f7a")
    s.marker(570, 140, 1); s.marker(214, 190, 2); s.marker(214, 332, 3)
    s.note(1, "Help users recover", "A generic message avoids revealing which field was wrong (security) and tells the user what to do.")
    s.note(2, "Labels above inputs", "Always-visible labels keep forms readable and accessible, not placeholder-only.")
    s.note(3, "Consistency", "The primary button has the same position and style as on the Register page.")
    s.save("04_login.png")


def s05():
    s = Sheet("Screen 5 - Register with validation (US-01)", "Maps to FR-AUTH-01, FR-AUTH-02")
    s.navbar(["Search trips", "Login", "Register"])
    s.box(200, 60, 380, 440, "", fill="#ffffff")
    s.text(220, 74, "Create account", 20, True)
    s.field(220, 114, 340, "Full name", "", "Name is required.")
    s.field(220, 186, 340, "Email", "bilal@test.com", "Email already registered.")
    s.field(220, 258, 340, "Password (min 6 characters)", "..", "Password must be at least 6 characters.")
    s.field(220, 330, 340, "I am a", "Customer (book trips)  v")
    s.button(220, 410, 340, 38, "Register")
    s.text(220, 462, "Already registered? Log in", 12, color="#1a5f7a")
    s.marker(214, 128, 1); s.marker(214, 200, 2); s.marker(214, 345, 3)
    s.note(1, "Error prevention", "Every required field has an inline message in red under that field.")
    s.note(2, "Help users recover", "Duplicate email is explained in plain words, not as a technical code.")
    s.note(3, "Simple choices", "A role drop-down limits the options to valid values: customer or provider.")
    s.save("05_register.png")


def s06():
    s = Sheet("Screen 6 - My Bookings and cancel confirmation (US-10)", "Maps to FR-BKG-03, FR-BKG-04")
    s.navbar(["Search trips", "My Bookings", "Logout"], "Ali (customer)")
    s.text(16, 62, "My Bookings", 20, True)
    s.box(16, 100, 748, 200, "", fill="#ffffff")
    heads = [("#", 28), ("Trip", 70), ("Dates", 250), ("Guests", 410), ("Total", 480), ("Status", 580), ("", 670)]
    for h, x in heads:
        s.text(x, 112, h, 11, True, GREY)
    s.d.line([s.X(16), s.Y(136), s.X(764), s.Y(136)], fill=GREY)
    s.text(28, 152, "1", 12); s.text(70, 148, "Hunza Serene Inn", 13, True); s.text(70, 168, "Hunza", 11, color=GREY)
    s.text(250, 152, "2026-12-05 > 2026-12-08", 12); s.text(410, 152, "2", 12); s.text(480, 152, "PKR 25,500", 12)
    s.box(580, 148, 80, 24, "Confirmed", fill=LIGHT, size=11)
    s.button(670, 146, 80, 28, "Cancel", danger=True)
    s.box(240, 330, 320, 150, "", fill="#ffffff")
    s.text(400, 346, "Cancel this booking?", 15, True, anchor="ma")
    s.text(400, 376, "Dates will become available again.", 12, color="#555555", anchor="ma")
    s.button(262, 420, 130, 34, "Keep booking", primary=False)
    s.button(408, 420, 130, 34, "Yes, cancel", danger=True)
    s.marker(10, 112, 1); s.marker(756, 160, 2); s.marker(246, 340, 3)
    s.note(1, "Visibility of system status", "A table shows dates, total and status together, using a coloured badge as well as text.")
    s.note(2, "Colour with meaning", "Red is reserved for destructive actions such as Cancel.")
    s.note(3, "Error prevention", "A confirmation dialog stops accidental cancellations and explains the result.")
    s.save("06_my_bookings.png")


def s07():
    s = Sheet("Screen 7 - Provider dashboard and listing form (US-03, US-04)", "Maps to FR-LST-01, FR-LST-02, FR-LST-03")
    s.navbar(["Search trips", "My Listings", "Logout"], "Hunza Travels (provider)")
    s.text(16, 58, "My Listings", 20, True)
    for i, (t, st, info) in enumerate([("Hunza Serene Inn", "Approved", "Hunza | hotel | PKR 8,500 / night | 4 guests"),
                                       ("Islamabad City Suites", "Pending", "Islamabad | hotel | PKR 7,000 / night | 2 guests")]):
        y = 100 + i * 130
        s.box(16, y, 420, 110, "", fill="#ffffff")
        s.text(30, y + 12, t, 14, True)
        s.box(340, y + 10, 84, 22, st, fill=LIGHT, size=11)
        s.text(30, y + 40, info, 11, color="#555555")
        s.button(30, y + 72, 70, 26, "Edit", primary=False)
        s.button(110, y + 72, 80, 26, "Delete", danger=True)
    s.box(456, 100, 308, 520, "", fill="#ffffff")
    s.text(470, 112, "Add listing", 17, True)
    s.field(470, 146, 280, "Title", "")
    s.field(470, 204, 280, "Destination", "Gilgit")
    s.field(470, 262, 280, "Price per night (PKR)", "0", "Price must be greater than 0.")
    s.field(470, 336, 280, "Capacity", "4")
    s.text(470, 396, "Description", 11, True)
    s.box(470, 412, 280, 70, "", fill="#ffffff")
    s.button(470, 500, 280, 34, "Submit for approval")
    s.marker(424, 112, 1); s.marker(462, 276, 2); s.marker(462, 514, 3)
    s.note(1, "Visibility of system status", "Every listing shows its status (Pending, Approved, Rejected) as a badge.")
    s.note(2, "Error prevention", "Required fields and price > 0 are validated with inline messages.")
    s.note(3, "Predictability", "The button says what happens next: Submit for approval.")
    s.save("07_provider_dashboard.png")


def s08():
    s = Sheet("Screen 8 - Admin approvals (US-05)", "Maps to FR-LST-04")
    s.navbar(["Search trips", "Approvals", "Logout"], "Admin User (admin)")
    s.text(16, 58, "Listing approvals", 20, True)
    for i, t in enumerate(["Pending", "Approved", "Rejected", "All"]):
        s.button(16 + i * 100, 96, 90, 28, t, primary=(i == 0))
    s.box(16, 140, 748, 270, "", fill="#ffffff")
    for h, x in [("Listing", 30), ("Provider", 400), ("Price", 520), ("Status", 600)]:
        s.text(x, 152, h, 11, True, GREY)
    s.d.line([s.X(16), s.Y(176), s.X(764), s.Y(176)], fill=GREY)
    for i, (t, d) in enumerate([("Gilgit River View Hotel", "Gilgit | hotel"), ("Islamabad City Suites", "Islamabad | hotel")]):
        y = 190 + i * 100
        s.text(30, y, t, 13, True); s.text(30, y + 20, d, 11, color=GREY)
        s.text(400, y, "Hunza Travels", 12); s.text(520, y, "PKR 7,500", 12)
        s.box(600, y - 4, 70, 22, "Pending", fill=LIGHT, size=11)
        s.button(600, y + 28, 70, 26, "Approve"); s.button(680, y + 28, 70, 26, "Reject", danger=True)
    s.marker(10, 108, 1); s.marker(10, 152, 2); s.marker(592, 232, 3)
    s.note(1, "Flexibility and efficiency", "Status filter tabs let the admin focus on Pending items first.")
    s.note(2, "Recognition over recall", "All information needed to decide is shown in the same row, no extra page.")
    s.note(3, "Colour with meaning", "Approve is neutral and Reject is red, so the two are not confused.")
    s.save("08_admin_approvals.png")


def s09():
    s = Sheet("Screen 9 - Booking errors and confirmation (US-09)", "Maps to FR-BKG-02 and booking feedback")
    s.navbar(["Search trips", "My Bookings", "Logout"], "Ali (customer)")
    s.box(16, 60, 360, 330, "", fill="#ffffff")
    s.text(30, 72, "A) Dates already booked", 13, True)
    s.box(30, 100, 332, 40, "These dates are already booked. Please choose other dates.", fill="#fdecea", outline=RED, anchor="lm", color=RED, size=10)
    s.field(30, 156, 332, "Check-in", "2026-12-06", "Dates not available.")
    s.field(30, 222, 332, "Check-out", "2026-12-09")
    s.button(30, 296, 332, 34, "Confirm booking")
    s.box(396, 60, 368, 330, "", fill="#ffffff")
    s.text(410, 72, "B) Guests over capacity", 13, True)
    s.box(410, 100, 340, 40, "This listing allows at most 4 guests.", fill="#fdecea", outline=RED, anchor="lm", color=RED, size=11)
    s.field(410, 156, 340, "Guests", "9", "Maximum 4 guests.")
    s.button(410, 296, 340, 34, "Confirm booking")
    s.box(16, 410, 748, 130, "", fill="#ffffff")
    s.text(30, 422, "C) Success: user is taken to My Bookings and sees a confirmation message", 13, True)
    s.box(30, 456, 300, 40, "Booking confirmed! Total PKR 25,500", fill="#e6f6ee", outline="#1e8e5a", anchor="lm", color="#1e8e5a", size=12)
    s.marker(370, 110, 1); s.marker(404, 168, 2); s.marker(336, 476, 3)
    s.note(1, "Help users recover", "The message says why it failed and what to do next, and the entered data is kept.")
    s.note(2, "Error prevention", "The field with the problem is highlighted, so the user fixes only that input.")
    s.note(3, "Feedback", "A green confirmation with the total price closes the task and is easy to notice.")
    s.save("09_booking_errors.png")


def s10():
    s = Sheet("Screen 10 - Navigation flow (all stories)", "Navigation map of Sprint 01 screens by role")
    d = s.d
    def node(x, y, t, w=150, h=44, fill="#ffffff"):
        s.box(x, y, w, h, t, fill=fill, bold=True, size=12)
        return (x, y, w, h)
    def arrow(a, b, label=""):
        ax, ay, aw, ah = a; bx, by, bw, bh = b
        x1, y1 = s.X(ax + aw), s.Y(ay + ah / 2)
        x2, y2 = s.X(bx), s.Y(by + bh / 2)
        if bx <= ax:
            x1, y1, x2, y2 = s.X(ax + aw / 2), s.Y(ay + ah), s.X(bx + bw / 2), s.Y(by)
        d.line([x1, y1, x2, y2], fill=INK, width=2)
        import math
        ang = math.atan2(y2 - y1, x2 - x1)
        for da in (2.7, -2.7):
            d.line([x2, y2, x2 + 11 * math.cos(ang + da), y2 + 11 * math.sin(ang + da)], fill=INK, width=2)
        if label:
            d.text(((x1 + x2) / 2, (y1 + y2) / 2 - 12), label, font=f(10), fill="#555555", anchor="mm")
    home = node(20, 60, "Home / Search", w=140, fill="#fff2e0")
    det = node(220, 60, "Listing details", w=140)
    book = node(420, 60, "Booking form", w=140)
    mine = node(620, 60, "My Bookings", w=140, fill="#e0f0e8")
    reg = node(20, 170, "Register", w=140)
    login = node(220, 170, "Login", w=140)
    prov = node(440, 150, "Provider dashboard", w=170, fill="#e0f0e8")
    adm = node(440, 230, "Admin approvals", w=170, fill="#e0f0e8")
    s.text(20, 290, "Role legend:", 12, True)
    s.box(20, 312, 24, 18, "", fill="#fff2e0"); s.text(52, 312, "Public", 12)
    s.box(120, 312, 24, 18, "", fill="#e0f0e8"); s.text(152, 312, "Needs login (role-based)", 12)
    arrow(home, det, "view")
    arrow(det, book, "book")
    arrow(book, mine, "confirm")
    arrow(reg, login, "created")
    arrow(det, login, "not logged in")
    arrow(login, prov, "provider")
    arrow(login, adm, "admin")
    s.text(226, 222, "customer: back to Home", 10, color="#555555")
    s.text(20, 360, "Notes", 14, True)
    for i, line in enumerate([
        "Logged-out users can search and view details, and are sent to Login when they try to book.",
        "After login: customer -> Home, provider -> Provider dashboard, admin -> Approvals.",
        "Customers cancel bookings from My Bookings; providers add, edit and delete listings; admins approve or reject.",
        "Role guards: opening a page for another role shows an Access denied message.",
    ]):
        s.text(20, 386 + i * 26, "- " + line, 12)
    s.marker(26, 62, 1); s.marker(226, 172, 2)
    s.note(1, "Clear navigation", "Few screens, every one reachable in 1-2 clicks from the top navigation.")
    s.note(2, "User control", "Users can always go back to search and are redirected sensibly after login.")
    s.note(3, "Role-based design", "Each role sees only the menu items that it can use.")
    s.marker(446, 152, 3)
    s.save("10_navigation_flow.png")


if __name__ == "__main__":
    for fn in (s01, s02, s03, s04, s05, s06, s07, s08, s09, s10):
        fn()
    print("wireframes saved to", os.path.abspath(OUT))
