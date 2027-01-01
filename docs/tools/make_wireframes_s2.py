"""Sprint 02 low-fidelity wireframes for the modules that had no design in Iteration 01.
Run: python docs/tools/make_wireframes_s2.py   (needs Pillow + matplotlib)"""
import os
import make_wireframes as m
from make_wireframes import Sheet, GREY, LIGHT, RED

m.OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wireframes_s2")
os.makedirs(m.OUT, exist_ok=True)
CUST = ["Search trips", "My Bookings", "Wishlist", "My Reviews", "Emails", "Logout"]
PROV = ["My Listings", "Bookings & Earnings", "Reviews", "Emails", "Logout"]
ADM = ["Dashboard", "Listings", "Users", "Payments", "Coupons", "Reviews", "Logout"]


def table(s, x, y, w, heads, rows, widths):
    s.box(x, y, w, 40 + 34 * len(rows), "", fill="#ffffff")
    xx = x + 12
    for h, wd in zip(heads, widths):
        s.text(xx, y + 10, h, 11, True, GREY); xx += wd
    s.d.line([s.X(x), s.Y(y + 32), s.X(x + w), s.Y(y + 32)], fill=GREY)
    for i, r in enumerate(rows):
        xx = x + 12
        for c, wd in zip(r, widths):
            s.text(xx, y + 44 + i * 34, c, 12); xx += wd


def stats(s, y, items):
    w = 748 // len(items) - 8
    for i, (a, b) in enumerate(items):
        x = 16 + i * (w + 8)
        s.box(x, y, w, 62, "", fill="#ffffff"); s.text(x + 10, y + 10, a, 10, False, GREY); s.text(x + 10, y + 30, b, 16, True)


def pay():
    s = Sheet("Screen 11 - Payment (US-11)", "Maps to FR-PAY-01, FR-PAY-02")
    s.navbar(CUST, "Ali (customer)")
    s.text(16, 58, "Payment", 20, True)
    s.box(16, 96, 440, 340, "", fill="#ffffff")
    for i, t in enumerate(["Card", "JazzCash", "EasyPaisa"]):
        s.button(30 + i * 134, 112, 124, 34, t, primary=(i == 0))
    s.field(30, 160, 410, "Name on card", "Name"); s.field(30, 212, 410, "Card number", "4242 4242 4242 4242", "Enter a valid 16-digit card number.")
    s.field(30, 270, 190, "Expiry", "MM/YY"); s.field(240, 270, 190, "CVV", "***")
    s.button(30, 346, 410, 36, "Pay PKR 54,000"); s.text(30, 396, "Demo gateway - no real money moves", 10, False, GREY)
    s.box(480, 96, 284, 240, "", fill="#f0f0ea"); s.text(494, 108, "Order summary", 14, True)
    for i, (a, b) in enumerate([("Trip", "Naran Package"), ("Dates", "16-19 Jan"), ("Guests", "4"), ("Discount", "- PKR 0"), ("Total", "PKR 54,000")]):
        s.text(494, 140 + i * 32, a, 12, color=GREY); s.text(750, 140 + i * 32, b, 12, i == 4, anchor="ra")
    s.marker(10, 128, 1); s.marker(450, 230, 2); s.marker(474, 360, 3); s.marker(474, 110, 4)
    s.note(1, "Recognition over recall", "Three familiar payment methods shown as large buttons; the form below changes to fit the choice.")
    s.note(2, "Error prevention", "Card number and expiry are formatted while typing and checked, with the message next to the field.")
    s.note(3, "Visibility of status", "One clear primary button shows the exact amount to be paid.")
    s.note(4, "Consistency", "The order summary stays visible so the user always knows what is being paid for.")
    s.save("11_payment.png")


