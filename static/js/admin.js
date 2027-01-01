/* Admin pages: Dashboard, Listings, Users, Payments, Coupons, Reviews. */
(function () {
  "use strict";
  const TE = window.TE;
  const app = TE.app;
  const ADMIN = ["admin"];

  const stat = (label, value, cls) => '<div class="stat ' + (cls || "") + '"><div class="label">' + label + '</div><div class="value">' + value + "</div></div>";

  // ------------------------------------------------------------ Dashboard
  TE.page("/admin", ADMIN, async function () {
    app.innerHTML = '<div class="page-head"><h2>Admin Dashboard</h2></div><p class="hint">Loading...</p>';
    const r = await TE.api("/api/admin/dashboard");
    if (!r.ok) { app.innerHTML = TE.banner("error", r.data.error || "Could not load the dashboard."); return; }
    const d = r.data;
    const maxM = Math.max.apply(null, d.monthly.map((m) => m.value).concat([1]));
    const maxT = Math.max.apply(null, d.top_destinations.map((t) => t.bookings).concat([1]));
    app.innerHTML = '<div class="page-head"><h2>Admin Dashboard</h2></div>' +
      (d.listings.pending ? '<div class="banner info" role="alert">' + d.listings.pending + ' listing(s) are waiting for approval. <a href="#/admin/listings">Review now</a></div>' : "") +
      '<div class="stat-grid">' + stat("Customers", d.users.customer) + stat("Providers", d.users.provider) + stat("Blocked users", d.users.blocked) +
      stat("Live listings", d.listings.approved) + stat("Active bookings", d.bookings.active) + stat("Awaiting payment", d.bookings.awaiting_payment) +
      stat("Gross revenue", TE.money(d.revenue.gross)) + stat("Refunds", TE.money(d.revenue.refunds)) + stat("Net revenue", TE.money(d.revenue.net), "accent") +
      stat("Reviews", d.reviews.count + " (avg " + d.reviews.average + ")") + "</div>" +
      '<div class="two-col"><div class="card"><h3>Bookings value by month</h3>' + (d.monthly.length ? '<div class="columns">' + d.monthly.map((m) =>
        '<div class="col"><span class="hint">' + TE.money(m.value) + '</span><div class="col-bar" style="height:' + Math.max(6, Math.round(m.value / maxM * 120)) + 'px"></div><span class="meta">' + TE.esc(m.month) + "</span></div>").join("") + "</div>" : '<p class="hint">No data yet.</p>') + "</div>" +
      '<div class="card"><h3>Top destinations</h3><div class="bars">' + (d.top_destinations.length ? d.top_destinations.map((t) =>
        '<div class="bar-row"><span>' + TE.esc(t.destination) + '</span><div class="bar-track"><div class="bar-fill" style="width:' + Math.round(t.bookings / maxT * 100) + '%"></div></div><span>' + t.bookings + "</span></div>").join("") : '<p class="hint">No data yet.</p>') + "</div></div></div>" +
      '<div class="card table-wrap"><h3>Recent bookings</h3><table><thead><tr><th>#</th><th>Trip</th><th>Customer</th><th class="num">Total</th><th>Status</th><th>Payment</th></tr></thead><tbody>' +
      d.recent.map((b) => "<tr><td>" + b.id + "</td><td>" + TE.esc(b.title) + "</td><td>" + TE.esc(b.customer_name) + '</td><td class="num">' + TE.money(b.total) + "</td><td>" + TE.badge(b.status) + "</td><td>" + TE.badge(b.payment_status) + "</td></tr>").join("") + "</tbody></table></div>";
  });

  // ------------------------------------------------------------ Listings
  TE.page("/admin/listings", ADMIN, function () {
    app.innerHTML = '<div class="page-head"><h2>Listings</h2><select id="st" aria-label="Filter by status"><option value="">All statuses</option><option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option></select></div><div id="al"></div>';
    async function load() {
      const st = document.getElementById("st").value;
      const r = await TE.api("/api/admin/listings" + (st ? "?status=" + st : ""));
      const box = document.getElementById("al");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load listings."); return; }
      const list = r.data.listings;
      if (!list.length) { box.innerHTML = '<div class="card empty"><p>No listings match this filter.</p></div>'; return; }
      box.innerHTML = '<div class="card table-wrap"><table><thead><tr><th>Title</th><th>Provider</th><th>Destination</th><th>Type</th><th class="num">Price</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
        list.map((l) => "<tr><td><strong>" + TE.esc(l.title) + "</strong></td><td>" + TE.esc(l.provider_name) + "</td><td>" + TE.esc(l.destination) + "</td><td>" + TE.badge(l.type) + '</td><td class="num">' + TE.money(l.price) + "</td><td>" + TE.badge(l.status) +
          '</td><td><div class="actions">' + (l.status !== "approved" ? '<button class="btn small" data-a="approve" data-id="' + l.id + '">Approve</button>' : "") +
          (l.status !== "rejected" ? '<button class="btn small danger" data-a="reject" data-id="' + l.id + '">Reject</button>' : "") +
          (l.status === "approved" ? '<a class="btn small ghost" href="#/listing/' + l.id + '">View</a>' : "") + "</div></td></tr>").join("") + "</tbody></table></div>";
      box.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", async () => {
        const d = await TE.api("/api/admin/listings/" + b.dataset.id + "/" + b.dataset.a, { method: "POST" });
        TE.toast(d.ok ? d.data.message : d.data.error); load();
      }));
    }
    document.getElementById("st").onchange = load;
    load();
  });

  // ------------------------------------------------------------ Users
  function userForm(u, done) {
    u = u || {};
    const dlg = TE.modal.open(u.id ? "Edit user" : "Add user",
      '<form id="uf" novalidate><div class="form-banner"></div>' + TE.field("name", "Full name", { value: u.name }) + TE.field("email", "Email", { type: "email", value: u.email }) +
      TE.field("role", "Role", { type: "select", value: u.role || "customer", options: [["customer", "Customer"], ["provider", "Provider"], ["admin", "Admin"]] }) +
      TE.field("password", u.id ? "New password (optional)" : "Password", { type: "password", hint: "At least 6 characters" }) +
      '<div class="actions"><button class="btn" type="submit">' + (u.id ? "Save changes" : "Create user") + '</button><button class="btn ghost" type="button" data-c>Cancel</button></div></form>');
    dlg.querySelector("[data-c]").onclick = () => TE.modal.close();
    const form = dlg.querySelector("#uf");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = TE.formData(form);
      const r = u.id ? await TE.api("/api/admin/users/" + u.id, { method: "PUT", body }) : await TE.api("/api/admin/users", { method: "POST", body });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.modal.close(); TE.toast(r.data.message); done();
    });
  }

  TE.page("/admin/users", ADMIN, function () {
    app.innerHTML = '<div class="page-head"><h2>Users</h2><button class="btn" id="add">+ Add user</button></div>' +
      '<div class="toolbar"><input id="q" type="search" placeholder="Search name or email" aria-label="Search users"><select id="rl" aria-label="Filter by role"><option value="">All roles</option><option value="customer">Customers</option><option value="provider">Providers</option><option value="admin">Admins</option></select></div><div id="ul"></div>';
    let users = [], timer;
    async function load() {
      const q = document.getElementById("q").value.trim(), rl = document.getElementById("rl").value;
      const r = await TE.api("/api/admin/users?q=" + encodeURIComponent(q) + "&role=" + rl);
      const box = document.getElementById("ul");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load users."); return; }
      users = r.data.users;
      if (!users.length) { box.innerHTML = '<div class="card empty"><p>No users found.</p></div>'; return; }
      box.innerHTML = '<div class="card table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Bookings</th><th>Listings</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
        users.map((u) => "<tr><td><strong>" + TE.esc(u.name) + "</strong></td><td>" + TE.esc(u.email) + "</td><td>" + TE.badge(u.role) + "</td><td>" + u.bookings + "</td><td>" + u.listings + "</td><td>" + (u.blocked ? TE.badge("blocked") : TE.badge("active")) +
          '</td><td><div class="actions"><button class="btn small ghost" data-edit="' + u.id + '">Edit</button>' +
          (u.role !== "admin" ? '<button class="btn small ' + (u.blocked ? "" : "danger") + '" data-block="' + u.id + '">' + (u.blocked ? "Unblock" : "Block") + '</button><button class="btn small ghost" data-del="' + u.id + '">Delete</button>' : "") + "</div></td></tr>").join("") + "</tbody></table></div>";
      box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => userForm(users.find((x) => x.id === Number(b.dataset.edit)), load)));
      box.querySelectorAll("[data-block]").forEach((b) => b.addEventListener("click", async () => {
        const u = users.find((x) => x.id === Number(b.dataset.block));
        if (!u.blocked && !confirm("Block " + u.name + "? They will be logged out and cannot log in.")) return;
        const d = await TE.api("/api/admin/users/" + u.id + (u.blocked ? "/unblock" : "/block"), { method: "POST" });
        TE.toast(d.ok ? d.data.message : d.data.error); load();
      }));
      box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("Delete this user permanently?")) return;
        const d = await TE.api("/api/admin/users/" + b.dataset.del, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error); load();
      }));
    }
    document.getElementById("add").onclick = () => userForm(null, load);
    document.getElementById("q").oninput = () => { clearTimeout(timer); timer = setTimeout(load, 250); };
    document.getElementById("rl").onchange = load;
    load();
  });

  // ------------------------------------------------------------ Payments
  TE.page("/admin/payments", ADMIN, function () {
    app.innerHTML = '<div class="page-head"><h2>Payments &amp; Refunds</h2><select id="ty" aria-label="Filter by type"><option value="">All</option><option value="payment">Payments</option><option value="refund">Refunds</option></select></div><div id="ap"></div>';
    let all = null;
    function draw() {
      const ty = document.getElementById("ty").value;
      const p = all.payments.filter((x) => !ty || x.type === ty);
      const s = all.summary;
      document.getElementById("ap").innerHTML = '<div class="stat-grid">' + stat("Collected", TE.money(s.paid)) + stat("Refunded", TE.money(s.refunded)) + stat("Net", TE.money(s.net), "accent") + "</div>" +
        (p.length ? '<div class="card table-wrap"><table><thead><tr><th>Date</th><th>Reference</th><th>Customer</th><th>Trip</th><th>Method</th><th>Type</th><th class="num">Amount</th></tr></thead><tbody>' +
          p.map((x) => "<tr><td>" + TE.esc(TE.date(x.created_at)) + "</td><td>" + TE.esc(x.reference) + "</td><td>" + TE.esc(x.customer_name) + "</td><td>" + TE.esc(x.listing_title || "-") + "</td><td>" + TE.esc(x.method) + "</td><td>" + TE.badge(x.type) +
            '</td><td class="num">' + (x.type === "refund" ? "- " : "") + TE.money(x.amount) + "</td></tr>").join("") + "</tbody></table></div>" : '<div class="card empty"><p>No transactions.</p></div>');
    }
    (async () => {
      const r = await TE.api("/api/payments");
      if (!r.ok) { document.getElementById("ap").innerHTML = TE.banner("error", r.data.error || "Could not load payments."); return; }
      all = r.data; draw();
      document.getElementById("ty").onchange = draw;
    })();
  });

  // ------------------------------------------------------------ Coupons
  function couponForm(c, done) {
    c = c || {};
    const dlg = TE.modal.open(c.id ? "Edit coupon" : "Add coupon",
      '<form id="cf" novalidate><div class="form-banner"></div>' + TE.field("code", "Code", { value: c.code, attrs: 'style="text-transform:uppercase"' }) +
      '<div class="form-row">' + TE.field("discount_type", "Discount type", { type: "select", value: c.discount_type || "percent", options: [["percent", "Percent (%)"], ["fixed", "Fixed amount (PKR)"]] }) +
      TE.field("value", "Value", { type: "number", value: c.value, attrs: 'min="1" step="any"' }) + "</div>" +
      '<div class="form-row">' + TE.field("expires_on", "Expiry date (optional)", { type: "date", value: c.expires_on }) + TE.field("max_uses", "Usage limit (optional)", { type: "number", value: c.max_uses, attrs: 'min="1" step="1"' }) + "</div>" +
      '<label class="check"><input type="checkbox" name="active"' + (c.id && !c.active ? "" : " checked") + "> Active</label>" +
      '<div class="actions"><button class="btn" type="submit">' + (c.id ? "Save changes" : "Create coupon") + '</button><button class="btn ghost" type="button" data-c>Cancel</button></div></form>');
    dlg.querySelector("[data-c]").onclick = () => TE.modal.close();
    const form = dlg.querySelector("#cf");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = TE.formData(form);
      body.active = form.elements.active.checked;
      const r = c.id ? await TE.api("/api/admin/coupons/" + c.id, { method: "PUT", body }) : await TE.api("/api/admin/coupons", { method: "POST", body });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.modal.close(); TE.toast(r.data.message); done();
    });
  }

  TE.page("/admin/coupons", ADMIN, function () {
    app.innerHTML = '<div class="page-head"><h2>Coupons</h2><button class="btn" id="add">+ Add coupon</button></div><div id="cl"></div>';
    let items = [];
    async function load() {
      const r = await TE.api("/api/admin/coupons");
      const box = document.getElementById("cl");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load coupons."); return; }
      items = r.data.coupons;
      if (!items.length) { box.innerHTML = '<div class="card empty"><p>No coupons yet.</p></div>'; return; }
      const today = TE.today();
      box.innerHTML = '<div class="card table-wrap"><table><thead><tr><th>Code</th><th>Discount</th><th>Expires</th><th>Used</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
        items.map((c) => {
          const expired = c.expires_on && c.expires_on < today;
          const full = c.max_uses && c.used_count >= c.max_uses;
          const status = !c.active ? ["inactive", "blocked"] : expired ? ["expired", "rejected"] : full ? ["used up", "rejected"] : ["active", "active"];
          return "<tr><td><strong>" + TE.esc(c.code) + "</strong></td><td>" + (c.discount_type === "percent" ? c.value + "%" : TE.money(c.value)) + "</td><td>" + (c.expires_on ? TE.esc(TE.date(c.expires_on)) : "Never") + "</td><td>" +
            c.used_count + (c.max_uses ? " / " + c.max_uses : "") + "</td><td>" + TE.badge(status[0], status[1]) + '</td><td><div class="actions"><button class="btn small ghost" data-edit="' + c.id + '">Edit</button><button class="btn small danger" data-del="' + c.id + '">Delete</button></div></td></tr>';
        }).join("") + "</tbody></table></div>";
      box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => couponForm(items.find((x) => x.id === Number(b.dataset.edit)), load)));
      box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("Delete this coupon?")) return;
        const d = await TE.api("/api/admin/coupons/" + b.dataset.del, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error); load();
      }));
    }
    document.getElementById("add").onclick = () => couponForm(null, load);
    load();
  });

  // ------------------------------------------------------------ Reviews
  TE.page("/admin/reviews", ADMIN, function () {
    app.innerHTML = '<div class="page-head"><h2>Review Moderation</h2></div><div id="ar"></div>';
    async function load() {
      const r = await TE.api("/api/admin/reviews");
      const box = document.getElementById("ar");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load reviews."); return; }
      const list = r.data.reviews;
      if (!list.length) { box.innerHTML = '<div class="card empty"><p>No reviews yet.</p></div>'; return; }
      box.innerHTML = '<div class="card">' + list.map((x) => '<div class="review"><div class="row"><strong>' + TE.esc(x.listing_title) + '</strong><span class="hint">' + TE.esc(TE.date(x.created_at)) + "</span></div>" + TE.stars(x.rating) +
        "<p>" + TE.esc(x.comment) + '</p><div class="row"><span class="meta">by ' + TE.esc(x.customer_name) + '</span><button class="btn small danger" data-del="' + x.id + '">Remove</button></div></div>').join("") + "</div>";
      box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("Remove this review? This cannot be undone.")) return;
        const d = await TE.api("/api/reviews/" + b.dataset.del, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error); load();
      }));
    }
    load();
  });
})();
