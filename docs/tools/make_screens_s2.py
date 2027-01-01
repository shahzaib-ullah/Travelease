"""Takes real screenshots of every Sprint 02 module and builds annotated 'final UI' images.
Needs the server running on http://localhost:5000 with a fresh database, Playwright and Pillow.
Run: python docs/tools/make_screens_s2.py"""
import asyncio, os, sys
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw, ImageFont
import matplotlib

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "..", "screenshots_s2")
ANN = os.path.join(HERE, "..", "annotated_s2")
B = "http://localhost:5000/#"
FONT = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans.ttf")
BOLD = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
fnt = lambda s, b=False: ImageFont.truetype(BOLD if b else FONT, s)  # noqa: E731
ACC = "#e0782b"
ACCOUNTS = {"customer": ("customer@travelease.com", "customer123"), "provider": ("provider@travelease.com", "provider123"), "admin": ("admin@travelease.com", "admin123")}

# (file, role, path, [ (selector, principle, text) ])
ANNOTATED = [
 ("A01_search", "customer", "/", [("#subnav", "Consistent navigation", "Same top bar and sub-menu on every page; the active page is underlined."), (".heart", "Flexibility", "Heart icon saves a trip to the wishlist in one tap."), (".hero button[type=submit], form button[type=submit]", "Clear call to action", "One orange primary button is used for the main action on every screen.")]),
 ("A02_listing_booking", "customer", "/listing/1", [("h2", "Visual hierarchy", "Title, type badge and rating come first, price and booking form follow."), (".review", "Social proof", "Real customer reviews help decide before booking."), ("#f-coupon_code", "Error prevention", "Coupon is checked before booking and the price summary updates live.")]),
 ("A03_payment", "customer", "/pay/5", [(".methods", "Recognition over recall", "Three payment methods as large, clear options."), ("#f-card_number", "Error prevention", "Input is formatted while typing; errors appear next to the field."), (".summary", "Visibility of status", "Order summary stays visible while paying.")]),
 ("A04_my_bookings", "customer", "/bookings", [(".banner", "Help and documentation", "The refund rule is shown before the user cancels."), ("td .badge", "Visibility of status", "Colour-coded badges show booking and payment state."), (".btn.accent", "Contextual actions", "Only actions that are possible appear in each row.")]),
 ("A05_wishlist", "customer", "/wishlist", [(".listing-card", "Consistency", "Saved trips use the same card as search results."), (".heart", "User control", "Removing a trip is the same tap that added it."), ("h2", "Clear labelling", "Page title and counts tell the user where they are.")]),
 ("A06_provider_earnings", "provider", "/provider/bookings", [(".stat-grid", "Visual hierarchy", "Key money figures come first, in large type."), (".stat.accent", "Emphasis", "Net earnings is highlighted with the accent colour."), ("table", "Consistency", "Same table style as the other roles.")]),
 ("A07_admin_dashboard", "admin", "/admin", [(".banner", "Alerting", "Pending approvals are highlighted for the admin."), (".stat-grid", "Visual hierarchy", "Summary figures first, details below."), (".columns", "Charts over tables", "Simple bars show trends without reading numbers.")]),
 ("A08_admin_users", "admin", "/admin/users", [("#q", "Efficiency", "Live search and a role filter find users fast."), (".badge.blocked, .badge.active", "Visibility of status", "Active and blocked accounts are clearly marked."), ("#add", "Consistency", "Add buttons look and sit the same on every list page.")]),
 ("A09_admin_coupons", "admin", "/admin/coupons", [("#add", "Consistency", "Same add / edit dialog pattern as Users."), ("td .badge", "Visibility of status", "Active, expired, inactive are shown as badges."), ("table", "Readability", "Right-aligned numbers and generous row spacing.")]),
 ("A10_admin_payments", "admin", "/admin/payments", [(".stat-grid", "Transparency", "Collected, refunded and net totals at the top."), ("#ty", "Flexibility", "Filter to see only payments or only refunds."), ("table", "Consistency", "Same table component everywhere.")]),
]

PLAIN = [  # extra module screenshots (file, role, path)
 ("01_login", None, "/login"), ("02_register", None, "/register"), ("03_forgot_password", None, "/forgot"),
 ("04_customer_emails", "customer", "/emails"), ("05_customer_profile", "customer", "/profile"), ("06_customer_my_reviews", "customer", "/reviews"),
 ("07_provider_listings", "provider", "/provider"), ("08_provider_reviews", "provider", "/provider/reviews"),
 ("09_admin_listings", "admin", "/admin/listings"), ("10_admin_reviews", "admin", "/admin/reviews"),
]