def receipt_bookings():
    s = Sheet("Screen 12 - My Bookings with pay, cancel, refund (US-11, US-18)", "Maps to FR-PAY-01, FR-PAY-04, FR-BKG-07")
    s.navbar(CUST, "Ali (customer)")
    s.text(16, 58, "My Bookings", 20, True)
    s.box(16, 92, 748, 30, "Cancel 2+ days before check-in for a full refund.", fill="#e3f1f6", size=11, anchor="lm")
    table(s, 16, 136, 748, ["Trip", "Dates", "Total", "Status", "Payment", "Actions"],
          [["Naran Package", "16-19 Jan", "54,000", "Confirmed", "Unpaid", ""], ["Swat Valley", "25-28 Jan", "30,000", "Confirmed", "Paid", ""], ["Murree Resort", "05-07 Dec", "12,000", "Completed", "Paid", ""]],
          [150, 110, 90, 100, 90, 160])
    s.button(620, 186, 62, 24, "Pay now"); s.button(690, 186, 62, 24, "Cancel", danger=True)
    s.button(690, 220, 62, 24, "Cancel", danger=True); s.button(610, 254, 142, 24, "Write review")
    s.text(16, 330, "Payment history", 16, True)
    table(s, 16, 360, 748, ["Date", "Reference", "Trip", "Type", "Amount"], [["27 Dec", "PAY-F2F307EC", "Naran Package", "Payment", "54,000"], ["26 Dec", "REF-91A2B0", "Lahore Tour", "Refund", "- 8,000"]], [100, 170, 200, 120, 100])
    s.marker(10, 108, 1); s.marker(606, 198, 2); s.marker(606, 266, 3); s.marker(10, 346, 4)
    s.note(1, "Help and documentation", "The refund rule is explained before the user cancels.")
    s.note(2, "Visibility of status", "Status and payment badges tell what is done and what is next.")
    s.note(3, "Contextual actions", "Only the actions that are possible appear for each row.")
    s.note(4, "Transparency", "All money in and out is listed so the customer can check it.")
    s.save("12_my_bookings_payments.png")


def wish_reviews():
    s = Sheet("Screen 13 - Wishlist and Reviews (US-13, US-14, US-27)", "Maps to FR-WSH-01, FR-WSH-02, FR-REV-01, FR-REV-02")
    s.navbar(CUST, "Ali (customer)")
    s.text(16, 58, "My Wishlist", 20, True)
    m.card(s, 16, 92, "Hunza Serene Inn"); m.card(s, 262, 92, "Skardu Lodge")
    s.box(220, 100, 20, 20, "<3", fill="#ffffff", size=9); s.box(466, 100, 20, 20, "<3", fill="#ffffff", size=9)
    s.box(520, 92, 244, 218, "", fill="#ffffff"); s.text(534, 104, "Review your trip", 14, True)
    s.text(534, 134, "Rating:  * * * * *", 14); s.field(534, 164, 216, "Comment", "Write 3-500 characters")
    s.button(534, 244, 110, 30, "Publish"); s.button(654, 244, 90, 30, "Cancel", primary=False)
    s.text(16, 330, "My Reviews", 16, True)
    s.box(16, 360, 748, 90, "", fill="#ffffff"); s.text(30, 372, "Hunza Serene Inn    * * * * *", 13, True); s.text(30, 396, "Beautiful rooms and friendly staff.", 12)
    s.button(30, 418, 60, 24, "Edit", primary=False); s.button(98, 418, 60, 24, "Delete", danger=True)
    s.marker(10, 106, 1); s.marker(520, 112, 2); s.marker(10, 374, 3)
    s.note(1, "Flexibility", "A heart on every card saves a trip with one tap, and it can be removed the same way.")
    s.note(2, "Feedback", "Stars give a quick rating; the comment is checked for length.")
    s.note(3, "User control", "Customers can edit or delete their own review at any time.")
    s.save("13_wishlist_reviews.png")


def prov_book():
    s = Sheet("Screen 14 - Provider bookings and earnings (US-15, US-26)", "Maps to FR-PRV-01, FR-PRV-02")
    s.navbar(PROV, "Hunza Travels (provider)")
    s.text(16, 58, "Bookings & Earnings", 20, True)
    stats(s, 92, [("Active", "6"), ("Awaiting payment", "1"), ("Earned", "PKR 142,500"), ("Refunded", "PKR 0"), ("Net", "PKR 142,500")])
    table(s, 16, 176, 748, ["#", "Listing", "Customer", "Dates", "Total", "Status", "Payment"],
          [["6", "Swat Valley Tour", "Ali Customer", "25-28 Jan", "30,000", "Confirmed", "Paid"], ["5", "Naran Adventure", "Ali Customer", "16-19 Jan", "54,000", "Confirmed", "Unpaid"], ["3", "Murree Resort", "Ali Customer", "05-07 Dec", "12,000", "Confirmed", "Paid"]],
          [34, 170, 130, 100, 90, 100, 90])
    s.marker(10, 100, 1); s.marker(10, 190, 2)
    s.note(1, "Visibility of status", "Key money figures come first, in large type, so the provider sees the result at a glance.")
    s.note(2, "Privacy", "A provider only sees bookings for their own listings.")
    s.note(3, "Consistency", "Same table, badge and button styles as the other roles.")
    s.save("14_provider_bookings.png")


