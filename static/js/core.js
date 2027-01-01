/* TravelEase core: shared helpers, API calls, menu, router. Loaded first; every page file adds routes with TE.page(). */
(function () {
  "use strict";

  const TE = (window.TE = { routes: [] });
  const app = document.getElementById("app");
  const toastEl = document.getElementById("toast");
  const modalEl = document.getElementById("modal");

  // -------------------------------------------------------------- session
  TE.store = {
    get token() { return localStorage.getItem("te_token"); },
    get user() { try { return JSON.parse(localStorage.getItem("te_user")); } catch (e) { return null; } },
    set(token, user) { localStorage.setItem("te_token", token); localStorage.setItem("te_user", JSON.stringify(user)); },
    setUser(user) { localStorage.setItem("te_user", JSON.stringify(user)); },
    clear() { localStorage.removeItem("te_token"); localStorage.removeItem("te_user"); },
  };

  // -------------------------------------------------------------- helpers
  TE.app = app;
  TE.esc = function (value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  };
  TE.money = (n) => "PKR " + Number(n || 0).toLocaleString("en-US", { maximumFractionDigits: 0 });
  TE.icon = (type) => (type === "package" ? "\uD83E\uDDF3" : "\uD83C\uDFE8");
  TE.date = function (s) {
    if (!s) return "-";
    const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return s;
    return new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  };
  TE.stars = function (n) {
    const r = Math.max(0, Math.min(5, Math.round(Number(n) || 0)));
    return '<span class="stars" aria-label="' + r + ' out of 5">' + "\u2605".repeat(r) + "\u2606".repeat(5 - r) + "</span>";
  };
  TE.badge = (text, cls) => '<span class="badge ' + TE.esc(cls || String(text).toLowerCase().replace(/\s+/g, "-")) + '">' + TE.esc(text) + "</span>";
  TE.banner = (kind, text) => '<div class="banner ' + kind + '" role="alert">' + TE.esc(text) + "</div>";
  TE.today = () => new Date().toISOString().slice(0, 10);

  TE.toast = function (message) {
    toastEl.textContent = message;
    toastEl.classList.add("show");
    clearTimeout(TE.toast._t);
    TE.toast._t = setTimeout(() => toastEl.classList.remove("show"), 3200);
  };

  TE.api = async function (path, options) {
    options = options || {};
    const headers = { "Content-Type": "application/json" };
    if (TE.store.token) headers.Authorization = "Bearer " + TE.store.token;
    try {
      const res = await fetch(path, {
        method: options.method || "GET", headers,
        body: options.body ? JSON.stringify(options.body) : undefined,
      });
      let data = {};
      try { data = await res.json(); } catch (e) { /* empty body */ }
      if (res.status === 401 && TE.store.token) {
        TE.store.clear(); TE.chrome(); TE.toast("Your session has ended. Please log in again.");
        if (location.hash !== "#/login") TE.go("/login");
      }
      return { ok: res.ok, status: res.status, data };
    } catch (e) {
      return { ok: false, status: 0, data: { error: "Cannot reach the server. Is it running?" } };
    }
  };

  // -------------------------------------------------------------- forms
  TE.field = function (name, label, opts) {
    opts = opts || {};
    const type = opts.type || "text";
    const value = opts.value == null ? "" : opts.value;
    let control;
    if (type === "textarea") {
      control = '<textarea id="f-' + name + '" name="' + name + '" rows="' + (opts.rows || 4) + '">' + TE.esc(value) + "</textarea>";
    } else if (type === "select") {
      control = '<select id="f-' + name + '" name="' + name + '">' + opts.options.map((o) =>
        '<option value="' + TE.esc(o[0]) + '"' + (String(o[0]) === String(value) ? " selected" : "") + ">" + TE.esc(o[1]) + "</option>").join("") + "</select>";
    } else {
      control = '<input id="f-' + name + '" name="' + name + '" type="' + type + '" value="' + TE.esc(value) + '"' +
        (opts.attrs ? " " + opts.attrs : "") + ">";
    }
    return '<div class="field" data-field="' + name + '"><label for="f-' + name + '">' + TE.esc(label) + "</label>" + control +
      (opts.hint ? '<span class="hint">' + TE.esc(opts.hint) + "</span>" : "") + '<span class="field-error"></span></div>';
  };

  TE.showErrors = function (form, data) {
    form.querySelectorAll(".field").forEach((f) => { f.classList.remove("invalid"); const e = f.querySelector(".field-error"); if (e) e.textContent = ""; });
    const box = form.querySelector(".form-banner");
    if (box) box.innerHTML = "";
    const fields = (data && data.fields) || {};
    Object.keys(fields).forEach((k) => {
      const f = form.querySelector('[data-field="' + k + '"]');
      if (f) { f.classList.add("invalid"); f.querySelector(".field-error").textContent = fields[k]; }
    });
    if (box && data && data.error) box.innerHTML = TE.banner("error", data.error);
  };

  TE.formData = function (form) {
    const out = {};
    new FormData(form).forEach((v, k) => { out[k] = v; });
    return out;
  };

  // star picker used by the review forms
  TE.starInput = function (value) {
    let html = '<div class="field" data-field="rating"><label>Your rating</label><div class="star-input" role="radiogroup" aria-label="Rating">';
    for (let i = 1; i <= 5; i++) html += '<button type="button" data-star="' + i + '" aria-label="' + i + ' star' + (i > 1 ? "s" : "") + '">\u2605</button>';
    return html + '</div><input type="hidden" name="rating" value="' + (value || "") + '"><span class="field-error"></span></div>';
  };
  TE.bindStars = function (root) {
    const hidden = root.querySelector('input[name="rating"]');
    const buttons = root.querySelectorAll("[data-star]");
    const paint = () => buttons.forEach((b) => b.classList.toggle("on", Number(b.dataset.star) <= Number(hidden.value || 0)));
    buttons.forEach((b) => b.addEventListener("click", () => { hidden.value = b.dataset.star; paint(); }));
    paint();
  };

  // -------------------------------------------------------------- dialog
  TE.modal = {
    open(title, html) {
      modalEl.innerHTML = '<div class="modal-head"><h3>' + TE.esc(title) + '</h3><button type="button" class="icon-btn" data-close aria-label="Close">&times;</button></div><div class="modal-body">' + html + "</div>";
      modalEl.querySelector("[data-close]").onclick = () => modalEl.close();
      if (!modalEl.open) modalEl.showModal();
      return modalEl;
    },
    close() { if (modalEl.open) modalEl.close(); },
  };
  modalEl.addEventListener("click", (e) => { if (e.target === modalEl) modalEl.close(); });

  // -------------------------------------------------------------- routing
  TE.hash = function () {
    const raw = location.hash.replace(/^#/, "") || "/";
    const parts = raw.split("?");
    return { path: parts[0], params: new URLSearchParams(parts[1] || "") };
  };
  TE.go = (path) => { location.hash = "#" + path; };

  // TE.page("/listing/:id", ["customer"], handler)  - roles is optional (omit for public pages)
  TE.page = function (pattern, roles, handler) {
    if (typeof roles === "function") { handler = roles; roles = null; }
    const re = new RegExp("^" + pattern.replace(/:[a-z]+/g, "(\\d+)") + "$");
    TE.routes.push({ re, roles, handler });
  };

  function allowed(roles) {
    if (!roles) return true;
    const user = TE.store.user;
    if (!user) { TE.toast("Please log in first."); TE.go("/login"); return false; }
    if (roles.indexOf(user.role) < 0) {
      app.innerHTML = '<div class="card empty"><h2>Access denied</h2><p>This page is only for ' + TE.esc(roles.join(" / ")) +
        ' accounts.</p><a class="btn" href="#/">Back to home</a></div>';
      return false;
    }
    return true;
  }

  // -------------------------------------------------------------- menu
  const MENUS = {
    guest: [["/", "Search trips"]],
    customer: [["/", "Search trips"], ["/bookings", "My Bookings"], ["/wishlist", "Wishlist"], ["/reviews", "My Reviews"], ["/emails", "Emails"]],
    provider: [["/", "Search trips"], ["/provider", "My Listings"], ["/provider/bookings", "Bookings & Earnings"], ["/provider/reviews", "Reviews"], ["/emails", "Emails"]],
    admin: [["/admin", "Dashboard"], ["/admin/listings", "Listings"], ["/admin/users", "Users"], ["/admin/payments", "Payments"],
      ["/admin/coupons", "Coupons"], ["/admin/reviews", "Reviews"], ["/emails", "Emails"], ["/", "Browse trips"]],
  };
  TE.home = function () {
    const u = TE.store.user;
    return u ? { customer: "/", provider: "/provider", admin: "/admin" }[u.role] : "/";
  };

  TE.chrome = function () {
    const user = TE.store.user;
    const { path } = TE.hash();
    const items = MENUS[user ? user.role : "guest"];
    document.getElementById("subnav").innerHTML = items.map((i) =>
      '<a href="#' + i[0] + '"' + (path === i[0] ? ' class="active"' : "") + ">" + i[1] + "</a>").join("");
    const right = document.getElementById("topright");
    if (!user) {
      right.innerHTML = '<a class="btn small ghost-light" href="#/login">Login</a><a class="btn small accent" href="#/register">Register</a>';
    } else {
      right.innerHTML = '<a class="who" href="#/profile" title="My profile">\uD83D\uDC64 ' + TE.esc(user.name) + '<span class="rolechip">' + TE.esc(user.role) +
        '</span></a><button type="button" class="btn small ghost-light" id="logout-btn">Logout</button>';
      document.getElementById("logout-btn").onclick = async () => {
        await TE.api("/api/logout", { method: "POST" });
        TE.store.clear(); TE.chrome(); TE.toast("You have been logged out."); TE.go("/login");
      };
    }
  };

  async function route() {
    TE.chrome();
    const { path, params } = TE.hash();
    window.scrollTo(0, 0);
    for (const r of TE.routes) {
      const m = path.match(r.re);
      if (m) {
        if (!allowed(r.roles)) return;
        return r.handler.apply(null, m.slice(1).concat([params]));
      }
    }
    app.innerHTML = '<div class="card empty"><h2>Page not found</h2><a class="btn" href="#/">Go home</a></div>';
  }

  TE.start = function () {
    window.addEventListener("hashchange", route);
    route();
  };
})();