def compose(shot, marks, notes, out, title):
    im = Image.open(shot).convert("RGB")
    sw = 900
    scale = sw / im.width
    im = im.resize((sw, int(im.height * scale)))
    W = sw + 380
    H = max(im.height + 60, 480)
    can = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(can)
    d.rectangle([0, 0, W, 44], fill="#2f3e46"); d.text((16, 11), title, font=fnt(17, True), fill="#ffffff")
    can.paste(im, (10, 54)); d.rectangle([10, 54, 10 + sw, 54 + im.height], outline="#333333", width=1)
    for i, (x, y) in enumerate(marks, 1):
        cx, cy = 10 + x * scale, 54 + y * scale
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=ACC, outline="#ffffff", width=2)
        d.text((cx, cy), str(i), font=fnt(13, True), fill="#ffffff", anchor="mm")
    x0, y = sw + 30, 62
    d.text((x0, y), "Design principles applied", font=fnt(15, True), fill="#333333"); y += 34
    for i, (p, t) in enumerate(notes, 1):
        d.ellipse([x0, y, x0 + 24, y + 24], fill=ACC); d.text((x0 + 12, y + 12), str(i), font=fnt(13, True), fill="#ffffff", anchor="mm")
        d.text((x0 + 34, y + 2), p, font=fnt(13, True), fill="#333333"); yy = y + 24
        words, cur = t.split(), ""
        for w in words:
            if len(cur) + len(w) + 1 > 36: d.text((x0 + 34, yy), cur, font=fnt(12), fill="#444444"); yy += 17; cur = w
            else: cur = (cur + " " + w).strip()
        d.text((x0 + 34, yy), cur, font=fnt(12), fill="#444444"); y = yy + 30
    can.save(out)


async def main():
    os.makedirs(SHOTS, exist_ok=True); os.makedirs(ANN, exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctxs = {}
        async def page_for(role):
            if role in ctxs: return ctxs[role]
            ctx = await br.new_context(viewport={"width": 1280, "height": 860}, device_scale_factor=1)
            pg = await ctx.new_page()
            if role:
                await pg.goto(B + "/login"); await pg.fill("#f-email", ACCOUNTS[role][0]); await pg.fill("#f-password", ACCOUNTS[role][1])
                await pg.click("button[type=submit]"); await pg.wait_for_timeout(700)
            ctxs[role] = pg
            return pg
        # wishlist needs one saved trip
        c = await page_for("customer")
        await c.goto(B + "/"); await c.wait_for_timeout(800); await c.click(".heart >> nth=0"); await c.wait_for_timeout(300)
        for name, role, path in PLAIN:
            pg = await page_for(role); await pg.goto(B + path); await pg.wait_for_timeout(700)
            await pg.wait_for_timeout(3300) if "Welcome" in await pg.evaluate("document.getElementById('toast').textContent") and False else None
            await pg.screenshot(path=os.path.join(SHOTS, name + ".png"), full_page=True)
        # validation screenshots
        pg = await page_for(None)
        await pg.goto(B + "/login"); await pg.fill("#f-email", "nobody@x.com"); await pg.fill("#f-password", "wrong"); await pg.click("button[type=submit]"); await pg.wait_for_timeout(600)
        await pg.screenshot(path=os.path.join(SHOTS, "11_login_error.png"))
        for name, role, path, items in ANNOTATED:
            pg = await page_for(role); await pg.goto(B + path); await pg.wait_for_timeout(900)
            await pg.evaluate("document.getElementById('toast').classList.remove('show')")
            shot = os.path.join(SHOTS, name.replace("A", "M", 1) + ".png")
            await pg.screenshot(path=shot)
            marks, notes = [], []
            for sel, pr, tx in items:
                loc = pg.locator(sel).first
                bb = await loc.bounding_box() if await pg.locator(sel).count() else None
                if bb:
                    marks.append((max(16, bb["x"] - 12), bb["y"] + min(bb["height"], 30) / 2)); notes.append((pr, tx))
                else:
                    print("  selector not found:", name, sel)
            compose(shot, marks, notes, os.path.join(ANN, name + ".png"), "Final UI - " + name[4:].replace("_", " ").title())
            print("ok", name, len(marks))
        await br.close()

asyncio.run(main())
