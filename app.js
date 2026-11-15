/* TravelEase - Sprint 01 frontend (vanilla JS, hash-routed single page app) */
(function () {
  "use strict";

  const app = document.getElementById("app");
  const nav = document.getElementById("nav");
  const toastEl = document.getElementById("toast");

  const store = {
    get token() { return localStorage.getItem("te_token"); },
    get user() { try { return JSON.parse(localStorage.getItem("te_user")); } catch (e) { return null; } },
    set(token, user) { localStorage.setItem("te_token", token); localStorage.setItem("te_user", JSON.stringify(user)); },
    clear() { localStorage.removeItem("te_token"); localStorage.removeItem("te_user"); },
  };

  // ---------------------------------------------------------------- helpers
  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  const money = (n) => "PKR " + Number(n).toLocaleString("en-US", { maximumFractionDigits: 0 });
  const icon = (type) => (type === "package" ? "🧳" : "🏨");

  function toast(message) {
    toastEl.textContent = message;
    toastEl.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => toastEl.classList.remove("show"), 2800);
  }

  async function api(path, options) {
    options = options || {};
    const headers = { "Content-Type": "application/json" };
    if (store.token) headers.Authorization = "Bearer " + store.token;
    try {
      const res = await fetch(path, {
        method: options.method || "GET",
        headers,
        body: options.body ? JSON.stringify(options.body) : undefined,
      });
      let data = {};
      try { data = await res.json(); } catch (e) { /* empty body */ }
      if (res.status === 401 && store.token) { store.clear(); renderNav(); }
      return { ok: res.ok, status: res.status, data };
    } catch (e) {
      return { ok: false, status: 0, data: { error: "Cannot reach the server. Is it running?" } };
    }
  }

  function banner(kind, text) {
    return '<div class="banner ' + kind + '" role="alert">' + esc(text) + "</div>";
  }

  function field(name, label, opts) {
    opts = opts || {};
    const type = opts.type || "text";
    const value = opts.value == null ? "" : opts.value;
    let control;
    if (type === "textarea") {
      control = '<textarea id="f-' + name + '" name="' + name + '" rows="4">' + esc(value) + "</textarea>";
    } else if (type === "select") {
      control = '<select id="f-' + name + '" name="' + name + '">' + opts.options.map((o) =>
        '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(value) ? " selected" : "") + ">" + esc(o[1]) + "</option>").join("") + "</select>";
    } else {
      control = '<input id="f-' + name + '" name="' + name + '" type="' + type + '" value="' + esc(value) + '"' +
        (opts.attrs ? " " + opts.attrs : "") + ">";
    }
    return '<div class="field" data-field="' + name + '"><label for="f-' + name + '">' + esc(label) +
      '</label>' + control + '<span class="field-error"></span></div>';
  }

  function showErrors(form, data) {
    form.querySelectorAll(".field").forEach((f) => { f.classList.remove("invalid"); f.querySelector(".field-error").textContent = ""; });
    const box = form.querySelector(".form-banner");
    if (box) box.innerHTML = "";
    const fields = (data && data.fields) || {};
    Object.keys(fields).forEach((k) => {
      const f = form.querySelector('[data-field="' + k + '"]');
      if (f) { f.classList.add("invalid"); f.querySelector(".field-error").textContent = fields[k]; }
    });
    if (box && data && data.error) box.innerHTML = banner("error", data.error);
  }

  function formData(form) {
    const out = {};
    new FormData(form).forEach((v, k) => { out[k] = v; });
    return out;
  }

  function hashParts() {
    const raw = location.hash.replace(/^#/, "") || "/";
    const [path, query] = raw.split("?");
    return { path, params: new URLSearchParams(query || "") };
  }

  function go(path) { location.hash = "#" + path; }

  function requireRole(role) {
    const user = store.user;
    if (!user) { go("/login"); return false; }
    if (user.role !== role) {
      app.innerHTML = '<div class="card empty"><h2>Access denied</h2><p>This page is only for ' + esc(role) + ' accounts.</p><a class="btn" href="#/">Back to home</a></div>';
      return false;
    }
    return true;
  }

  // -------------------------------------------------------------------- nav
  function renderNav() {
    const user = store.user;
    const { path } = hashParts();
    const link = (href, text) => '<a href="#' + href + '"' + (path === href ? ' class="active"' : "") + ">" + text + "</a>";
    let html = link("/", "Search trips");
    if (!user) {
      html += link("/login", "Login") + link("/register", "Register");
    } else {
      if (user.role === "customer") html += link("/bookings", "My Bookings");
      if (user.role === "provider") html += link("/provider", "My Listings");
      if (user.role === "admin") html += link("/admin", "Approvals");
      html += '<span class="who">' + esc(user.name) + " (" + esc(user.role) + ")</span>" +
        '<button type="button" id="logout-btn">Logout</button>';
    }
    nav.innerHTML = html;
    const btn = document.getElementById("logout-btn");
    if (btn) btn.onclick = async () => {
      await api("/api/logout", { method: "POST" });
      store.clear(); renderNav(); toast("You have been logged out."); go("/login");
    };
  }

  // ------------------------------------------------------------------ pages
  function listingCard(l, params) {
    const q = params ? "?" + params.toString() : "";
    return '<article class="card listing-card">' +
      '<div class="thumb ' + esc(l.type) + '" aria-hidden="true">' + icon(l.type) + "</div>" +
      '<div class="body"><div class="row"><h3>' + esc(l.title) + '</h3><span class="badge ' + esc(l.type) + '">' + esc(l.type) + "</span></div>" +
      '<div class="meta">📍 ' + esc(l.destination) + " &middot; up to " + esc(l.capacity) + " guests</div>" +
      '<div class="rating">★ ' + Number(l.rating || 0).toFixed(1) + "</div>" +
      '<div class="price">' + money(l.price) + " <small>/ night</small></div>" +
      '<a class="btn small" href="#/listing/' + l.id + q + '">View details</a></div></article>';
  }

  async function pageHome() {
    const params = hashParts().params;
    app.innerHTML =
      '<section class="hero"><h1>Find your next trip</h1><p>Search hotels and tour packages across Pakistan.</p>' +
      '<form class="search" id="search-form" novalidate>' +
      field("destination", "Destination", { value: params.get("destination") || "", attrs: 'placeholder="e.g. Hunza"' }) +
      field("check_in", "Check-in", { type: "date", value: params.get("check_in") || "" }) +
      field("check_out", "Check-out", { type: "date", value: params.get("check_out") || "" }) +
      field("type", "Type", { type: "select", value: params.get("type") || "", options: [["", "Any"], ["hotel", "Hotel"], ["package", "Tour package"]] }) +
      field("max_price", "Max price / night", { type: "number", value: params.get("max_price") || "", attrs: 'min="0" placeholder="Any"' }) +
      field("min_rating", "Min rating", { type: "select", value: params.get("min_rating") || "", options: [["", "Any"], ["3", "3+"], ["4", "4+"], ["4.5", "4.5+"]] }) +
      '<button class="btn accent" type="submit">Search</button></form>' +
      '<div class="form-banner" style="margin-top:10px"></div></section>' +
      '<div id="results" aria-live="polite"></div>';
    const form = document.getElementById("search-form");
    const results = document.getElementById("results");

    async function run() {
      const q = new URLSearchParams();
      const d = formData(form);
      Object.keys(d).forEach((k) => { if (String(d[k]).trim() !== "") q.set(k, String(d[k]).trim()); });
      results.innerHTML = '<p class="hint">Searching...</p>';
      const res = await api("/api/listings?" + q.toString());
      if (!res.ok) {
        const fields = res.data.fields || {};
        if (fields.dates) { form.querySelector('[data-field="check_out"] .field-error').textContent = fields.dates; }
        results.innerHTML = banner("error", res.data.error || "Search failed.");
        return;
      }
      form.querySelectorAll(".field-error").forEach((e) => { e.textContent = ""; });
      const carry = new URLSearchParams();
      ["check_in", "check_out"].forEach((k) => { if (q.get(k)) carry.set(k, q.get(k)); });
      const list = res.data.listings;
      if (!list.length) {
        results.innerHTML = '<div class="card empty"><h2>No trips found</h2><p>Try a different destination, dates or filters.</p></div>';
        return;
      }
      results.innerHTML = '<p class="hint">' + list.length + " trip(s) found</p><div class=\"grid\">" +
        list.map((l) => listingCard(l, carry)).join("") + "</div>";
    }
    form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
    run();
  }

  async function pageListing(id) {
    const params = hashParts().params;
    app.innerHTML = '<p class="hint">Loading...</p>';
    const res = await api("/api/listings/" + id);
    if (!res.ok) {
      app.innerHTML = '<div class="card empty"><h2>Trip not found</h2><a class="btn" href="#/">Back to search</a></div>';
      return;
    }
    const l = res.data.listing;
    const user = store.user;
    const booked = (l.booked_ranges || []).map((b) => esc(b.check_in) + " to " + esc(b.check_out)).join("; ");
    let side;
    if (!user) {
      side = '<div class="card"><h2>Book this trip</h2><p>Please log in as a customer to book.</p><a class="btn" href="#/login">Log in</a> <a class="btn ghost" href="#/register">Register</a></div>';
    } else if (user.role !== "customer") {
      side = '<div class="card"><h2>Booking</h2><p class="hint">Only customer accounts can book trips.</p></div>';
    } else if (l.status !== "approved") {
      side = '<div class="card"><h2>Booking</h2><p class="hint">This listing is not approved yet.</p></div>';
    } else {
      side = '<div class="card"><h2>Book this trip</h2><form id="book-form" novalidate><div class="form-banner"></div>' +
        field("check_in", "Check-in", { type: "date", value: params.get("check_in") || "" }) +
        field("check_out", "Check-out", { type: "date", value: params.get("check_out") || "" }) +
        field("guests", "Guests", { type: "number", value: 1, attrs: 'min="1" max="' + esc(l.capacity) + '"' }) +
        '<p class="price" id="total-line"></p>' +
        '<button class="btn accent" type="submit">Confirm booking</button>' +
        '<p class="hint">Payment is simulated in Sprint 01. Online payment arrives in Iteration 02.</p></form></div>';
    }
    app.innerHTML = '<p><a href="#/">&larr; Back to search</a></p><div class="two-col">' +
      '<div class="card"><div class="row"><h2>' + esc(l.title) + '</h2><span class="badge ' + esc(l.status) + '">' + esc(l.status) + "</span></div>" +
      '<div class="thumb ' + esc(l.type) + '" style="height:130px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:3rem;background:#e9f5f9">' + icon(l.type) + "</div>" +
      '<p class="meta">📍 ' + esc(l.destination) + ' &middot; <span class="badge ' + esc(l.type) + '">' + esc(l.type) + "</span> &middot; by " + esc(l.provider_name) + "</p>" +
      '<p class="rating">★ ' + Number(l.rating || 0).toFixed(1) + '</p><p class="price">' + money(l.price) + " <small>/ night</small></p>" +
      "<p><strong>Capacity:</strong> up to " + esc(l.capacity) + " guests</p><p>" + esc(l.description) + "</p>" +
      (booked ? '<p class="hint"><strong>Already booked:</strong> ' + booked + "</p>" : '<p class="hint">No upcoming bookings - all dates open.</p>') +
      "</div>" + side + "</div>";

    const form = document.getElementById("book-form");
    if (!form) return;
    const totalLine = document.getElementById("total-line");
    function updateTotal() {
      const d = formData(form);
      const a = new Date(d.check_in), b = new Date(d.check_out);
      const nights = Math.round((b - a) / 86400000);
      totalLine.textContent = nights > 0 ? nights + " night(s) = " + money(nights * l.price) : "";
    }
    form.addEventListener("input", updateTotal);
    updateTotal();
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = formData(form);
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      const r = await api("/api/bookings", { method: "POST", body: { listing_id: l.id, check_in: d.check_in, check_out: d.check_out, guests: d.guests } });
      btn.disabled = false;
      if (!r.ok) { showErrors(form, r.data); return; }
      toast("Booking confirmed! Total " + money(r.data.total));
      go("/bookings");
    });
  }

  function pageLogin() {
    app.innerHTML = '<div class="card narrow"><h2>Log in</h2><form id="login-form" novalidate><div class="form-banner"></div>' +
      field("email", "Email", { type: "email" }) + field("password", "Password", { type: "password" }) +
      '<button class="btn" type="submit" style="width:100%">Log in</button></form>' +
      '<p class="hint">New here? <a href="#/register">Create an account</a></p>' +
      '<div class="demo"><strong>Demo accounts</strong><br>Customer: customer@travelease.com / customer123<br>' +
      "Provider: provider@travelease.com / provider123<br>Admin: admin@travelease.com / admin123</div></div>";
    const form = document.getElementById("login-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = formData(form);
      const errs = {};
      if (!d.email.trim()) errs.email = "Email is required.";
      if (!d.password) errs.password = "Password is required.";
      if (Object.keys(errs).length) { showErrors(form, { fields: errs }); return; }
      const r = await api("/api/login", { method: "POST", body: d });
      if (!r.ok) { showErrors(form, r.data); return; }
      store.set(r.data.token, r.data.user);
      renderNav();
      toast("Welcome, " + r.data.user.name + "!");
      go({ customer: "/", provider: "/provider", admin: "/admin" }[r.data.user.role]);
    });
  }

  function pageRegister() {
    app.innerHTML = '<div class="card narrow"><h2>Create account</h2><form id="reg-form" novalidate><div class="form-banner"></div>' +
      field("name", "Full name") + field("email", "Email", { type: "email" }) +
      field("password", "Password (min 6 characters)", { type: "password" }) +
      field("role", "I am a", { type: "select", options: [["customer", "Customer (book trips)"], ["provider", "Provider (list hotels / packages)"]] }) +
      '<button class="btn" type="submit" style="width:100%">Register</button></form>' +
      '<p class="hint">Already registered? <a href="#/login">Log in</a></p></div>';
    const form = document.getElementById("reg-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const r = await api("/api/register", { method: "POST", body: formData(form) });
      if (!r.ok) { showErrors(form, r.data); return; }
      toast(r.data.message);
      go("/login");
    });
  }

  async function pageBookings() {
    if (!requireRole("customer")) return;
    app.innerHTML = '<h2>My Bookings</h2><div id="bk"><p class="hint">Loading...</p></div>';
    async function load() {
      const r = await api("/api/bookings");
      const box = document.getElementById("bk");
      if (!r.ok) { box.innerHTML = banner("error", r.data.error || "Could not load bookings."); return; }
      const list = r.data.bookings;
      if (!list.length) { box.innerHTML = '<div class="card empty"><p>You have no bookings yet.</p><a class="btn" href="#/">Find a trip</a></div>'; return; }
      box.innerHTML = '<div class="card table-wrap"><table><thead><tr><th>#</th><th>Trip</th><th>Dates</th><th>Guests</th><th>Total</th><th>Status</th><th></th></tr></thead><tbody>' +
        list.map((b) => "<tr><td>" + b.id + "</td><td><strong>" + esc(b.title) + "</strong><br><span class=\"meta\">" + esc(b.destination) + "</span></td><td>" +
          esc(b.check_in) + " &rarr; " + esc(b.check_out) + "</td><td>" + b.guests + "</td><td>" + money(b.total) + '</td><td><span class="badge ' + esc(b.status) + '">' + esc(b.status) + "</span></td><td>" +
          (b.status === "confirmed" ? '<button class="btn small danger" data-cancel="' + b.id + '">Cancel</button>' : "") + "</td></tr>").join("") + "</tbody></table></div>";
      box.querySelectorAll("[data-cancel]").forEach((btn) => btn.addEventListener("click", async () => {
        if (!confirm("Cancel this booking?")) return;
        const c = await api("/api/bookings/" + btn.dataset.cancel + "/cancel", { method: "POST" });
        toast(c.ok ? "Booking cancelled." : (c.data.error || "Could not cancel."));
        load();
      }));
    }
    load();
  }

  async function pageProvider() {
    if (!requireRole("provider")) return;
    let editing = null;
    app.innerHTML = '<h2>My Listings</h2><div class="two-col"><div id="mine"></div><div class="card" id="lform"></div></div>';

    function renderForm() {
      const l = editing || {};
      document.getElementById("lform").innerHTML = "<h2>" + (editing ? "Edit listing" : "Add listing") + '</h2><form id="listing-form" novalidate><div class="form-banner"></div>' +
        field("title", "Title", { value: l.title }) + field("destination", "Destination", { value: l.destination }) +
        field("type", "Type", { type: "select", value: l.type || "hotel", options: [["hotel", "Hotel"], ["package", "Tour package"]] }) +
        field("price", "Price per night (PKR)", { type: "number", value: l.price, attrs: 'min="1"' }) +
        field("capacity", "Capacity (guests)", { type: "number", value: l.capacity, attrs: 'min="1"' }) +
        field("description", "Description", { type: "textarea", value: l.description }) +
        '<div class="actions"><button class="btn" type="submit">' + (editing ? "Save changes" : "Submit for approval") + "</button>" +
        (editing ? '<button class="btn ghost" type="button" id="cancel-edit">Cancel</button>' : "") + "</div></form>";
      const form = document.getElementById("listing-form");
      const cancel = document.getElementById("cancel-edit");
      if (cancel) cancel.onclick = () => { editing = null; renderForm(); };
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const body = formData(form);
        const r = editing
          ? await api("/api/provider/listings/" + editing.id, { method: "PUT", body })
          : await api("/api/provider/listings", { method: "POST", body });
        if (!r.ok) { showErrors(form, r.data); return; }
        toast(r.data.message);
        editing = null; renderForm(); loadMine();
      });
    }

    let cache = [];
    async function loadMine() {
      const r = await api("/api/provider/listings");
      const box = document.getElementById("mine");
      if (!r.ok) { box.innerHTML = banner("error", r.data.error || "Could not load listings."); return; }
      cache = r.data.listings;
      if (!cache.length) { box.innerHTML = '<div class="card empty"><p>You have not added any listings yet.</p></div>'; return; }
      box.innerHTML = '<div class="grid" style="grid-template-columns:1fr">' + cache.map((l) =>
        '<div class="card"><div class="row"><h3 style="margin:0">' + esc(l.title) + '</h3><span class="badge ' + esc(l.status) + '">' + esc(l.status) + "</span></div>" +
        '<p class="meta">' + esc(l.destination) + " &middot; " + esc(l.type) + " &middot; " + money(l.price) + " / night &middot; " + esc(l.capacity) + " guests</p>" +
        '<div class="actions"><button class="btn small ghost" data-edit="' + l.id + '">Edit</button><button class="btn small danger" data-del="' + l.id + '">Delete</button></div></div>').join("") + "</div>";
      box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => {
        editing = cache.find((x) => x.id === Number(b.dataset.edit)); renderForm(); window.scrollTo({ top: 0, behavior: "smooth" });
      }));
      box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("Delete this listing permanently?")) return;
        const d = await api("/api/provider/listings/" + b.dataset.del, { method: "DELETE" });
        toast(d.ok ? "Listing deleted." : (d.data.error || "Could not delete."));
        loadMine();
      }));
    }
    renderForm();
    loadMine();
  }

  async function pageAdmin() {
    if (!requireRole("admin")) return;
    let filter = "pending";
    app.innerHTML = '<h2>Listing approvals</h2><div class="filters">' +
      '<button class="btn small" data-f="pending">Pending</button><button class="btn small ghost" data-f="approved">Approved</button>' +
      '<button class="btn small ghost" data-f="rejected">Rejected</button><button class="btn small ghost" data-f="">All</button></div><div id="adm"></div>';
    async function load() {
      document.querySelectorAll("[data-f]").forEach((b) => b.classList.toggle("ghost", b.dataset.f !== filter));
      const r = await api("/api/admin/listings" + (filter ? "?status=" + filter : ""));
      const box = document.getElementById("adm");
      if (!r.ok) { box.innerHTML = banner("error", r.data.error || "Could not load listings."); return; }
      const list = r.data.listings;
      if (!list.length) { box.innerHTML = '<div class="card empty"><p>Nothing to show here.</p></div>'; return; }
      box.innerHTML = '<div class="card table-wrap"><table><thead><tr><th>Listing</th><th>Provider</th><th>Price</th><th>Status</th><th></th></tr></thead><tbody>' +
        list.map((l) => "<tr><td><strong>" + esc(l.title) + '</strong><br><span class="meta">' + esc(l.destination) + " &middot; " + esc(l.type) + "</span><br><span class=\"hint\">" + esc(l.description) + "</span></td><td>" +
          esc(l.provider_name) + "</td><td>" + money(l.price) + '</td><td><span class="badge ' + esc(l.status) + '">' + esc(l.status) + '</span></td><td><div class="actions">' +
          (l.status !== "approved" ? '<button class="btn small" data-approve="' + l.id + '">Approve</button>' : "") +
          (l.status !== "rejected" ? '<button class="btn small danger" data-reject="' + l.id + '">Reject</button>' : "") + "</div></td></tr>").join("") + "</tbody></table></div>";
      ["approve", "reject"].forEach((act) => box.querySelectorAll("[data-" + act + "]").forEach((b) => b.addEventListener("click", async () => {
        const x = await api("/api/admin/listings/" + b.dataset[act] + "/" + act, { method: "POST" });
        toast(x.ok ? x.data.message : (x.data.error || "Action failed."));
        load();
      })));
    }
    document.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => { filter = b.dataset.f; load(); }));
    load();
  }

  // ----------------------------------------------------------------- router
  async function route() {
    renderNav();
    const { path } = hashParts();
    window.scrollTo(0, 0);
    let m;
    if (path === "/") return pageHome();
    if (path === "/login") return pageLogin();
    if (path === "/register") return pageRegister();
    if (path === "/bookings") return pageBookings();
    if (path === "/provider") return pageProvider();
    if (path === "/admin") return pageAdmin();
    if ((m = path.match(/^\/listing\/(\d+)$/))) return pageListing(m[1]);
    app.innerHTML = '<div class="card empty"><h2>Page not found</h2><a class="btn" href="#/">Go home</a></div>';
  }

  window.addEventListener("hashchange", route);
  route();
})();