def adm_dash():
    s = Sheet("Screen 15 - Admin dashboard (US-19)", "Maps to FR-ADM-05")
    s.navbar(ADM, "Admin User (admin)")
    s.text(16, 58, "Admin Dashboard", 20, True)
    s.box(16, 90, 748, 26, "2 listing(s) are waiting for approval. Review now", fill="#e3f1f6", size=11, anchor="lm")
    stats(s, 128, [("Customers", "2"), ("Providers", "2"), ("Live listings", "9"), ("Bookings", "6"), ("Net revenue", "PKR 142,500")])
    s.box(16, 206, 370, 190, "", fill="#ffffff"); s.text(28, 216, "Bookings value by month", 13, True)
    for i, h in enumerate([70, 40, 110]):
        s.box(60 + i * 100, 380 - h, 50, h, "", fill="#c9c9c9")
    s.box(400, 206, 364, 190, "", fill="#ffffff"); s.text(412, 216, "Top destinations", 13, True)
    for i in range(4):
        s.text(412, 248 + i * 32, "Place %d" % (i + 1), 11); s.box(480, 246 + i * 32, 240 - i * 40, 16, "", fill="#c9c9c9")
    table(s, 16, 410, 748, ["#", "Trip", "Customer", "Total", "Status"], [["6", "Swat Valley Tour", "Ali", "30,000", "Confirmed"]], [34, 220, 150, 100, 100])
    s.marker(10, 104, 1); s.marker(10, 140, 2); s.marker(10, 218, 3)
    s.note(1, "Alerting", "Pending approvals are highlighted at the top, as this is what the admin must act on.")
    s.note(2, "Visual hierarchy", "Summary figures first, then charts, then the detailed list.")
    s.note(3, "Charts", "Simple bar charts need no explanation and avoid reading tables.")
    s.save("15_admin_dashboard.png")


def adm_users():
    s = Sheet("Screen 16 - Manage users (US-16, US-23)", "Maps to FR-ADM-01 to FR-ADM-04")
    s.navbar(ADM, "Admin User (admin)")
    s.text(16, 58, "Users", 20, True); s.button(650, 56, 110, 30, "+ Add user")
    s.box(16, 96, 300, 30, "Search name or email", fill="#ffffff", anchor="lm", size=11, color=GREY); s.box(330, 96, 130, 30, "All roles", fill="#ffffff", anchor="lm", size=11)
    table(s, 16, 142, 748, ["Name", "Email", "Role", "Status", "Actions"], [["Ali Customer", "customer@...", "customer", "active", ""], ["Sara Khan", "sara@...", "customer", "blocked", ""], ["Hunza Travels", "provider@...", "provider", "active", ""]], [150, 190, 100, 90, 160])
    for i, t in enumerate(["Block", "Unblock", "Block"]):
        s.button(560, 184 + i * 34, 60, 24, "Edit", primary=False); s.button(626, 184 + i * 34, 62, 24, t, danger=(t == "Block"))
    s.box(160, 330, 440, 140, "", fill="#ffffff", dash=True); s.text(176, 340, "Add / edit user (dialog)", 13, True); s.field(176, 366, 190, "Name", "", ""); s.field(380, 366, 200, "Email", "", "Email already registered.")
    s.marker(10, 110, 1); s.marker(554, 196, 2); s.marker(154, 342, 3)
    s.note(1, "Efficiency", "Search and role filter find a user quickly.")
    s.note(2, "Error prevention", "Blocking asks for confirmation; admin accounts cannot be blocked or deleted.")
    s.note(3, "Error messages", "The dialog marks the field in red and says what to correct.")
    s.save("16_admin_users.png")


def adm_pay_coupon():
    s = Sheet("Screen 17 - Payments, refunds and coupons (US-21, US-22)", "Maps to FR-PAY-03, FR-ADM-06, FR-CPN-01, FR-CPN-02")
    s.navbar(ADM, "Admin User (admin)")
    s.text(16, 58, "Payments & Refunds", 18, True)
    stats(s, 88, [("Collected", "PKR 142,500"), ("Refunded", "PKR 0"), ("Net", "PKR 142,500")])
    table(s, 16, 160, 748, ["Date", "Reference", "Customer", "Type", "Amount"], [["27 Dec", "PAY-F2F307EC", "Ali", "Payment", "54,000"], ["26 Dec", "REF-91A2B0", "Sara", "Refund", "- 8,000"]], [100, 180, 150, 110, 100])
    s.text(16, 290, "Coupons", 18, True); s.button(650, 288, 110, 30, "+ Add coupon")
    table(s, 16, 326, 748, ["Code", "Discount", "Expires", "Used", "Status"], [["WELCOME10", "10%", "Never", "1", "active"], ["SAVE1000", "PKR 1,000", "Never", "0 / 50", "active"], ["SUMMER2025", "10%", "2025", "0", "expired"]], [150, 130, 110, 100, 100])
    s.marker(10, 100, 1); s.marker(10, 340, 2)
    s.note(1, "Transparency", "Totals above the list; refunds are shown in the same table as payments.")
    s.note(2, "Visibility of status", "Coupon status (active, expired, used up) is calculated and shown with a badge.")
    s.note(3, "Consistency", "Add, edit and delete use the same dialog pattern as Users.")
    s.save("17_admin_payments_coupons.png")


