/* Public pages: search (home), listing details + booking, login, register, forgot/reset password. */
(function () {
  "use strict";
  const TE = window.TE;
  const app = TE.app;

  // heart button: add / remove a trip from the wishlist (customers only)
  TE.heart = function (l) {
    const u = TE.store.user;
    if (u && u.role !== "customer") return "";
    return '<button type="button" class="heart' + (l.wishlisted ? " on" : "") + '" data-heart="' + l.id + '" aria-pressed="' + (!!l.wishlisted) +
      '" aria-label="Save to wishlist" title="Save to wishlist">' + (l.wishlisted ? "\u2665" : "\u2661") + "</button>";
  };
  TE.bindHearts = function (root, onRemove) {
    root.querySelectorAll("[data-heart]").forEach((b) => b.addEventListener("click", async (e) => {
      e.preventDefault();
      const u = TE.store.user;
      if (!u) { TE.toast("Log in as a customer to save trips."); TE.go("/login"); return; }
      const id = Number(b.dataset.heart);
      const on = b.classList.contains("on");
      const r = on ? await TE.api("/api/wishlist/" + id, { method: "DELETE" }) : await TE.api("/api/wishlist", { method: "POST", body: { listing_id: id } });
      if (!r.ok && r.status !== 409) { TE.toast(r.data.error || "Could not update the wishlist."); return; }
      const now = !on;
      b.classList.toggle("on", now); b.textContent = now ? "\u2665" : "\u2661"; b.setAttribute("aria-pressed", now);
      TE.toast(now ? "Added to your wishlist." : "Removed from your wishlist.");
      if (!now && onRemove) onRemove(id);
    }));
  };

  TE.listingCard = function (l, query) {
    const q = query ? "?" + query.toString() : "";
    const reviews = l.review_count ? " (" + l.review_count + " review" + (l.review_count > 1 ? "s" : "") + ")" : "";
    return '<article class="card listing-card"><div class="thumb ' + TE.esc(l.type) + '" aria-hidden="true">' + TE.icon(l.type) + "</div>" + TE.heart(l) +
      '<div class="body"><div class="row"><h3>' + TE.esc(l.title) + "</h3>" + TE.badge(l.type) + "</div>" +
      '<div class="meta">\uD83D\uDCCD ' + TE.esc(l.destination) + " &middot; up to " + TE.esc(l.capacity) + " guests</div>" +
      '<div class="rating">' + TE.stars(l.rating) + " " + Number(l.rating || 0).toFixed(1) + '<span class="meta">' + reviews + "</span></div>" +
      '<div class="price">' + TE.money(l.price) + " <small>/ night</small></div>" +
      '<a class="btn small" href="#/listing/' + l.id + q + '">View details</a></div></article>';
  };

  // ------------------------------------------------------------ home / search
  TE.page("/", async function (params) {
    const u = TE.store.user;
    if (u && u.role === "provider") { /* providers also use search to see the marketplace */ }
    app.innerHTML =
      '<section class="hero"><h1>Find your next trip</h1><p>Search hotels and tour packages across Pakistan.</p>' +
      '<form class="search" id="search-form" novalidate>' +
      TE.field("destination", "Destination", { value: params.get("destination") || "", attrs: 'placeholder="e.g. Hunza"' }) +
      TE.field("check_in", "Check-in", { type: "date", value: params.get("check_in") || "" }) +
      TE.field("check_out", "Check-out", { type: "date", value: params.get("check_out") || "" }) +
      TE.field("type", "Type", { type: "select", value: params.get("type") || "", options: [["", "Any"], ["hotel", "Hotel"], ["package", "Tour package"]] }) +
      TE.field("max_price", "Max price / night", { type: "number", value: params.get("max_price") || "", attrs: 'min="0" placeholder="Any"' }) +
      TE.field("min_rating", "Min rating", { type: "select", value: params.get("min_rating") || "", options: [["", "Any"], ["3", "3+"], ["4", "4+"], ["4.5", "4.5+"]] }) +
      '<button class="btn accent" type="submit">Search</button></form></section><div id="results" aria-live="polite"></div>';
    const form = document.getElementById("search-form");
    const results = document.getElementById("results");

    async function run() {
      const q = new URLSearchParams();
      const d = TE.formData(form);
      Object.keys(d).forEach((k) => { if (String(d[k]).trim() !== "") q.set(k, String(d[k]).trim()); });
      results.innerHTML = '<p class="hint">Searching...</p>';
      const res = await TE.api("/api/listings?" + q.toString());
      form.querySelectorAll(".field-error").forEach((e) => { e.textContent = ""; });
      if (!res.ok) {
        if (res.data.fields && res.data.fields.dates) form.querySelector('[data-field="check_out"] .field-error').textContent = res.data.fields.dates;
        results.innerHTML = TE.banner("error", res.data.error || "Search failed.");
        return;
      }
      const carry = new URLSearchParams();
      ["check_in", "check_out"].forEach((k) => { if (q.get(k)) carry.set(k, q.get(k)); });
      const list = res.data.listings;
      if (!list.length) { results.innerHTML = '<div class="card empty"><h2>No trips found</h2><p>Try a different destination, dates or filters.</p></div>'; return; }
      results.innerHTML = '<p class="hint">' + list.length + ' trip(s) found</p><div class="grid">' + list.map((l) => TE.listingCard(l, carry)).join("") + "</div>";
      TE.bindHearts(results);
    }
    form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
    run();
  });

  // ------------------------------------------------------------ listing details + booking
  TE.page("/listing/:id", async function (id, params) {
    app.innerHTML = '<p class="hint">Loading...</p>';
    const res = await TE.api("/api/listings/" + id);
    if (!res.ok) { app.innerHTML = '<div class="card empty"><h2>Trip not found</h2><a class="btn" href="#/">Back to search</a></div>'; return; }
    const l = res.data.listing;
    const user = TE.store.user;
    const booked = (l.booked_ranges || []).map((b) => TE.esc(TE.date(b.check_in)) + " to " + TE.esc(TE.date(b.check_out))).join("; ");
    let side;
    if (!user) {
      side = '<div class="card"><h2>Book this trip</h2><p>Please log in as a customer to book.</p><a class="btn" href="#/login">Log in</a> <a class="btn ghost" href="#/register">Register</a></div>';
    } else if (user.role !== "customer") {
      side = '<div class="card"><h2>Booking</h2><p class="hint">Only customer accounts can book trips.</p></div>';
    } else if (l.status !== "approved") {
      side = '<div class="card"><h2>Booking</h2><p class="hint">This listing is not approved yet.</p></div>';
    } else {
      side = '<div class="card"><h2>Book this trip</h2><form id="book-form" novalidate><div class="form-banner"></div>' +
        '<div class="form-row">' + TE.field("check_in", "Check-in", { type: "date", value: params.get("check_in") || "" }) +
        TE.field("check_out", "Check-out", { type: "date", value: params.get("check_out") || "" }) + "</div>" +
        TE.field("guests", "Guests", { type: "number", value: 1, attrs: 'min="1" max="' + TE.esc(l.capacity) + '"' }) +
        '<div class="field" data-field="coupon_code"><label for="f-coupon_code">Coupon code (optional)</label><div class="row" style="flex-wrap:nowrap">' +
        '<input id="f-coupon_code" name="coupon_code" placeholder="e.g. WELCOME10"><button type="button" class="btn small ghost" id="apply-coupon">Apply</button></div>' +
        '<span class="hint" id="coupon-msg"></span><span class="field-error"></span></div>' +
        '<div class="summary" id="price-summary"></div>' +
        '<button class="btn accent block" type="submit" style="margin-top:12px">Confirm booking</button>' +
        '<p class="hint">You pay online in the next step. Full refund if you cancel at least 2 days before check-in.</p></form></div>';
    }
    const reviewsHtml = (l.reviews || []).length ? l.reviews.map((r) =>
      '<div class="review"><div class="row"><strong>' + TE.esc(r.customer_name) + "</strong><span class=\"hint\">" + TE.esc(TE.date(r.created_at)) + "</span></div>" +
      TE.stars(r.rating) + "<p>" + TE.esc(r.comment) + "</p></div>").join("") : '<p class="hint">No reviews yet. Guests can review after their trip.</p>';

    app.innerHTML = '<p><a href="#/">&larr; Back to search</a></p><div class="two-col"><div>' +
      '<div class="card"><div class="row"><h2 style="margin:0">' + TE.esc(l.title) + "</h2>" + TE.badge(l.status) + "</div>" +
      '<div class="thumb ' + TE.esc(l.type) + '" style="height:130px;border-radius:10px;margin:12px 0">' + TE.icon(l.type) + TE.heart(l) + "</div>" +
      '<p class="meta">\uD83D\uDCCD ' + TE.esc(l.destination) + " &middot; " + TE.badge(l.type) + " &middot; by " + TE.esc(l.provider_name) + "</p>" +
      '<p class="rating">' + TE.stars(l.rating) + " " + Number(l.rating || 0).toFixed(1) + ' <span class="meta">(' + (l.review_count || 0) + " reviews)</span></p>" +
      '<p class="price">' + TE.money(l.price) + " <small>/ night</small></p><p><strong>Capacity:</strong> up to " + TE.esc(l.capacity) + " guests</p><p>" + TE.esc(l.description) + "</p>" +
      (booked ? '<p class="hint"><strong>Already booked:</strong> ' + booked + "</p>" : '<p class="hint">No upcoming bookings - all dates open.</p>') + "</div>" +
      '<div class="card"><h3>Guest reviews</h3>' + reviewsHtml + "</div></div>" + side + "</div>";
    TE.bindHearts(app);

    const form = document.getElementById("book-form");
    if (!form) return;
    let coupon = null;
    const summary = document.getElementById("price-summary");
    function nights() {
      const d = TE.formData(form);
      const n = Math.round((new Date(d.check_out) - new Date(d.check_in)) / 86400000);
      return n > 0 ? n : 0;
    }
    function render() {
      const n = nights();
      if (!n) { summary.innerHTML = ""; return; }
      const sub = n * l.price, disc = coupon ? coupon.discount : 0;
      summary.innerHTML = "<dl><dt>" + n + " night(s) x " + TE.money(l.price) + "</dt><dd>" + TE.money(sub) + "</dd>" +
        (disc ? "<dt>Coupon " + TE.esc(coupon.code) + "</dt><dd>- " + TE.money(disc) + "</dd>" : "") +
        '<dt class="total">Total</dt><dd class="total">' + TE.money(sub - disc) + "</dd></dl>";
    }
    async function applyCoupon() {
      const field = form.querySelector('[data-field="coupon_code"]');
      const msg = document.getElementById("coupon-msg");
      field.classList.remove("invalid"); field.querySelector(".field-error").textContent = ""; msg.textContent = ""; coupon = null;
      const code = form.elements.coupon_code.value.trim();
      const n = nights();
      if (!code) { render(); return; }
      if (!n) { field.querySelector(".field-error").textContent = "Choose your dates first."; return; }
      const r = await TE.api("/api/coupons/check", { method: "POST", body: { code, subtotal: n * l.price } });
      if (!r.ok) { field.classList.add("invalid"); field.querySelector(".field-error").textContent = (r.data.fields && r.data.fields.coupon_code) || r.data.error; }
      else { coupon = r.data; msg.textContent = r.data.message; }
      render();
    }
    form.addEventListener("input", (e) => { if (e.target.name !== "coupon_code") { if (coupon) applyCoupon(); else render(); } });
    document.getElementById("apply-coupon").addEventListener("click", applyCoupon);
    render();
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = TE.formData(form);
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      const r = await TE.api("/api/bookings", { method: "POST", body: { listing_id: l.id, check_in: d.check_in, check_out: d.check_out, guests: d.guests, coupon_code: d.coupon_code } });
      btn.disabled = false;
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.toast("Booking confirmed! Now complete your payment.");
      TE.go("/pay/" + r.data.id);
    });
  });

  // ------------------------------------------------------------ login / register
  TE.page("/login", function () {
    app.innerHTML = '<div class="card narrow"><h2>Log in</h2><form id="login-form" novalidate><div class="form-banner"></div>' +
      TE.field("email", "Email", { type: "email" }) + TE.field("password", "Password", { type: "password" }) +
      '<button class="btn block" type="submit">Log in</button></form>' +
      '<p class="hint" style="margin-top:12px"><a href="#/forgot">Forgot your password?</a> &middot; New here? <a href="#/register">Create an account</a></p>' +
      '<div class="demo"><strong>Demo accounts</strong><br>Customer: customer@travelease.com / customer123<br>' +
      "Provider: provider@travelease.com / provider123<br>Admin: admin@travelease.com / admin123</div></div>";
    const form = document.getElementById("login-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = TE.formData(form);
      const errs = {};
      if (!d.email.trim()) errs.email = "Email is required.";
      if (!d.password) errs.password = "Password is required.";
      if (Object.keys(errs).length) { TE.showErrors(form, { fields: errs }); return; }
      const r = await TE.api("/api/login", { method: "POST", body: d });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.store.set(r.data.token, r.data.user);
      TE.chrome();
      TE.toast("Welcome, " + r.data.user.name + "!");
      TE.go(TE.home());
    });
  });

  TE.page("/register", function () {
    app.innerHTML = '<div class="card narrow"><h2>Create account</h2><form id="reg-form" novalidate><div class="form-banner"></div>' +
      TE.field("name", "Full name") + TE.field("email", "Email", { type: "email" }) +
      TE.field("password", "Password (min 6 characters)", { type: "password" }) +
      TE.field("role", "I am a", { type: "select", options: [["customer", "Customer (book trips)"], ["provider", "Provider (list hotels / packages)"]] }) +
      '<button class="btn block" type="submit">Register</button></form>' +
      '<p class="hint" style="margin-top:12px">Already registered? <a href="#/login">Log in</a></p></div>';
    const form = document.getElementById("reg-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const r = await TE.api("/api/register", { method: "POST", body: TE.formData(form) });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.toast(r.data.message);
      TE.go("/login");
    });
  });

  // ------------------------------------------------------------ forgot / reset password
  TE.page("/forgot", function () {
    app.innerHTML = '<div class="card narrow"><h2>Forgot your password?</h2><p class="hint">Enter your account email and we will send you a link to choose a new password.</p>' +
      '<form id="forgot-form" novalidate><div class="form-banner"></div>' + TE.field("email", "Email", { type: "email" }) +
      '<button class="btn block" type="submit">Send reset link</button></form><div id="forgot-result"></div>' +
      '<p class="hint" style="margin-top:12px"><a href="#/login">&larr; Back to log in</a></p></div>';
    const form = document.getElementById("forgot-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const r = await TE.api("/api/forgot-password", { method: "POST", body: TE.formData(form) });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.showErrors(form, {});
      let html = TE.banner("ok", r.data.message);
      if (r.data.demo_link) {
        html += '<div class="demo">Demo mode: no real mail server is connected, so here is the link that the email contains:<br>' +
          '<a class="btn small accent" style="margin-top:8px" href="' + TE.esc(r.data.demo_link) + '">Open reset link</a></div>';
      }
      document.getElementById("forgot-result").innerHTML = html;
    });
  });

  TE.page("/reset", function (params) {
    const token = params.get("token") || "";
    app.innerHTML = '<div class="card narrow"><h2>Choose a new password</h2><form id="reset-form" novalidate><div class="form-banner"></div>' +
      TE.field("password", "New password (min 6 characters)", { type: "password" }) +
      TE.field("confirm", "Confirm new password", { type: "password" }) +
      '<button class="btn block" type="submit">Change password</button></form></div>';
    const form = document.getElementById("reset-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = TE.formData(form);
      if (d.password !== d.confirm) { TE.showErrors(form, { fields: { confirm: "The two passwords do not match." } }); return; }
      const r = await TE.api("/api/reset-password", { method: "POST", body: { token, password: d.password } });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.toast(r.data.message);
      TE.go("/login");
    });
  });
})();
