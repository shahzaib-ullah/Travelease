/* Provider pages: My Listings (CRUD), Bookings & Earnings, Reviews. */
(function () {
  "use strict";
  const TE = window.TE;
  const app = TE.app;
  const PROVIDER = ["provider"];

  function listingForm(l, done) {
    l = l || {};
    const dlg = TE.modal.open(l.id ? "Edit listing" : "Add listing",
      '<form id="lf" novalidate><div class="form-banner"></div>' +
      TE.field("title", "Title", { value: l.title }) + TE.field("destination", "Destination", { value: l.destination }) +
      '<div class="form-row">' + TE.field("type", "Type", { type: "select", value: l.type || "hotel", options: [["hotel", "Hotel"], ["package", "Tour package"]] }) +
      TE.field("price", "Price per night / person (PKR)", { type: "number", value: l.price, attrs: 'min="1" step="1"' }) +
      TE.field("capacity", "Capacity", { type: "number", value: l.capacity, attrs: 'min="1" step="1"' }) + "</div>" +
      TE.field("description", "Description", { type: "textarea", value: l.description, rows: 4 }) +
      (l.id ? '<p class="hint">Saving changes sends the listing back to the admin for re-approval.</p>' : "") +
      '<div class="actions"><button class="btn" type="submit">' + (l.id ? "Save changes" : "Submit for approval") + '</button><button class="btn ghost" type="button" data-c>Cancel</button></div></form>');
    dlg.querySelector("[data-c]").onclick = () => TE.modal.close();
    const form = dlg.querySelector("#lf");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = TE.formData(form);
      const r = l.id ? await TE.api("/api/provider/listings/" + l.id, { method: "PUT", body }) : await TE.api("/api/provider/listings", { method: "POST", body });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.modal.close(); TE.toast(r.data.message); done();
    });
  }

  TE.page("/provider", PROVIDER, function () {
    app.innerHTML = '<div class="page-head"><h2>My Listings</h2><button class="btn" id="add">+ Add listing</button></div><div id="pl"><p class="hint">Loading...</p></div>';
    let items = [];
    async function load() {
      const r = await TE.api("/api/provider/listings");
      const box = document.getElementById("pl");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load listings."); return; }
      items = r.data.listings;
      if (!items.length) { box.innerHTML = '<div class="card empty"><h2>No listings yet</h2><p>Add your first hotel or tour package. The admin will review it before it goes live.</p></div>'; return; }
      box.innerHTML = '<div class="card table-wrap"><table><thead><tr><th>Title</th><th>Destination</th><th>Type</th><th class="num">Price</th><th>Cap.</th><th>Rating</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
        items.map((l) => "<tr><td><strong>" + TE.esc(l.title) + "</strong></td><td>" + TE.esc(l.destination) + "</td><td>" + TE.badge(l.type) + '</td><td class="num">' + TE.money(l.price) + "</td><td>" + l.capacity + "</td><td>" +
          (l.rating ? TE.esc(Number(l.rating).toFixed(1)) + " \u2605 <span class=\"hint\">(" + (l.review_count || 0) + ")</span>" : '<span class="hint">no reviews</span>') + "</td><td>" + TE.badge(l.status) +
          '</td><td><div class="actions"><button class="btn small ghost" data-edit="' + l.id + '">Edit</button><button class="btn small danger" data-del="' + l.id + '">Delete</button></div></td></tr>').join("") + "</tbody></table></div>";
      box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => listingForm(items.find((x) => x.id === Number(b.dataset.edit)), load)));
      box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!confirm("Delete this listing permanently?")) return;
        const d = await TE.api("/api/provider/listings/" + b.dataset.del, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error); load();
      }));
    }
    document.getElementById("add").onclick = () => listingForm(null, load);
    load();
  });

  TE.page("/provider/bookings", PROVIDER, async function () {
    app.innerHTML = '<div class="page-head"><h2>Bookings &amp; Earnings</h2></div><p class="hint">Loading...</p>';
    const r = await TE.api("/api/provider/bookings");
    if (!r.ok) { app.innerHTML = TE.banner("error", r.data.error || "Could not load bookings."); return; }
    const s = r.data.summary, list = r.data.bookings;
    app.innerHTML = '<div class="page-head"><h2>Bookings &amp; Earnings</h2></div><div class="stat-grid">' +
      '<div class="stat"><div class="label">Active bookings</div><div class="value">' + s.active + "</div></div>" +
      '<div class="stat"><div class="label">Awaiting payment</div><div class="value">' + s.awaiting_payment + "</div></div>" +
      '<div class="stat"><div class="label">Earned</div><div class="value">' + TE.money(s.earned) + "</div></div>" +
      '<div class="stat"><div class="label">Refunded</div><div class="value">' + TE.money(s.refunded) + "</div></div>" +
      '<div class="stat accent"><div class="label">Net earnings</div><div class="value">' + TE.money(s.net) + "</div></div></div>" +
      (list.length ? '<div class="card table-wrap"><table><thead><tr><th>#</th><th>Listing</th><th>Customer</th><th>Dates</th><th>Guests</th><th class="num">Total</th><th>Status</th><th>Payment</th></tr></thead><tbody>' +
        list.map((b) => "<tr><td>" + b.id + "</td><td>" + TE.esc(b.title) + "</td><td>" + TE.esc(b.customer_name) + '<br><span class="meta">' + TE.esc(b.customer_email) + "</span></td><td>" +
          TE.esc(TE.date(b.check_in)) + " &rarr; " + TE.esc(TE.date(b.check_out)) + "</td><td>" + b.guests + '</td><td class="num">' + TE.money(b.total) + "</td><td>" + TE.badge(b.status) + "</td><td>" + TE.badge(b.payment_status) + "</td></tr>").join("") +
        "</tbody></table></div>" : '<div class="card empty"><p>No bookings on your listings yet.</p></div>');
  });

  TE.page("/provider/reviews", PROVIDER, async function () {
    app.innerHTML = '<div class="page-head"><h2>Customer Reviews</h2></div><p class="hint">Loading...</p>';
    const r = await TE.api("/api/provider/reviews");
    if (!r.ok) { app.innerHTML = TE.banner("error", r.data.error || "Could not load reviews."); return; }
    const list = r.data.reviews;
    const avg = list.length ? (list.reduce((a, x) => a + x.rating, 0) / list.length).toFixed(1) : "-";
    app.innerHTML = '<div class="page-head"><h2>Customer Reviews</h2></div><div class="stat-grid"><div class="stat"><div class="label">Reviews</div><div class="value">' + list.length +
      '</div></div><div class="stat accent"><div class="label">Average rating</div><div class="value">' + avg + "</div></div></div>" +
      (list.length ? '<div class="card">' + list.map((x) => '<div class="review"><div class="row"><strong>' + TE.esc(x.listing_title) + '</strong><span class="hint">' + TE.esc(TE.date(x.created_at)) + "</span></div>" +
        TE.stars(x.rating) + "<p>" + TE.esc(x.comment) + '</p><span class="meta">by ' + TE.esc(x.customer_name) + "</span></div>").join("") + "</div>" : '<div class="card empty"><p>No reviews yet.</p></div>');
  });
})();