def auth_reset():
    s = Sheet("Screen 18 - Forgot / reset password and profile (US-20, US-24)", "Maps to FR-AUTH-05 to FR-AUTH-08")
    s.navbar(["Search trips", "Login", "Register"])
    s.box(16, 70, 360, 250, "", fill="#ffffff"); s.text(30, 82, "Forgot your password?", 16, True); s.field(30, 118, 330, "Email", "name@example.com")
    s.button(30, 180, 330, 34, "Send reset link"); s.text(30, 230, "Back to login", 12, color=GREY)
    s.box(396, 70, 368, 250, "", fill="#ffffff"); s.text(410, 82, "Set a new password", 16, True); s.field(410, 118, 340, "New password", "", "At least 6 characters.")
    s.field(410, 180, 340, "Confirm password", ""); s.button(410, 244, 340, 34, "Reset password")
    s.box(16, 340, 748, 110, "", fill="#f0f0ea"); s.text(30, 350, "My profile", 15, True); s.field(30, 374, 200, "Full name", "Ali"); s.field(250, 374, 200, "Mobile", "03XXXXXXXXX"); s.button(480, 390, 120, 30, "Save")
    s.marker(10, 84, 1); s.marker(390, 134, 2); s.marker(10, 352, 3)
    s.note(1, "Error recovery", "A user who forgot a password can get back in without help.")
    s.note(2, "Security", "The reset link expires after 30 minutes and works once.")
    s.note(3, "User control", "Profile details and password can be changed by the user.")
    s.save("18_password_profile.png")


def emails():
    s = Sheet("Screen 19 - Email notifications inbox (US-12)", "Maps to FR-NOT-01, FR-NOT-02")
    s.navbar(CUST, "Ali (customer)")
    s.text(16, 58, "Emails", 20, True); s.box(16, 92, 748, 28, "Demo mode: emails are saved here instead of being sent.", fill="#e3f1f6", size=11, anchor="lm")
    for i, (a, b) in enumerate([("Booking confirmed: Naran Package", "27 Dec - Hello Ali, your booking is confirmed..."), ("Payment received: PAY-F2F307EC", "27 Dec - We received PKR 54,000..."), ("Booking cancelled", "26 Dec - Your refund of PKR 8,000...")]):
        y = 136 + i * 70
        s.box(16, y, 748, 60, "", fill="#ffffff"); s.text(30, y + 10, a, 13, True); s.text(30, y + 34, b, 11, color=GREY); s.button(690, y + 16, 60, 26, "Delete", danger=True)
    s.marker(10, 106, 1); s.marker(10, 150, 2)
    s.note(1, "Honesty", "The page says clearly that emails are saved here in demo mode.")
    s.note(2, "Recognition", "Bold subject first, short preview after; one click to open the mail.")
    s.save("19_emails.png")


def nav2():
    s = Sheet("Screen 20 - Final navigation map (all roles)", "Maps to FR-AUTH-04 and role-based access")
    s.navbar(["Login", "Register"])
    cols = [("Guest", ["Search", "Listing details", "Login / Register", "Forgot password"]),
            ("Customer", ["Bookings", "Pay", "Wishlist", "My Reviews", "Emails", "Profile"]),
            ("Provider", ["My Listings", "Bookings & Earnings", "Reviews", "Emails", "Profile"]),
            ("Admin", ["Dashboard", "Listings", "Users", "Payments", "Coupons", "Reviews"])]
    for i, (t, items) in enumerate(cols):
        x = 16 + i * 190
        s.box(x, 76, 176, 34, t, fill="#dfe6e9", bold=True)
        for j, it in enumerate(items):
            s.box(x, 126 + j * 46, 176, 36, it, fill="#ffffff", size=11)
    s.marker(10, 92, 1); s.marker(196, 142, 2)
    s.note(1, "Role-based design", "Each role sees only its own menu.")
    s.note(2, "Consistency", "Same top bar and sub-menu on every page; the active page is underlined.")
    s.save("20_navigation_final.png")


if __name__ == "__main__":
    for fn in (pay, receipt_bookings, wish_reviews, prov_book, adm_dash, adm_users, adm_pay_coupon, auth_reset, emails, nav2):
        fn()
    print("saved to", os.path.abspath(m.OUT))
