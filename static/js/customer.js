/* Customer pages: My Bookings, Payment, Wishlist, My Reviews. */
(function () {
  "use strict";
  const TE = window.TE;
  const app = TE.app;
  const CUSTOMER = ["customer"];

  function reviewDialog(booking, review, done) {
    const editing = !!review;
    const dlg = TE.modal.open(editing ? "Edit your review" : "Review your trip",
      '<p class="meta">' + TE.esc(editing ? review.listing_title : booking.title) + "</p>" +
      '<form id="review-form" novalidate><div class="form-banner"></div>' + TE.starInput(editing ? review.rating : "") +
      TE.field("comment", "Your comment", { type: "textarea", value: editing ? review.comment : "", rows: 4, hint: "3 to 500 characters" }) +
      '<div class="actions"><button class="btn" type="submit">' + (editing ? "Save changes" : "Publish review") + '</button>' +
      '<button class="btn ghost" type="button" data-close2>Cancel</button></div></form>');
    TE.bindStars(dlg);
    dlg.querySelector("[data-close2]").onclick = () => TE.modal.close();
    const form = dlg.querySelector("#review-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = TE.formData(form);
      const body = { rating: d.rating, comment: d.comment };
      const r = editing ? await TE.api("/api/reviews/" + review.id, { method: "PUT", body })
        : await TE.api("/api/reviews", { method: "POST", body: Object.assign({ booking_id: booking.id }, body) });
      if (!r.ok) { TE.showErrors(form, r.data); return; }
      TE.modal.close(); TE.toast(r.data.message); done();
    });
  }

  // ------------------------------------------------------------ My Bookings
  TE.page("/bookings", CUSTOMER, function () {
    app.innerHTML = '<div class="page-head"><h2>My Bookings</h2><a class="btn" href="#/">Find a trip</a></div><div id="bk"><p class="hint">Loading...</p></div>' +
      '<div class="page-head" style="margin-top:26px"><h2>Payment history</h2></div><div id="pay-hist"></div>';
    let refundDays = 2;

    async function load() {
      const r = await TE.api("/api/bookings");
      const box = document.getElementById("bk");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load bookings."); return; }
      refundDays = r.data.refund_days;
      const list = r.data.bookings;
      if (!list.length) { box.innerHTML = '<div class="card empty"><p>You have no bookings yet.</p><a class="btn" href="#/">Find a trip</a></div>'; loadPayments(); return; }
      box.innerHTML = TE.banner("info", "Cancel at least " + refundDays + " days before check-in for a full refund of paid bookings.") +
        '<div class="card table-wrap"><table><thead><tr><th>#</th><th>Trip</th><th>Dates</th><th>Guests</th><th class="num">Total</th><th>Status</th><th>Payment</th><th>Actions</th></tr></thead><tbody>' +
        list.map((b) => "<tr><td>" + b.id + '</td><td><a href="#/listing/' + b.listing_id + '"><strong>' + TE.esc(b.title) + '</strong></a><br><span class="meta">' + TE.esc(b.destination) + "</span></td><td>" +
          TE.esc(TE.date(b.check_in)) + " &rarr; " + TE.esc(TE.date(b.check_out)) + "</td><td>" + b.guests + '</td><td class="num">' + TE.money(b.total) +
          (b.discount > 0 ? '<br><span class="hint">saved ' + TE.money(b.discount) + " (" + TE.esc(b.coupon_code) + ")</span>" : "") + "</td><td>" +
          TE.badge(b.completed ? "completed" : b.status, b.completed ? "active" : b.status) + "</td><td>" + TE.badge(b.payment_status) + '</td><td><div class="actions">' +
          (b.can_pay ? '<a class="btn small accent" href="#/pay/' + b.id + '">Pay now</a>' : "") +
          (b.can_cancel ? '<button class="btn small danger" data-cancel="' + b.id + '">Cancel</button>' : "") +
          (b.can_review ? '<button class="btn small" data-review="' + b.id + '">Write review</button>' : "") +
          (b.review_id ? '<a class="btn small ghost" href="#/reviews">Your review</a>' : "") +
          (b.status === "cancelled" && b.payment_status === "unpaid" ? '<button class="btn small ghost" data-remove="' + b.id + '">Remove</button>' : "") +
          "</div></td></tr>").join("") + "</tbody></table></div>";

      box.querySelectorAll("[data-cancel]").forEach((btn) => btn.addEventListener("click", async () => {
        const b = list.find((x) => x.id === Number(btn.dataset.cancel));
        let msg = "Cancel this booking? The dates will become available again.";
        if (b.payment_status === "paid") msg += b.refundable ? "\n\nYou will receive a full refund of " + TE.money(b.total) + "." : "\n\nNo refund is due because check-in is less than " + refundDays + " days away.";
        if (!confirm(msg)) return;
        const c = await TE.api("/api/bookings/" + b.id + "/cancel", { method: "POST" });
        TE.toast(c.ok ? c.data.message : (c.data.error || "Could not cancel."));
        load();
      }));
      box.querySelectorAll("[data-review]").forEach((btn) => btn.addEventListener("click", () =>
        reviewDialog(list.find((x) => x.id === Number(btn.dataset.review)), null, load)));
      box.querySelectorAll("[data-remove]").forEach((btn) => btn.addEventListener("click", async () => {
        if (!confirm("Remove this cancelled booking from your list?")) return;
        const d = await TE.api("/api/bookings/" + btn.dataset.remove, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error);
        load();
      }));
      loadPayments();
    }

    async function loadPayments() {
      const r = await TE.api("/api/payments");
      const box = document.getElementById("pay-hist");
      if (!r.ok) { box.innerHTML = ""; return; }
      const p = r.data.payments;
      if (!p.length) { box.innerHTML = '<div class="card empty"><p>No payments yet.</p></div>'; return; }
      box.innerHTML = '<div class="stat-grid"><div class="stat"><div class="label">Paid</div><div class="value">' + TE.money(r.data.summary.paid) + '</div></div>' +
        '<div class="stat"><div class="label">Refunded</div><div class="value">' + TE.money(r.data.summary.refunded) + '</div></div>' +
        '<div class="stat accent"><div class="label">Net spent</div><div class="value">' + TE.money(r.data.summary.net) + "</div></div></div>" +
        '<div class="card table-wrap"><table><thead><tr><th>Date</th><th>Reference</th><th>Trip</th><th>Method</th><th>Type</th><th class="num">Amount</th></tr></thead><tbody>' +
        p.map((x) => "<tr><td>" + TE.esc(TE.date(x.created_at)) + "</td><td>" + TE.esc(x.reference) + "</td><td>" + TE.esc(x.listing_title || "-") + "</td><td>" +
          TE.esc(x.method) + "</td><td>" + TE.badge(x.type) + '</td><td class="num">' + (x.type === "refund" ? "- " : "") + TE.money(x.amount) + "</td></tr>").join("") + "</tbody></table></div>";
    }
    load();
  });

  // ------------------------------------------------------------ Payment page
  TE.page("/pay/:id", CUSTOMER, async function (id) {
    app.innerHTML = '<p class="hint">Loading...</p>';
    const r = await TE.api("/api/bookings");
    const b = r.ok && r.data.bookings.find((x) => x.id === Number(id));
    if (!b) { app.innerHTML = '<div class="card empty"><h2>Booking not found</h2><a class="btn" href="#/bookings">My Bookings</a></div>'; return; }
    if (!b.can_pay) {
      app.innerHTML = '<div class="card empty"><h2>' + (b.payment_status === "paid" ? "This booking is already paid" : "This booking cannot be paid") + '</h2><a class="btn" href="#/bookings">My Bookings</a></div>';
      return;
    }
    const nights = Math.round((new Date(b.check_out) - new Date(b.check_in)) / 86400000);
    app.innerHTML = '<p><a href="#/bookings">&larr; My Bookings</a></p><div class="two-col"><div class="card"><h2>Payment</h2>' +
      '<form id="pay-form" novalidate><div class="form-banner"></div><label>Payment method</label><div class="methods" id="methods">' +
      '<label class="method selected"><input type="radio" name="method" value="card" checked>\uD83D\uDCB3 Card</label>' +
      '<label class="method"><input type="radio" name="method" value="jazzcash">JazzCash</label>' +
      '<label class="method"><input type="radio" name="method" value="easypaisa">EasyPaisa</label></div>' +
      '<div class="field-error" data-method-error></div><div id="method-fields"></div>' +
      '<button class="btn accent block" type="submit">Pay ' + TE.money(b.total) + '</button>' +
      '<p class="hint">Demo gateway: no real money moves and card numbers are not stored. Test card 4242 4242 4242 4242, any future expiry, any CVV.</p></form></div>' +
      '<div class="card summary"><h3>Order summary</h3><p><strong>' + TE.esc(b.title) + '</strong><br><span class="meta">' + TE.esc(b.destination) + "</span></p><dl>" +
      "<dt>Check-in</dt><dd>" + TE.esc(TE.date(b.check_in)) + "</dd><dt>Check-out</dt><dd>" + TE.esc(TE.date(b.check_out)) + "</dd><dt>Guests</dt><dd>" + b.guests + "</dd>" +
      "<dt>" + nights + " night(s)</dt><dd>" + TE.money(b.subtotal) + "</dd>" +
      (b.discount > 0 ? "<dt>Coupon " + TE.esc(b.coupon_code) + "</dt><dd>- " + TE.money(b.discount) + "</dd>" : "") +
      '<dt class="total">Total</dt><dd class="total">' + TE.money(b.total) + "</dd></dl>" +
      '<p class="hint" style="margin-top:12px">Free cancellation until ' + r.data.refund_days + ' days before check-in. <a href="#/bookings">Pay later</a></p></div></div>';

    const form = document.getElementById("pay-form");
    const fields = document.getElementById("method-fields");
    function renderFields() {
      const method = form.elements.method.value;
      form.querySelectorAll(".method").forEach((m) => m.classList.toggle("selected", m.querySelector("input").checked));
      fields.innerHTML = method === "card"
        ? TE.field("card_name", "Name on card") + TE.field("card_number", "Card number", { attrs: 'inputmode="numeric" maxlength="19" placeholder="4242 4242 4242 4242"' }) +
          '<div class="form-row">' + TE.field("expiry", "Expiry (MM/YY)", { attrs: 'maxlength="5" placeholder="12/30"' }) + TE.field("cvv", "CVV", { type: "password", attrs: 'inputmode="numeric" maxlength="4"' }) + "</div>"
        : TE.field("wallet_number", (method === "jazzcash" ? "JazzCash" : "EasyPaisa") + " mobile number", { attrs: 'inputmode="numeric" maxlength="11" placeholder="03XXXXXXXXX"' });
      const num = form.elements.card_number;
      if (num) num.addEventListener("input", () => { num.value = num.value.replace(/\D/g, "").slice(0, 16).replace(/(.{4})/g, "$1 ").trim(); });
      const exp = form.elements.expiry;
      if (exp) exp.addEventListener("input", () => { let v = exp.value.replace(/\D/g, "").slice(0, 4); if (v.length > 2) v = v.slice(0, 2) + "/" + v.slice(2); exp.value = v; });
    }
    form.querySelectorAll('input[name="method"]').forEach((i) => i.addEventListener("change", renderFields));
    renderFields();
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      const res = await TE.api("/api/bookings/" + b.id + "/pay", { method: "POST", body: TE.formData(form) });
      btn.disabled = false;
      if (!res.ok) { TE.showErrors(form, res.data); return; }
      app.innerHTML = '<div class="card narrow receipt"><div class="tick">\u2713</div><h2>Payment successful</h2><p>' + TE.esc(res.data.message) + "</p>" +
        '<div class="summary"><dl><dt>Reference</dt><dd>' + TE.esc(res.data.reference) + "</dd><dt>Amount paid</dt><dd>" + TE.money(res.data.amount) + "</dd><dt>Trip</dt><dd>" + TE.esc(b.title) + "</dd></dl></div>" +
        '<p class="hint">A receipt was sent to your Emails.</p><a class="btn" href="#/bookings">View my bookings</a> <a class="btn ghost" href="#/emails">Open emails</a></div>';
      TE.toast("Payment successful.");
    });
  });

  // ------------------------------------------------------------ Wishlist
  TE.page("/wishlist", CUSTOMER, async function () {
    app.innerHTML = '<div class="page-head"><h2>My Wishlist</h2><a class="btn" href="#/">Find more trips</a></div><div id="wl"><p class="hint">Loading...</p></div>';
    const r = await TE.api("/api/wishlist");
    const box = document.getElementById("wl");
    if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load your wishlist."); return; }
    function draw(list) {
      if (!list.length) { box.innerHTML = '<div class="card empty"><h2>Your wishlist is empty</h2><p>Tap the heart on a trip to save it here for later.</p><a class="btn" href="#/">Browse trips</a></div>'; return; }
      box.innerHTML = '<p class="hint">' + list.length + ' saved trip(s)</p><div class="grid">' + list.map((l) => TE.listingCard(l)).join("") + "</div>";
      TE.bindHearts(box, (removedId) => { list = list.filter((x) => x.id !== removedId); setTimeout(() => draw(list), 300); });
    }
    draw(r.data.listings);
  });

  // ------------------------------------------------------------ My Reviews
  TE.page("/reviews", CUSTOMER, function () {
    app.innerHTML = '<div class="page-head"><h2>My Reviews</h2></div><div id="todo"></div><div id="rv"><p class="hint">Loading...</p></div>';
    async function load() {
      const [rv, bk] = await Promise.all([TE.api("/api/my/reviews"), TE.api("/api/bookings")]);
      const waiting = bk.ok ? bk.data.bookings.filter((b) => b.can_review) : [];
      document.getElementById("todo").innerHTML = waiting.length ? '<div class="card"><h3>Trips waiting for your review</h3>' + waiting.map((b) =>
        '<div class="row review"><span><strong>' + TE.esc(b.title) + '</strong> <span class="meta">' + TE.esc(TE.date(b.check_in)) + " - " + TE.esc(TE.date(b.check_out)) +
        '</span></span><button class="btn small" data-review="' + b.id + '">Write review</button></div>').join("") + "</div><br>" : "";
      document.querySelectorAll("[data-review]").forEach((btn) => btn.addEventListener("click", () => reviewDialog(waiting.find((x) => x.id === Number(btn.dataset.review)), null, load)));
      const box = document.getElementById("rv");
      if (!rv.ok) { box.innerHTML = TE.banner("error", rv.data.error || "Could not load reviews."); return; }
      const list = rv.data.reviews;
      if (!list.length) { box.innerHTML = '<div class="card empty"><p>You have not written any reviews yet. You can review a trip after it is completed.</p></div>'; return; }
      box.innerHTML = '<div class="card">' + list.map((x) => '<div class="review"><div class="row"><strong>' + TE.esc(x.listing_title) + '</strong><span class="hint">' + TE.esc(TE.date(x.created_at)) +
        (x.updated_at ? " (edited)" : "") + "</span></div>" + TE.stars(x.rating) + "<p>" + TE.esc(x.comment) + '</p><div class="actions"><button class="btn small ghost" data-edit="' + x.id +
        '">Edit</button><button class="btn small danger" data-del="' + x.id + '">Delete</button></div></div>').join("") + "</div>";
      box.querySelectorAll("[data-edit]").forEach((btn) => btn.addEventListener("click", () => reviewDialog(null, list.find((x) => x.id === Number(btn.dataset.edit)), load)));
      box.querySelectorAll("[data-del]").forEach((btn) => btn.addEventListener("click", async () => {
        if (!confirm("Delete this review?")) return;
        const d = await TE.api("/api/reviews/" + btn.dataset.del, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error);
        load();
      }));
    }
    load();
  });
})();
