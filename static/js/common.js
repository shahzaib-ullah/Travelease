/* Pages shared by every role: Emails (notifications inbox) and My Profile. */
(function () {
  "use strict";
  const TE = window.TE;
  const app = TE.app;
  const ANY = ["customer", "provider", "admin"];

  // ------------------------------------------------------------ emails
  TE.page("/emails", ANY, async function () {
    app.innerHTML = '<div class="page-head"><h2>Emails</h2></div><div id="mail"><p class="hint">Loading...</p></div>';
    async function load() {
      const r = await TE.api("/api/emails");
      const box = document.getElementById("mail");
      if (!r.ok) { box.innerHTML = TE.banner("error", r.data.error || "Could not load emails."); return; }
      const list = r.data.emails;
      const note = r.data.demo_mode ? TE.banner("info", "Demo mode: emails are saved here instead of being sent to a real mailbox.") : "";
      if (!list.length) { box.innerHTML = note + '<div class="card empty"><p>No emails yet. Booking confirmations, receipts and refunds will appear here.</p></div>'; return; }
      box.innerHTML = note + list.map((m) =>
        '<details class="mail"><summary><span>' + TE.esc(m.subject) + '</span><span class="hint">' + TE.esc(TE.date(m.created_at)) + "</span></summary>" +
        "<pre>" + TE.esc(m.body) + '</pre><div style="padding:0 14px 12px"><button class="btn small danger" data-del="' + m.id + '">Delete</button></div></details>').join("");
      box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        const d = await TE.api("/api/emails/" + b.dataset.del, { method: "DELETE" });
        TE.toast(d.ok ? d.data.message : d.data.error);
        load();
      }));
    }
    load();
  });

  // ------------------------------------------------------------ profile
  TE.page("/profile", ANY, function () {
    const u = TE.store.user;
    app.innerHTML = '<div class="page-head"><h2>My profile</h2></div><div class="grid cards-2">' +
      '<div class="card"><h3>Personal details</h3><form id="profile-form" novalidate><div class="form-banner"></div>' +
      TE.field("name", "Full name", { value: u.name }) +
      TE.field("email", "Email (cannot be changed)", { value: u.email, attrs: "readonly" }) +
      TE.field("phone", "Mobile number (optional)", { value: u.phone || "", hint: "Format: 03001234567", attrs: 'placeholder="03XXXXXXXXX"' }) +
      '<p class="hint">Role: ' + TE.badge(u.role) + '</p><button class="btn" type="submit">Save changes</button></form></div>' +
      '<div class="card"><h3>Change password</h3><form id="pw-form" novalidate><div class="form-banner"></div>' +
      TE.field("current_password", "Current password", { type: "password" }) +
      TE.field("new_password", "New password (min 6 characters)", { type: "password" }) +
      '<button class="btn" type="submit">Change password</button></form></div></div>';

    const pf = document.getElementById("profile-form");
    pf.addEventListener("submit", async (e) => {
      e.preventDefault();
      const d = TE.formData(pf);
      const r = await TE.api("/api/me", { method: "PUT", body: { name: d.name, phone: d.phone } });
      if (!r.ok) { TE.showErrors(pf, r.data); return; }
      TE.showErrors(pf, {});
      TE.store.setUser(Object.assign({}, TE.store.user, r.data.user));
      TE.chrome();
      TE.toast(r.data.message);
    });
    const pw = document.getElementById("pw-form");
    pw.addEventListener("submit", async (e) => {
      e.preventDefault();
      const r = await TE.api("/api/me/password", { method: "POST", body: TE.formData(pw) });
      if (!r.ok) { TE.showErrors(pw, r.data); return; }
      pw.reset(); TE.showErrors(pw, {});
      TE.toast(r.data.message);
    });
  });
})();
