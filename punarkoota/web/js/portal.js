/* PunarKoota staff portal: admin, distributor and collector in one page app (hash routing). Every number comes from the API. */
(() => {
const { esc, get, post, put, del, toast, rs, fmtDate } = PK;
const app = document.getElementById("app");
let me = null, village = null;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const nm = (n) => (n && (n.en || Object.values(n)[0])) || "";
const isDemo = (x) => !!(x && (x.demo || /\(mock\)|\(demo\)|^demo/i.test(x.name || x.display_name || "")));
const demoBadge = (x) => isDemo(x) ? ' <span class="badge demo">DEMO</span>' : "";
const statusBadge = (s) => `<span class="badge ${/rejected|bad|expired/.test(s) ? "bad" : /superseded|pending|quoting/.test(s) ? "warn" : ""}">${esc(s)}</span>`;
const stat = (l, v, accent) => `<div class="card stat ${accent ? "accent" : ""}"><div class="l">${esc(l)}</div><div class="v">${esc(v)}</div></div>`;
const empty = (m) => `<div class="empty">${esc(m)}</div>`;
const table = (heads, rows, none = "Nothing to show yet.") => rows.length
  ? `<div class="tbl-wrap"><table class="tbl"><thead><tr>${heads.map((h) => `<th class="${h.startsWith("#") ? "num" : ""}">${esc(h.replace(/^#/, ""))}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td class="${heads[i].startsWith("#") ? "num" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
  : empty(none);
const head = (t, extra = "") => `<div class="page-head"><h2>${esc(t)}</h2>${extra}</div>`;
const act = (a) => esc(a).replace(/^(\w+)\.(\w+)/, "$1 · $2");
const recent = (rows) => table(["When", "Who", "Action", "Detail"], (rows || []).map((r) => [fmtDate(r.ts), esc(r.actor), esc(r.action), esc([r.entity, r.entity_id, r.reason].filter(Boolean).join(" · "))]), "No activity recorded yet.");

function modal(inner, onMount) {
  const back = document.createElement("div"); back.className = "modal-back";
  back.innerHTML = `<div class="modal" role="dialog" aria-modal="true">${inner}</div>`;
  document.body.appendChild(back);
  const close = () => back.remove();
  back.addEventListener("mousedown", (e) => { if (e.target === back) close(); });
  $$("[data-close]", back).forEach((b) => b.addEventListener("click", close));
  if (onMount) onMount(back, close);
  return close;
}
function confirmDlg(msg, okLabel = "Confirm", danger = true) {
  return new Promise((res) => {
    modal(`<h3>Please confirm</h3><p>${esc(msg)}</p><div class="row" style="justify-content:flex-end"><button class="btn outline" data-close>Cancel</button><button class="btn ${danger ? "danger" : ""}" id="ok">${esc(okLabel)}</button></div>`,
      (b, close) => { $("#ok", b).onclick = () => { close(); res(true); }; $$("[data-close]", b).forEach((x) => x.addEventListener("click", () => res(false))); });
  });
}
const fail = (e) => { if (e.status === 401) { me = null; location.hash = ""; render(); } toast(e.message, true); };
const guard = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { fail(e); } };
function csv(name, rows) {
  const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const blob = new Blob([rows.map((r) => r.map(q).join(",")).join("\n")], { type: "text/csv" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const bars = (rows, alt) => { const max = Math.max(1, ...rows.map((r) => r.v)); return `<div class="chart">${rows.map((r) => `<div class="bar-row"><span>${esc(r.l)}</span><div class="bar-track"><div class="bar ${alt ? "alt" : ""}" style="width:${(r.v / max) * 100}%"></div></div><b>${esc(rs(r.v))}</b></div>`).join("")}</div>`; };
const qv = () => (me.role === "admin" && village ? `?village=${encodeURIComponent(village)}` : village && me.villages.length > 1 ? `?village=${encodeURIComponent(village)}` : "");
const vq = (extra = "") => { const q = qv(); return q ? q + (extra ? "&" + extra : "") : (extra ? "?" + extra : ""); };

/* ------------------------------------------------------------------ login */
function renderLogin(msg) {
  app.innerHTML = `<div class="login-wrap"><form class="card login-card" id="lf">${PK.logoFull(240)}<p class="muted" style="text-align:center">Staff portal for administrators, sellers and village delivery partners.</p>
    <div class="field"><label for="u">Username</label><input id="u" autocomplete="username" required></div>
    <div class="field"><label for="p">Password</label><input id="p" type="password" autocomplete="current-password" required></div>
    <div class="err" id="er">${esc(msg || "")}</div><button class="btn" id="go">Log in</button>
    <p class="muted" style="font-size:13px;margin-top:14px">Villager? <a href="/">Open the grocery chat</a>. <button type="button" class="link" id="th">Light / dark</button></p></form></div>`;
  $("#th").onclick = PK.toggleTheme;
  $("#lf").onsubmit = async (e) => {
    e.preventDefault(); $("#go").disabled = true; $("#er").textContent = "";
    try { const r = await post("/api/login", { username: $("#u").value, password: $("#p").value }); me = r.user; location.hash = ""; render(); }
    catch (err) { $("#er").textContent = err.message; $("#go").disabled = false; }
  };
}

/* ------------------------------------------------------------------ navigation */
const NAV = {
  admin: [["overview", "Overview"], ["catalogue", "Grocery Catalogue"], ["distributors", "Sellers"], ["collectors", "Delivery Partners"], ["villages", "Villages"], ["orders", "Orders"], ["custorders", "Customer Orders"], ["finance", "Finance"], ["tracking", "Live Tracking"], ["baskets", "Group Baskets"], ["quotes", "Seller Quotes"], ["payments", "Payments"], ["reports", "Reports"], ["logs", "Activity Logs"], ["settings", "Settings"]],
  distributor: [["dashboard", "Dashboard"], ["profile", "My Profile"], ["products", "My Products"], ["prices", "Price Management"], ["stock", "Stock Availability"], ["requests", "Quote Requests"], ["quotes", "Submitted Quotes"], ["custorders", "Customer Orders"], ["finance", "Earnings"], ["tracking", "Live Tracking"], ["history", "Order History"], ["settings", "Settings"]],
  collector: [["dashboard", "Dashboard"], ["village", "My Village"], ["households", "Household Orders"], ["basket", "Group Basket"], ["comparison", "Seller Comparison"], ["approval", "Approval"], ["payments", "Payments"], ["delivery", "Delivery and Collection"], ["deliveries", "Deliveries Map"], ["custorders", "Customer Orders"], ["finance", "Collections"], ["reports", "Reports"], ["settings", "Settings"]],
};
let PAGES = {};
const ROLE_LABEL = { admin: "Admin", distributor: "Seller", collector: "Delivery Partner" };
const ALIAS = {};      // old page id -> [new section, tab]; filled in below so old links keep working
const HIDDEN = { admin: [["me", "My account"]], distributor: [["me", "My account"]], collector: [["me", "My account"]] };
function route() {
  const r = (location.hash.replace(/^#\/?/, "") || NAV[me.role][0][0]).split("/");
  const al = (ALIAS[me.role] || {})[r[0]];
  return al ? { id: al[0], tab: al[1], arg: r[1] } : { id: r[0], arg: r[1] };
}

function render() {
  if (!me) return renderLogin();
  const { id } = route();
  const items = NAV[me.role];
  const cur = items.find((i) => i[0] === id) || (HIDDEN[me.role] || []).find((i) => i[0] === id) || items[0];
  app.innerHTML = `<div class="shell" id="shell"><aside class="side">${PK.logo()}<div class="nav-role">${esc(ROLE_LABEL[me.role] || me.role)} · ${esc(me.name || me.username)}</div>
    ${items.map(([k, l]) => `<a class="nav ${k === cur[0] ? "active" : ""}" href="#/${k}">${esc(l)}</a>`).join("")}</aside><div class="scrim"></div>
    <div class="main"><header class="top"><button class="icon-btn menu-btn" id="mb" aria-label="Menu">${PK.ICON.menu}</button><h1>${esc(cur[1])}</h1><span class="grow"></span>
    <span id="vsel"></span><a class="icon-btn" id="pm" href="#/me" title="My profile and settings" aria-label="My profile and settings">${PK.ICON.user || "\u{1F464}"}</a><button class="icon-btn" id="tt" title="Light / dark" aria-label="Toggle theme">${PK.ICON.sun}</button><button class="icon-btn" id="lo" title="Log out" aria-label="Log out">${PK.ICON.out}</button></header>
    <main class="content" id="content"><div class="empty"><span class="spinner"></span></div></main></div></div>`;
  $("#mb").onclick = () => $("#shell").classList.toggle("open");
  $(".scrim").onclick = () => $("#shell").classList.remove("open");
  $$(".side a.nav").forEach((a) => a.addEventListener("click", () => $("#shell").classList.remove("open")));
  $("#tt").onclick = PK.toggleTheme;
  $("#lo").onclick = async () => { try { await post("/api/logout"); } catch (e) {} me = null; location.hash = ""; render(); };
  const fn = (PAGES[me.role] || {})[cur[0]];
  const c = $("#content");
  const run = async () => { try { await fn(c, route().arg); } catch (e) { if (e.status === 401) return fail(e); c.innerHTML = `<div class="card">${empty(e.message)}<div style="text-align:center"><button class="btn small" id="rt">Try again</button></div></div>`; $("#rt").onclick = () => { c.innerHTML = '<div class="empty"><span class="spinner"></span></div>'; run(); }; } };
  LIVE.run = run; LIVE.id = cur[0];
  if (me.role === "collector") collectorVillageSelect().then(run); else run();
  refreshBadges();
}
// ---- live connection between the portals: red numbers on the menu say what is waiting for THIS person, and the
// order lists refresh by themselves every few seconds, so an action in one portal shows up in the others.
const LIVE = { run: null, id: "" };
async function refreshBadges() {
  if (!me) return;
  const n = {};
  try {
    const os = (await get("/api/orders")).orders || [];
    const count = (...st) => os.filter((o) => st.includes(o.status)).length;
    if (me.role === "collector") { n.orders = count("placed"); n.quotations = ((await get("/api/collector/stats" + (village ? `?village=${encodeURIComponent(village)}` : ""))).pending_approvals) || 0; n.deliveries = count("ready", "assigned", "out_for_delivery"); }
    if (me.role === "distributor") { n.orders = count("placed", "confirmed", "processing"); const rq = (await get("/api/distributor/requests")).requests || []; n.quotations = rq.filter((r) => !r.my_quote).length; }
    if (me.role === "admin") n.ordersgb = os.filter((o) => !["delivered", "cancelled"].includes(o.status)).length;
  } catch (e) { return; }
  $$(".side a.nav").forEach((a) => {
    const k = a.getAttribute("href").slice(2), v = n[k];
    let b = a.querySelector(".nb");
    if (!v) { if (b) b.remove(); return; }
    if (!b) { b = document.createElement("span"); b.className = "nb"; a.appendChild(b); }
    b.textContent = v;
  });
}
setInterval(() => {
  if (!me || document.hidden) return;
  refreshBadges();
  const busy = document.querySelector(".modal, .overlay") || /INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "");
  if (!busy && ["orders", "ordersgb", "deliveries", "dashboard", "overview"].includes(LIVE.id) && LIVE.run) LIVE.run();
}, 12000);
async function collectorVillageSelect() {
  if (me.role !== "collector") return;
  if (!village || !me.villages.includes(village)) village = me.villages[0] || null;
  if (me.villages.length > 1) {
    $("#vsel").innerHTML = `<select id="vs" aria-label="Village">${me.villages.map((v) => `<option ${v === village ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>`;
    $("#vs").onchange = (e) => { village = e.target.value; render(); };
  }
}
const noVillage = () => !village && me.role === "collector";

/* ------------------------------------------------------------------ ADMIN */
PAGES.admin = {
  async overview(c) {
    const s = await get("/api/admin/stats");
    c.innerHTML = `<div class="stats">${[["Registered households", s.households], ["Villages", s.villages], ["Sellers", s.distributors], ["Delivery Partners", s.collectors], ["Grocery items (active)", s.grocery_items], ["Active village orders", s.active_village_orders], ["Current group-buying cycles", s.current_cycles], ["Completed cycles", s.completed_cycles], ["Total order value", rs(s.total_order_value), 1], ["Estimated village savings", rs(s.estimated_savings), 1], ["Pending seller quotes", s.pending_quotes], ["Pending delivery partner approvals", s.pending_approvals]].map((x) => stat(...x)).join("")}</div>
      <div class="cols2"><div class="card"><h3>Savings by village</h3>${s.savings_by_village.length ? bars(s.savings_by_village.map((r) => ({ l: r.village, v: r.saved }))) : empty("No completed cycles yet.")}</div>
      <div class="card"><h3>Order value by village</h3>${s.savings_by_village.length ? bars(s.savings_by_village.map((r) => ({ l: r.village, v: r.value })), 1) : empty("No completed cycles yet.")}</div></div>
      <div class="spacer"></div><h3>Recent activity</h3>${recent(s.recent)}`;
  },

  async catalogue(c) {
    let data;
    const load = async () => { const q = ($("#q") || {}).value || "", cat = ($("#cf") || {}).value || ""; data = await get(`/api/catalogue?q=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}`); };
    c.innerHTML = `${head("Grocery catalogue", '<span class="grow"></span><button class="btn" id="add">Add item</button><button class="btn outline" id="addg">New variety group</button>')}
      <p class="muted">This is the one list the ordering bot uses. Changes here reach the bot at once. Prices are per pack (for example per kg or per 100 g).</p>
      <div class="toolbar"><input id="q" type="search" placeholder="Search name, alias or id" aria-label="Search"><select id="cf"><option value="">All categories</option></select></div><div id="list"></div>
      <div class="card" style="margin-top:18px"><h3>Test the bot</h3><p class="muted">Type what a villager might say. This runs the live bot extraction on the current catalogue.</p>
      <div class="toolbar"><input id="bt" class="grow" placeholder="for example: 2 kg basmati rice and 1 kg sugar"><button class="btn small" id="btgo">Test</button></div><div id="btout" class="muted"></div></div>`;
    const draw = () => {
      $("#list").innerHTML = table(["Image", "Name", "Local names", "Category", "Unit", "#Shop price", "#Reference price", "Active", "Actions"], data.items.map((i) => [
        `<img class="thumb" src="/api/image/${esc(i.item_id)}" alt="" onerror="this.style.visibility='hidden'">`,
        `<b>${esc(nm(i.name))}</b><div class="muted" style="font-size:12px">${esc(i.item_id)}${i.group_id ? " · group " + esc(i.group_id) : ""}</div>`,
        esc(["kn", "te", "hi"].map((l) => i.name[l]).filter((x) => x && x !== i.name.en).join(" / ")),
        esc(i.category), esc(i.unit), `${rs(i.shop_price)} <span class="muted">/ ${esc(i.pack === "1" ? i.unit : i.pack)}</span>`, rs(i.ref_price),
        `<input type="checkbox" data-t="${esc(i.item_id)}" ${i.active ? "checked" : ""} aria-label="Enabled for ordering">`,
        `<div class="pill-actions"><button class="btn small outline" data-e="${esc(i.item_id)}">Edit</button><button class="btn small danger" data-d="${esc(i.item_id)}">Delete</button></div>`]), "No items match.");
      $$("[data-t]").forEach((b) => b.onchange = guard(async () => { await post(`/api/catalogue/${b.dataset.t}/active`, { active: b.checked }); toast(b.checked ? "Enabled" : "Disabled for ordering"); }));
      $$("[data-e]").forEach((b) => b.onclick = () => itemForm(data.items.find((i) => i.item_id === b.dataset.e)));
      $$("[data-d]").forEach((b) => b.onclick = guard(async () => {
        const it = data.items.find((i) => i.item_id === b.dataset.d);
        if (!(await confirmDlg(`Delete "${nm(it.name)}"? If it was ever ordered or priced it is only switched off, so history stays readable.`, "Delete"))) return;
        const r = await del(`/api/catalogue/${it.item_id}`); toast(r.deleted ? "Item deleted" : "Item is in use, so it was deactivated instead"); await refresh();
      }));
    };
    const refresh = guard(async () => { await load(); draw(); });
    await load();
    $("#cf").innerHTML = '<option value="">All categories</option>' + data.categories.map((x) => `<option>${esc(x)}</option>`).join("");
    draw();
    $("#q").oninput = refresh; $("#cf").onchange = refresh;
    $("#add").onclick = () => itemForm(null);
    $("#addg").onclick = () => modal(`<h3>New variety group</h3><p class="muted">A group (for example "Rice") makes the bot ask "which variety?" when a villager names it without a variety. Add items to the group from the item form.</p>
      <div class="field"><label>English name</label><input id="gn"></div><div class="field"><label>Kannada / Telugu / Hindi names (optional)</label><div class="cols-form"><input id="gk" placeholder="Kannada"><input id="gt" placeholder="Telugu"></div><input id="gh" placeholder="Hindi" style="margin-top:8px"></div>
      <div class="field"><label>Words villagers say (comma separated)</label><textarea id="ga" rows="2"></textarea></div><div class="err" id="ge"></div>
      <div class="row" style="justify-content:flex-end"><button class="btn outline" data-close>Cancel</button><button class="btn" id="gs">Create group</button></div>`, (b, close) => {
      $("#gs", b).onclick = async () => { try { await post("/api/catalogue-groups", { name: { en: $("#gn", b).value, kn: $("#gk", b).value, te: $("#gt", b).value, hi: $("#gh", b).value }, aliases: $("#ga", b).value }); close(); toast("Group created"); await refresh(); } catch (e) { $("#ge", b).textContent = e.message; } };
    });
    $("#btgo").onclick = guard(async () => {
      const r = await post("/api/bot-test", { text: $("#bt").value });
      $("#btout").innerHTML = (r.items.length ? "Understood: " + r.items.map((i) => `<b>${esc(i.name)}</b> ${esc(i.qty)} ${esc(i.unit)}`).join(", ") : "No catalogue item found.") + (r.needs_variety_or_qty.length ? "<br>Bot would ask which variety / how much for: " + r.needs_variety_or_qty.map(esc).join(", ") : "");
    });
    function itemForm(it) {
      const o = (arr, sel) => arr.map((x) => `<option ${x === sel ? "selected" : ""}>${esc(x)}</option>`).join("");
      const n = it ? it.name : {};
      modal(`<h3>${it ? "Edit item" : "Add item"}</h3><form id="if"><div class="cols-form">
        <div class="field"><label>English name *</label><input id="n_en" value="${esc(n.en || "")}" required></div><div class="field"><label>Kannada name</label><input id="n_kn" value="${esc(n.kn && n.kn !== n.en ? n.kn : "")}"></div>
        <div class="field"><label>Telugu name</label><input id="n_te" value="${esc(n.te && n.te !== n.en ? n.te : "")}"></div><div class="field"><label>Hindi name</label><input id="n_hi" value="${esc(n.hi && n.hi !== n.en ? n.hi : "")}"></div>
        <div class="field"><label>Category</label><select id="cat">${o(data.categories, it && it.category)}</select></div><div class="field"><label>Unit</label><select id="unit">${o(data.units, it && it.unit)}</select></div>
        <div class="field"><label>Price is for</label><select id="pack">${o(data.packs, it && it.pack)}</select><span class="hint">1 = one kg / litre / packet / piece. Packs only apply to kg and litre.</span></div>
        <div class="field"><label>Shop price (Rs) *</label><input id="shop" type="number" step="0.01" min="0.01" value="${it ? it.shop_price : ""}" required></div>
        <div class="field"><label>Reference wholesale price (Rs, optional)</label><input id="ref" type="number" step="0.01" min="0.01" value="${it ? it.ref_price : ""}"><span class="hint">Best known wholesale price. Empty means no saving is shown.</span></div>
        <div class="field"><label>Variety group (optional)</label><select id="grp"><option value="">None</option>${Object.entries(data.groups).map(([k, v]) => `<option value="${esc(k)}" ${it && it.group_id === k ? "selected" : ""}>${esc(v)}</option>`).join("")}</select><span class="hint">Items in the same group make the bot ask "which variety?" with pictures.</span></div></div>
        <div class="field"><label>Words villagers say (comma separated)</label><textarea id="al" rows="2">${esc(it ? it.aliases.join(", ") : "")}</textarea><span class="hint">The bot matches these words. A word already used by another item is rejected.</span></div>
        <div class="field"><label>Description</label><textarea id="ds" rows="2">${esc(it ? it.description : "")}</textarea></div>
        <div class="field"><label>Product image (PNG, JPEG or WEBP, max 2 MB)</label><input id="img" type="file" accept="image/png,image/jpeg,image/webp"></div>
        <label class="row" style="margin-bottom:10px"><input type="checkbox" id="act" ${!it || it.active ? "checked" : ""}> Enabled for ordering</label>
        <div class="err" id="ie"></div><div class="row" style="justify-content:flex-end"><button type="button" class="btn outline" data-close>Cancel</button><button class="btn" id="is">Save</button></div></form>`, (b, close) => {
        $("#if", b).onsubmit = async (e) => {
          e.preventDefault(); $("#is", b).disabled = true; $("#ie", b).textContent = "";
          const body = { name: { en: $("#n_en", b).value, kn: $("#n_kn", b).value, te: $("#n_te", b).value, hi: $("#n_hi", b).value }, category: $("#cat", b).value, unit: $("#unit", b).value, pack: $("#pack", b).value, shop_price: $("#shop", b).value, ref_price: $("#ref", b).value, group_id: $("#grp", b).value, aliases: $("#al", b).value, description: $("#ds", b).value, active: $("#act", b).checked };
          try {
            const r = it ? (await put(`/api/catalogue/${it.item_id}`, body), { item_id: it.item_id }) : await post("/api/catalogue", body);
            const f = $("#img", b).files[0];
            if (f) { const buf = new Uint8Array(await f.arrayBuffer()); let s = ""; for (let i = 0; i < buf.length; i += 8192) s += String.fromCharCode(...buf.subarray(i, i + 8192)); await post(`/api/catalogue/${r.item_id}/image`, { type: f.type, data: btoa(s) }); }
            close(); toast("Saved. The bot now uses this item."); await refresh();
          } catch (err) { $("#ie", b).textContent = err.message; $("#is", b).disabled = false; }
        };
      });
    }
  },

  async distributors(c) {
    const d = await get("/api/admin/accounts?role=distributor");
    const accs = d.accounts.filter((a) => a.role === "distributor");
    c.innerHTML = `${head("Sellers", '<span class="grow"></span><button class="btn" id="nd">Create seller account</button>')}
      ${table(["Business", "Contact", "Phone", "Service villages", "#Min order", "#Delivery", "Status", "Login accounts"], d.distributors.map((x) => [esc(x.name) + demoBadge(x), esc(x.contact_person || "-"), esc(x.phone || "-"), esc((x.service_villages || []).join(", ") || "All villages"), rs(x.min_order_value), rs(x.delivery_fee), statusBadge(x.status || "active"),
        accs.filter((a) => a.distributor_id === x.id).map((a) => `${esc(a.username)} ${a.active ? "" : '<span class="badge bad">off</span>'}`).join(", ") || '<span class="muted">none</span>']))}`;
    $("#nd").onclick = () => modal(`<h3>Create seller account</h3><form id="df"><div class="field"><label>Business name</label><input id="bn" required></div><div class="field"><label>Contact person</label><input id="dn"></div>
      <div class="field"><label>Username</label><input id="du" required autocomplete="off"></div><div class="field"><label>Password (8+ characters)</label><input id="dp" type="password" minlength="8" required autocomplete="new-password"></div><div class="err" id="de"></div>
      <div class="row" style="justify-content:flex-end"><button type="button" class="btn outline" data-close>Cancel</button><button class="btn">Create</button></div></form>`, (b, close) => {
      $("#df", b).onsubmit = async (e) => { e.preventDefault(); try { await post("/api/admin/accounts", { role: "distributor", business_name: $("#bn", b).value, name: $("#dn", b).value || $("#bn", b).value, username: $("#du", b).value, password: $("#dp", b).value }); close(); toast("Seller created"); render(); } catch (er) { $("#de", b).textContent = er.message; } };
    });
  },

  async collectors(c) {
    const d = await get("/api/admin/accounts?role=collector");
    const cols = d.accounts.filter((a) => a.role === "collector");
    c.innerHTML = `${head("Delivery Partners", '<span class="grow"></span><button class="btn" id="nc">Create delivery partner account</button>')}
      ${table(["Name", "Username", "Assigned villages", "Status", "Actions"], cols.map((a) => [esc(a.display_name) + demoBadge(a), esc(a.username), esc(a.villages.join(", ") || "none"), a.active ? '<span class="badge">active</span>' : '<span class="badge bad">off</span>',
        `<div class="pill-actions"><button class="btn small outline" data-v="${a.id}">Assign villages</button></div>`]))}`;
    const picker = (sel) => `<div class="checks">${d.villages.map((v) => `<label><input type="checkbox" value="${esc(v)}" ${sel.includes(v) ? "checked" : ""}>${esc(v)}</label>`).join("") || '<span class="muted">Create a village first.</span>'}</div>`;
    $("#nc").onclick = () => modal(`<h3>Create delivery partner account</h3><form id="cf2"><div class="field"><label>Name</label><input id="cn" required></div><div class="field"><label>Username</label><input id="cu" required autocomplete="off"></div>
      <div class="field"><label>Password (8+ characters)</label><input id="cp" type="password" minlength="8" required autocomplete="new-password"></div><div class="field"><label>Villages</label>${picker([])}</div><div class="err" id="ce"></div>
      <div class="row" style="justify-content:flex-end"><button type="button" class="btn outline" data-close>Cancel</button><button class="btn">Create</button></div></form>`, (b, close) => {
      $("#cf2", b).onsubmit = async (e) => { e.preventDefault(); try { await post("/api/admin/accounts", { role: "collector", name: $("#cn", b).value, username: $("#cu", b).value, password: $("#cp", b).value, villages: $$("input[type=checkbox]:checked", b).map((x) => x.value) }); close(); toast("Delivery Partner created"); render(); } catch (er) { $("#ce", b).textContent = er.message; } };
    });
    $$("[data-v]").forEach((bt) => bt.onclick = () => { const a = cols.find((x) => x.id == bt.dataset.v);
      modal(`<h3>Villages for ${esc(a.display_name)}</h3>${picker(a.villages)}<div class="spacer"></div><div class="row" style="justify-content:flex-end"><button class="btn outline" data-close>Cancel</button><button class="btn" id="sv">Save</button></div>`, (b, close) => {
        $("#sv", b).onclick = guard(async () => { await post(`/api/admin/accounts/${a.id}/villages`, { villages: $$("input[type=checkbox]:checked", b).map((x) => x.value) }); close(); toast("Saved"); render(); });
      }); });
  },

  async villages(c) {
    const d = await get("/api/admin/villages");
    c.innerHTML = `${head("Villages", '<span class="grow"></span><button class="btn" id="nv">Add village</button>')}${table(["Id", "Name", "District", "#Households", "Delivery Partners"], d.villages.map((v) => [esc(v.id) + (/demo/i.test(v.district || v.name) ? ' <span class="badge demo">DEMO</span>' : ""), esc(v.name), esc(v.district || "-"), v.households, esc(v.collectors || "none")]))}`;
    $("#nv").onclick = () => modal(`<h3>Add village</h3><form id="vf"><div class="field"><label>Name</label><input id="vn" required></div><div class="field"><label>District</label><input id="vd"></div><div class="err" id="ve"></div>
      <div class="row" style="justify-content:flex-end"><button type="button" class="btn outline" data-close>Cancel</button><button class="btn">Add</button></div></form>`, (b, close) => {
      $("#vf", b).onsubmit = async (e) => { e.preventDefault(); try { await post("/api/admin/villages", { name: $("#vn", b).value, district: $("#vd", b).value }); close(); toast("Village added"); render(); } catch (er) { $("#ve", b).textContent = er.message; } };
    });
  },

  async orders(c) {
    const [b, p] = await Promise.all([get("/api/admin/baskets"), get("/api/admin/payments")]);
    const byV = {};
    b.baskets.forEach((x) => { const v = byV[x.village] = byV[x.village] || { baskets: 0, households: 0, items: 0 }; v.baskets++; v.households += x.households; v.items += x.items.length; });
    c.innerHTML = `${head("Orders")}<h3>By village</h3>${table(["Village", "#Baskets closed", "#Households in baskets", "#Item lines"], Object.entries(byV).map(([k, v]) => [esc(k), v.baskets, v.households, v.items]), "No baskets closed yet.")}
      <div class="spacer"></div><h3>Settled orders (bills)</h3>${table(["Village", "Cycle", "Seller", "#Households", "#Order value", "#Saved", "Delivery"], p.cycles.map((x) => [esc(x.village), x.cycle_id, esc(x.distributor), x.summary.households, rs(x.summary.pay_total), rs(x.summary.saved_total), statusBadge(x.delivery_status)]), "No settled orders yet.")}`;
  },

  async baskets(c) {
    const b = await get("/api/admin/baskets");
    c.innerHTML = `${head("Group baskets")}${table(["Id", "Village", "Status", "#Households", "Items", "Closed", "Chosen seller"], b.baskets.map((x) => [x.id, esc(x.village), statusBadge(x.status), x.households,
      x.items.map((i) => `${esc(nm(i.name))} ${esc(i.qty)} ${esc(i.unit)}`).join("<br>"), fmtDate(x.closed_at), esc(x.chosen_distributor || "-")]), "No baskets closed yet.")}`;
  },

  async quotes(c) {
    const q = await get("/api/admin/quotes");
    c.innerHTML = `${head("Seller quotes")}${table(["Id", "Basket", "Village", "Seller", "#Version", "Status", "#Items cost", "#Delivery", "#Landed total", "Valid until", "Submitted", "Unavailable"], q.quotes.map((x) => [x.id, x.basket_id, esc(x.village), esc(x.distributor_id), x.version, statusBadge(x.status) + (x.decision_reason ? `<span class="flag">${esc(x.decision_reason)}</span>` : ""), rs(x.items_cost), rs(x.delivery_fee), `<b>${rs(x.landed_total)}</b>`, esc(x.valid_until), fmtDate(x.submitted_at), esc((x.unavailable || []).join(", ") || "-")]), "No quotes submitted yet.")}`;
  },

  async payments(c) {
    const p = await get("/api/admin/payments");
    c.innerHTML = `<div class="note">UPI is simulated in this prototype. Delivery Partners record money received by hand; no payment is verified.</div>${head("Payments")}` +
      (p.cycles.length ? p.cycles.map((x) => `<div class="card" style="margin-bottom:14px"><h3>${esc(x.village)} · cycle ${x.cycle_id} <span class="muted" style="font-weight:400">· ${esc(x.distributor)} · ${statusBadge(x.delivery_status)}</span></h3>
        ${table(["Household", "Phone", "#Pay", "#Shop cost", "#Saved", "Chosen", "Received"], x.bills.map((b) => [esc(b.name), esc(b.phone), rs(b.pay), rs(b.local_cost), rs(b.saved), esc(b.payment_choice || "-"), b.paid ? `<span class="badge">received (${esc(b.payment_mode)})</span>` : '<span class="badge warn">unpaid</span>']))}
        <p class="muted">Village total: ${rs(x.summary.pay_total)}</p></div>`).join("") : empty("No bills yet."));
  },

  async reports(c) {
    const [s, p] = await Promise.all([get("/api/admin/stats"), get("/api/admin/payments")]);
    c.innerHTML = `${head("Reports", '<span class="grow"></span><button class="btn" id="csv">Download payments CSV</button>')}
      <div class="stats">${stat("Total order value", rs(s.total_order_value), 1)}${stat("Estimated savings", rs(s.estimated_savings), 1)}${stat("Completed cycles", s.completed_cycles)}${stat("Households", s.households)}</div>
      <div class="cols2"><div class="card"><h3>Savings by village</h3>${s.savings_by_village.length ? bars(s.savings_by_village.map((r) => ({ l: r.village, v: r.saved }))) : empty("No data yet.")}</div>
      <div class="card"><h3>Order value by village</h3>${s.savings_by_village.length ? bars(s.savings_by_village.map((r) => ({ l: r.village, v: r.value })), 1) : empty("No data yet.")}</div></div>`;
    $("#csv").onclick = () => { const rows = [["village", "cycle", "distributor", "household", "phone", "pay", "shop_cost", "saved", "payment_choice", "received", "payment_mode"]];
      p.cycles.forEach((x) => x.bills.forEach((b) => rows.push([x.village, x.cycle_id, x.distributor, b.name, b.phone, b.pay, b.local_cost, b.saved, b.payment_choice, b.paid ? "yes" : "no", b.payment_mode]))); csv("payments.csv", rows); };
  },

  async logs(c) {
    const l = await get("/api/admin/audit?limit=200");
    c.innerHTML = `${head("Activity logs")}${table(["When", "Who", "Action", "Entity", "Before", "After", "Reason"], l.logs.map((r) => [fmtDate(r.ts), esc(r.actor), esc(r.action), esc(r.entity + " " + r.entity_id),
      `<span class="muted" style="font-size:12px">${esc((r.before_json || "").slice(0, 120))}</span>`, `<span style="font-size:12px">${esc((r.after_json || "").slice(0, 120))}</span>`, esc(r.reason || "")]), "No activity yet.")}`;
  },

  async settings(c) {
    const d = await get("/api/admin/accounts");
    c.innerHTML = settingsCard() + `<div class="spacer"></div><h3>All staff accounts</h3>${table(["Username", "Name", "Role", "Status", "Action"], d.accounts.map((a) => [esc(a.username), esc(a.display_name) + demoBadge(a), esc(a.role), a.active ? '<span class="badge">active</span>' : '<span class="badge bad">off</span>',
      a.username === me.username ? '<span class="muted">you</span>' : `<button class="btn small outline" data-a="${a.id}" data-on="${a.active ? 0 : 1}">${a.active ? "Deactivate" : "Activate"}</button>`]))}`;
    wireSettings(c);
    $$("[data-a]", c).forEach((b) => b.onclick = guard(async () => { if (b.dataset.on === "0" && !(await confirmDlg("Deactivate this account? They are logged out immediately."))) return; await post(`/api/admin/accounts/${b.dataset.a}/active`, { active: b.dataset.on === "1" }); toast("Updated"); render(); }));
  },
};

function settingsCard() {
  return `<div class="card"><h3>My account</h3><dl class="kv"><dt>Name</dt><dd>${esc(me.name)}</dd><dt>Username</dt><dd>${esc(me.username)}</dd><dt>Role</dt><dd>${esc(me.role)}</dd>${me.villages.length ? `<dt>Villages</dt><dd>${esc(me.villages.join(", "))}</dd>` : ""}${me.distributor_id ? `<dt>Seller id</dt><dd>${esc(me.distributor_id)}</dd>` : ""}</dl>
    <div class="spacer"></div><div class="row"><button class="btn outline" id="st">Switch light / dark</button><button class="btn danger" id="sl">Log out</button></div></div>`;
}
function wireSettings(c) { $("#st", c).onclick = PK.toggleTheme; $("#sl", c).onclick = $("#lo").onclick; }

/* ------------------------------------------------------------------ SELLER */
const addDays = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
const prodRow = (p, over = {}) => ({ price: p.price, available: p.available, stock: p.stock, min_qty: p.min_qty, valid_until: p.valid_until, pack_note: p.pack_note, ...over });
const saveProd = async (id, body) => put(`/api/distributor/products/${id}`, { ...body, available: !!body.available });
PAGES.distributor = {
  async dashboard(c) {
    const s = await get("/api/distributor/stats");
    c.innerHTML = `<div class="stats">${[["Seller", s.profile.name], ["Contact", s.profile.phone || "-"], ["Listed products", s.listed_products], ["Active products", s.active_products], ["Pending quote requests", s.pending_requests, 1], ["Submitted quotes", s.submitted_quotes], ["Orders approved", s.approved_orders]].map((x) => stat(...x)).join("")}</div>${isDemo(s.profile) ? '<div class="note">This seller account is DEMO data. Prices are mock values, not real quotes.</div>' : ""}<h3>Recent activity</h3>${recent(s.recent)}`;
  },

  async profile(c) {
    const d = await get("/api/distributor/profile"), p = d.profile;
    c.innerHTML = `${head("My profile")}${isDemo(p) ? '<div class="note">DEMO seller: the details below are placeholders.</div>' : ""}<form class="card" id="pf"><div class="cols-form">
      <div class="field"><label>Business name</label><input id="p_name" value="${esc(p.name)}" required></div><div class="field"><label>Contact person</label><input id="p_cp" value="${esc(p.contact_person || "")}"></div>
      <div class="field"><label>Phone number</label><input id="p_ph" value="${esc(p.phone || "")}"></div><div class="field"><label>Address</label><input id="p_ad" value="${esc(p.address || "")}"></div>
      <div class="field"><label>Minimum order value (Rs)</label><input id="p_mo" type="number" min="0" value="${esc(p.min_order_value || 0)}"></div><div class="field"><label>Delivery charge (Rs)</label><input id="p_df" type="number" min="0" value="${esc(p.delivery_fee || 0)}"></div>
      <div class="field"><label>Business status</label><select id="p_st"><option ${p.status === "active" ? "selected" : ""}>active</option><option ${p.status === "paused" ? "selected" : ""}>paused</option></select></div></div>
      <div class="field"><label>Service villages (none ticked = all villages)</label><div class="checks">${d.villages.map((v) => `<label><input type="checkbox" value="${esc(v)}" ${p.service_villages.includes(v) ? "checked" : ""}>${esc(v)}</label>`).join("")}</div></div><button class="btn">Save profile</button></form>`;
    $("#pf").onsubmit = guard(async (e) => { e.preventDefault(); await put("/api/distributor/profile", { name: $("#p_name").value, contact_person: $("#p_cp").value, phone: $("#p_ph").value, address: $("#p_ad").value, min_order_value: $("#p_mo").value, delivery_fee: $("#p_df").value, status: $("#p_st").value, service_villages: $$("#pf .checks input:checked").map((x) => x.value) }); toast("Profile saved"); });
  },

  async products(c) {
    const { products } = await get("/api/distributor/products");
    c.innerHTML = `${head("My products")}<p class="muted">Tick the items you supply. Prices are per kg or per litre (the catalogue unit).</p>${table(["Item", "Category", "Unit", "#Catalogue reference", "#My price", "I supply this"], products.map((p) => [`<b>${esc(nm(p.name))}</b>`, esc(p.category), esc(p.unit), rs(p.reference_price), p.supplied ? rs(p.price) : "-", `<input type="checkbox" data-p="${esc(p.item_id)}" ${p.supplied ? "checked" : ""} aria-label="I supply ${esc(nm(p.name))}">`]))}`;
    $$("[data-p]", c).forEach((cb) => cb.onchange = guard(async () => {
      const p = products.find((x) => x.item_id === cb.dataset.p);
      if (!cb.checked) { if (await confirmDlg(`Stop supplying ${nm(p.name)}? Your price entry is removed (price history is kept).`, "Remove")) { await del(`/api/distributor/products/${p.item_id}`); toast("Removed"); } return render(); }
      cb.checked = false;
      modal(`<h3>Supply ${esc(nm(p.name))}</h3><form id="af"><div class="field"><label>Price per ${esc(p.unit)} (Rs)</label><input id="a_pr" type="number" step="0.01" min="0.01" required value="${esc(p.reference_price ? p.reference_price.toFixed(2) : "")}"><span class="hint">Catalogue reference: ${rs(p.reference_price)}</span></div>
        <div class="field"><label>Price valid until</label><input id="a_vu" type="date" required value="${addDays(30)}"></div><div class="cols-form"><div class="field"><label>Stock (optional)</label><input id="a_st" type="number" min="0"></div><div class="field"><label>Minimum order quantity</label><input id="a_mq" type="number" min="0" value="0"></div></div>
        <div class="field"><label>Pack size / product details</label><input id="a_pn" maxlength="120"></div><div class="err" id="ae"></div><div class="row" style="justify-content:flex-end"><button type="button" class="btn outline" data-close>Cancel</button><button class="btn">Add product</button></div></form>`, (b, close) => {
        $("#af", b).onsubmit = async (e) => { e.preventDefault(); try { await saveProd(p.item_id, { price: $("#a_pr", b).value, valid_until: $("#a_vu", b).value, stock: $("#a_st", b).value, min_qty: $("#a_mq", b).value, pack_note: $("#a_pn", b).value, available: true }); close(); toast("Product added"); render(); } catch (er) { $("#ae", b).textContent = er.message; } };
      });
    }));
  },

  async prices(c) {
    const { products } = await get("/api/distributor/products"); const mine = products.filter((p) => p.supplied);
    c.innerHTML = `${head("Price management")}<p class="muted">Edit price, validity date and pack details. Every change keeps a price history. Add products first under My Products.</p>${table(["Item", "#Reference", "#Price per unit", "Valid until", "Pack / details", "Actions"], mine.map((p) => [`<b>${esc(nm(p.name))}</b><div class="muted" style="font-size:12px">per ${esc(p.unit)}</div>`, rs(p.reference_price), `<input type="number" step="0.01" min="0.01" data-f="price" data-i="${esc(p.item_id)}" value="${esc(p.price)}">`, `<input type="date" data-f="valid_until" data-i="${esc(p.item_id)}" value="${esc(p.valid_until)}">`, `<input class="wide" data-f="pack_note" data-i="${esc(p.item_id)}" value="${esc(p.pack_note || "")}" maxlength="120">`,
      `<div class="pill-actions"><button class="btn small" data-s="${esc(p.item_id)}">Save</button><button class="btn small outline" data-h="${esc(p.item_id)}">History</button></div>`]), "You do not supply any product yet.")}`;
    $$("[data-s]", c).forEach((b) => b.onclick = guard(async () => { const id = b.dataset.s, p = mine.find((x) => x.item_id === id), v = (f) => $(`[data-i="${id}"][data-f="${f}"]`, c).value;
      await saveProd(id, prodRow(p, { price: v("price"), valid_until: v("valid_until"), pack_note: v("pack_note") })); toast("Price saved"); }));
    $$("[data-h]", c).forEach((b) => b.onclick = guard(async () => { const h = await get(`/api/distributor/products/${b.dataset.h}/history`);
      modal(`<h3>Price history</h3>${table(["When", "#Price", "Available", "Valid until", "By"], h.history.map((r) => [fmtDate(r.recorded_at), rs(r.price), r.available ? "yes" : "no", esc(r.valid_until), esc(r.actor)]), "No history yet.")}<div class="spacer"></div><button class="btn outline" data-close>Close</button>`); }));
  },

  async stock(c) {
    const { products } = await get("/api/distributor/products"); const mine = products.filter((p) => p.supplied);
    c.innerHTML = `${head("Stock availability")}<p class="muted">Mark items available or unavailable, and set stock and minimum order quantity (in kg / litre).</p>${table(["Item", "Available", "#Stock", "#Minimum order qty", "Actions"], mine.map((p) => [`<b>${esc(nm(p.name))}</b><div class="muted" style="font-size:12px">${esc(p.unit)}</div>`, `<input type="checkbox" data-f="available" data-i="${esc(p.item_id)}" ${p.available ? "checked" : ""}>`, `<input type="number" min="0" data-f="stock" data-i="${esc(p.item_id)}" value="${p.stock ?? ""}" placeholder="unknown">`, `<input type="number" min="0" data-f="min_qty" data-i="${esc(p.item_id)}" value="${esc(p.min_qty || 0)}">`, `<button class="btn small" data-s="${esc(p.item_id)}">Save</button>`]), "You do not supply any product yet.")}`;
    $$("[data-s]", c).forEach((b) => b.onclick = guard(async () => { const id = b.dataset.s, p = mine.find((x) => x.item_id === id), el = (f) => $(`[data-i="${id}"][data-f="${f}"]`, c);
      await saveProd(id, prodRow(p, { available: el("available").checked, stock: el("stock").value, min_qty: el("min_qty").value })); toast("Stock saved"); }));
  },

  async requests(c, arg) {
    if (arg) return quoteForm(c, arg);
    const { requests } = await get("/api/distributor/requests");
    c.innerHTML = `${head("Quote requests")}${table(["Basket", "Village", "#Households", "Items", "Closed", "My quote", "Action"], requests.map((r) => [r.id, esc(r.village), r.households, r.items.map((i) => `${esc(nm(i.name))} ${esc(i.qty)} ${esc(i.unit)}`).join("<br>"), fmtDate(r.closed_at),
      r.my_quote ? `v${r.my_quote.version} · ${rs(r.my_quote.landed_total)}` : '<span class="badge warn">not quoted</span>', `<a class="btn small" href="#/requests/${r.id}">${r.my_quote ? "Revise quote" : "Quote"}</a>`]), "No village basket is waiting for quotes.")}`;
  },

  async quotes(c) { const { quotes } = await get("/api/distributor/quotes"); c.innerHTML = `${head("Submitted quotes")}${quotesTable(quotes)}`; },
  async history(c) { const { quotes } = await get("/api/distributor/quotes"); c.innerHTML = `${head("Order history")}<p class="muted">Quotes the delivery partner accepted.</p>${quotesTable(quotes.filter((q) => q.status === "accepted"), "No accepted orders yet.")}`; },
  async settings(c) { c.innerHTML = settingsCard(); wireSettings(c); },
};
const quotesTable = (qs, none) => table(["Quote", "Village", "Basket", "#Version", "Status", "#Items", "#Delivery", "#Landed total", "Valid until", "Submitted", "Unavailable"], qs.map((q) => [q.id, esc(q.village), q.basket_id, q.version, statusBadge(q.status) + (q.decision_reason ? `<span class="flag">${esc(q.decision_reason)}</span>` : ""), rs(q.items_cost), rs(q.delivery_fee), `<b>${rs(q.landed_total)}</b>`, esc(q.valid_until), fmtDate(q.submitted_at), esc((q.unavailable || []).join(", ") || "-")]), none || "No quotes yet.");

async function quoteForm(c, bid) {
  const f = await get(`/api/distributor/requests/${bid}`), items = f.basket.items, mq = f.my_quote, minOrder = f.distributor.min_order_value || 0;
  const prev = {}; (mq ? mq.lines : []).forEach((l) => prev[l.item_id] = l);
  c.innerHTML = `<p><a href="#/requests">← All requests</a></p>${head(`Quote for basket ${f.basket.id} · ${f.basket.village}`)}
    ${mq ? `<div class="note">You already submitted version ${mq.version} (${rs(mq.landed_total)}, ${esc(mq.status)}). Submitting again creates version ${mq.version + 1} and replaces it. A quote the delivery partner has accepted can never be changed.</div>` : ""}
    <form id="qf"><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Item</th><th class="num">Qty</th><th class="num">Households</th><th>Unavailable</th><th class="num">Unit price (Rs)</th><th class="num">Line amount</th></tr></thead><tbody>
    ${items.map((i) => { const pv = prev[i.item_id], price = pv ? pv.price : i.list_price, un = pv ? !pv.available : i.list_available === false;
      return `<tr><td><b>${esc(nm(i.name))}</b></td><td class="num">${esc(i.qty)} ${esc(i.unit)}</td><td class="num">${i.households}</td><td><input type="checkbox" data-un="${esc(i.item_id)}" ${un ? "checked" : ""}></td><td class="num"><input type="number" step="0.01" min="0.01" data-pr="${esc(i.item_id)}" value="${price ?? ""}" ${un ? "disabled" : ""}></td><td class="num" data-amt="${esc(i.item_id)}">-</td></tr>`; }).join("")}</tbody></table></div>
    <div class="spacer"></div><div class="cols-form"><div class="field"><label>Delivery charge (Rs)</label><input id="q_df" type="number" min="0" step="0.01" value="${esc(mq ? mq.delivery_fee : f.distributor.delivery_fee || 0)}"></div><div class="field"><label>Quote valid until</label><input id="q_vu" type="date" value="${addDays(7)}" required></div></div>
    <div class="field"><label>Notes (optional)</label><input id="q_nt" maxlength="300" value="${esc(mq ? mq.notes : "")}"></div>
    <div class="card"><div class="row"><span class="grow">Items total <b id="t_i">-</b> · Delivery <b id="t_d">-</b> · <b>Landed total <span id="t_t">-</span></b></span></div><div id="t_w" class="flag"></div></div><div class="err" id="qe"></div><div class="spacer"></div><button class="btn" id="qs">Submit quote</button></form>`;
  const calc = () => { let sum = 0, miss = 0;
    items.forEach((i) => { const un = $(`[data-un="${i.item_id}"]`).checked, inp = $(`[data-pr="${i.item_id}"]`); inp.disabled = un; const amt = un ? 0 : (parseFloat(inp.value) || 0) * i.qty; if (!un && !(parseFloat(inp.value) > 0)) miss++; sum += amt; $(`[data-amt="${i.item_id}"]`).textContent = un ? "n/a" : rs(amt); });
    const d = parseFloat($("#q_df").value) || 0; $("#t_i").textContent = rs(sum); $("#t_d").textContent = rs(d); $("#t_t").textContent = rs(sum + d);
    const w = []; if (minOrder && sum < minOrder) w.push(`Items total is below your minimum order value of ${rs(minOrder)}; the delivery partner will see this flag.`); if (items.some((i) => $(`[data-un="${i.item_id}"]`).checked)) w.push("Unavailable items make the quote incomplete; the delivery partner will see this flag."); if (miss) w.push("Enter a price for every available item.");
    $("#t_w").innerHTML = w.map(esc).join("<br>"); };
  $$("#qf input").forEach((x) => x.addEventListener("input", calc)); calc();
  $("#qf").onsubmit = async (e) => { e.preventDefault(); $("#qs").disabled = true; $("#qe").textContent = "";
    try { const r = await post(`/api/distributor/requests/${bid}/quote`, { valid_until: $("#q_vu").value, delivery_fee: $("#q_df").value, notes: $("#q_nt").value, lines: items.map((i) => ({ item_id: i.item_id, available: !$(`[data-un="${i.item_id}"]`).checked, price: $(`[data-pr="${i.item_id}"]`).value })) });
      toast(`Quote version ${r.version} submitted: ${rs(r.landed_total)}`); location.hash = "#/quotes"; } catch (er) { $("#qe").textContent = er.message; $("#qs").disabled = false; } };
}

/* ------------------------------------------------------------------ DELIVERY PARTNER */
const cget = (p, extra) => get(p + vq(extra));
const cpost = (p, b) => post(p + vq(), b);
function pickBasket(baskets, arg, preferQuoting) { return baskets.find((b) => String(b.id) === String(arg)) || (preferQuoting && baskets.find((b) => b.status === "quoting")) || baskets[0]; }

async function comparisonPage(c, arg, canAct) {
  const { baskets } = await cget("/api/collector/baskets");
  if (!baskets.length) { c.innerHTML = head(canAct ? "Approval" : "Seller comparison") + empty("No basket has been closed yet. Close the group basket first."); return; }
  const b = pickBasket(baskets, arg, true), page = canAct ? "approval" : "comparison";
  const cmp = await get(`/api/collector/baskets/${b.id}/comparison`), bk = cmp.basket;
  const names = (i) => nm(bk.names[i]);
  const allItems = Object.keys(bk.totals);
  c.innerHTML = `${head(canAct ? "Approval" : "Seller comparison", `<span class="grow"></span><select id="bs">${baskets.map((x) => `<option value="${x.id}" ${x.id === b.id ? "selected" : ""}>Basket ${x.id} · ${esc(x.village)} · ${esc(x.status)}</option>`).join("")}</select>`)}
    <div class="stats">${stat("Basket status", bk.status)}${stat("Households", bk.households)}${stat("Reference total (shop price)", rs(cmp.reference_total))}${stat("Chosen seller", bk.chosen_distributor || "none yet")}</div>
    <div class="note">${esc(cmp.note)} The recommendation comes from the existing sourcing rule on the server; this page does not recompute it.</div>
    ${cmp.quotes.length ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>Seller</th>${allItems.map((i) => `<th class="num">${esc(names(i))}<br>${esc(bk.totals[i])} ${esc(bk.units[i] || "")}</th>`).join("")}<th class="num">Items cost</th><th class="num">Delivery</th><th class="num">Landed total</th><th class="num">Est. saving</th><th>Status</th>${canAct ? "<th>Action</th>" : ""}</tr></thead><tbody>
    ${cmp.quotes.map((q) => `<tr class="${q.recommended ? "recommended" : ""}"><td><b>${esc(q.name)}</b>${demoBadge(q)}<div class="muted" style="font-size:12px">v${q.version} · valid ${esc(q.valid_until)}</div>${q.recommended ? '<span class="badge">RECOMMENDED</span>' : ""} ${q.eligible ? '<span class="badge">eligible</span>' : '<span class="badge bad">not eligible</span>'}${q.flags.map((f) => `<span class="flag">${esc(f)}</span>`).join("")}</td>
      ${allItems.map((i) => `<td class="num">${q.unit_prices[i] != null ? rs(q.unit_prices[i]) : '<span class="flag">unavailable</span>'}</td>`).join("")}<td class="num">${rs(q.items_cost)}</td><td class="num">${rs(q.delivery_fee)}</td><td class="num"><b>${rs(q.landed_total)}</b></td><td class="num">${rs(q.estimated_saving)}</td>
      <td>${statusBadge(q.status)}${q.decision_reason ? `<span class="flag">${esc(q.decision_reason)}</span>` : ""}</td>
      ${canAct ? `<td>${bk.status === "quoting" && q.status === "submitted" ? `<div class="pill-actions"><button class="btn small" data-ap="${esc(q.distributor_id)}">Approve</button><button class="btn small danger" data-rj="${esc(q.distributor_id)}">Reject</button></div>` : '<span class="muted">-</span>'}</td>` : ""}</tr>`).join("")}</tbody></table></div>` : empty("No seller has submitted a quote for this basket yet.")}
    ${canAct && bk.status === "approved" ? `<div class="note">Approved. Household bills were created (cycle ${bk.cycle_id}). See Payments.</div>` : ""}`;
  $("#bs").onchange = (e) => { location.hash = `#/${page}/${e.target.value}`; };
  if (!canAct) return;
  const reasonDlg = (title, hint, required, label, danger) => new Promise((res) => modal(`<h3>${esc(title)}</h3><p class="muted">${esc(hint)}</p><div class="field"><label>Reason${required ? " (required)" : " (optional)"}</label><textarea id="rs" rows="3"></textarea></div><div class="err" id="re"></div>
    <div class="row" style="justify-content:flex-end"><button class="btn outline" data-close>Cancel</button><button class="btn ${danger ? "danger" : ""}" id="ok">${esc(label)}</button></div>`, (m, close) => {
    $("#ok", m).onclick = () => { const v = $("#rs", m).value.trim(); if (required && !v) { $("#re", m).textContent = "A reason is required."; return; } close(); res(v); };
    $$("[data-close]", m).forEach((x) => x.addEventListener("click", () => res(null))); }));
  $$("[data-ap]", c).forEach((btn) => btn.onclick = guard(async () => { const q = cmp.quotes.find((x) => x.distributor_id === btn.dataset.ap), needs = !q.recommended || !q.eligible;
    const reason = await reasonDlg("Approve " + q.name, needs ? "This is not the recommended, eligible quote, so a reason is required and will be recorded." : "This is the recommended quote. Approving creates the household bills.", needs, "Approve", false); if (reason === null) return;
    const r = await post(`/api/collector/baskets/${b.id}/approve` + vq(), { distributor_id: q.distributor_id, reason }); toast(`Approved. Cycle ${r.cycle_id} created.`); render(); }));
  $$("[data-rj]", c).forEach((btn) => btn.onclick = guard(async () => { const q = cmp.quotes.find((x) => x.distributor_id === btn.dataset.rj);
    const reason = await reasonDlg("Reject " + q.name, "The seller can submit a new quote version after a rejection.", true, "Reject", true); if (reason === null) return;
    await post(`/api/collector/baskets/${b.id}/reject` + vq(), { distributor_id: q.distributor_id, reason }); toast("Quote rejected"); render(); }));
}

const billsTable = (x, cols) => table(cols.map((k) => k[0]), x.bills.map((b) => cols.map((k) => k[1](b, x))));
PAGES.collector = {
  async dashboard(c) {
    if (noVillage()) return void (c.innerHTML = empty("No village is assigned to you yet. Ask the platform admin."));
    const s = await cget("/api/collector/stats");
    c.innerHTML = `<div class="stats">${[["Village", s.village], ["Households who ordered", s.ordered_households, 1], ["Basket", s.basket_status], ["Waiting for your approval", s.pending_approvals], ["Payments", `${s.payment.paid} paid · ${s.payment.unpaid} unpaid`], ["Delivery", s.delivery_status || "no cycle yet"]].map((x) => stat(...x)).join("")}</div><h3>Recent village activity</h3>${recent(s.recent)}`;
  },
  async village(c) {
    if (noVillage()) return void (c.innerHTML = empty("No village is assigned to you yet."));
    const s = await cget("/api/collector/stats");
    c.innerHTML = `${head("My village")}<div class="card"><dl class="kv"><dt>Village</dt><dd><b>${esc(s.village)}</b></dd><dt>Registered households</dt><dd>${s.households}</dd><dt>Active households</dt><dd>${s.active_households}</dd><dt>Households in current basket</dt><dd>${s.ordered_households}</dd><dt>Basket status</dt><dd>${statusBadge(s.basket_status)}</dd><dt>Completed cycles</dt><dd>${s.completed_cycles}</dd><dt>All my villages</dt><dd>${esc((s.my_villages || []).join(", "))}</dd></dl></div>`;
  },
  async households(c) {
    const d = await cget("/api/collector/households");
    c.innerHTML = `${head("Household orders")}<p class="muted">Phone numbers are masked. Confirmed orders only; cancelled orders so far: <b>${d.cancelled_count}</b>.</p>${table(["Household", "Phone", "Status", "Items"], d.households.map((h) => [esc(h.name), esc(h.phone), statusBadge(h.status === "locked" ? "in closed basket" : "open"), h.items.map((i) => `${esc(nm(i.name))} ${esc(i.qty)} ${esc(i.unit)}`).join(", ")]), "No confirmed household orders right now.")}`;
  },
  async basket(c) {
    if (noVillage()) return void (c.innerHTML = empty("No village is assigned to you yet."));
    const [h, bl, s] = await Promise.all([cget("/api/collector/households"), cget("/api/collector/baskets"), cget("/api/collector/stats")]);
    const tot = {}; h.households.filter((x) => x.status === "open").forEach((x) => x.items.forEach((i) => { const k = nm(i.name) + "|" + i.unit, e = tot[k] = tot[k] || { name: nm(i.name), unit: i.unit, qty: 0, hh: 0 }; e.qty += i.qty; e.hh++; }));
    const rows = Object.values(tot);
    c.innerHTML = `${head("Group basket", '<span class="grow"></span><button class="btn" id="cb">Close basket</button>')}<div class="stats">${stat("Status", s.basket_status)}${stat("Households ordered", s.ordered_households)}${stat("Items requested", s.items_requested)}${stat("Value at shop price", rs(s.basket_value_shop_price))}</div>
      <h3>Open basket (confirmed orders not yet closed)</h3>${table(["Item", "#Total quantity", "Unit", "#Households requesting"], rows.map((r) => [esc(r.name), +r.qty.toFixed(3), esc(r.unit), r.hh]), "No confirmed orders in the open basket.")}
      <div class="spacer"></div><h3>Closed baskets</h3>${table(["Basket", "Status", "#Households", "Items", "Closed", "Chosen"], bl.baskets.map((b) => [`<a href="#/${b.status === "quoting" ? "approval" : "comparison"}/${b.id}">${b.id}</a>`, statusBadge(b.status), b.households, b.items.map((i) => `${esc(nm(i.name))} ${esc(i.qty)} ${esc(i.unit)}`).join("<br>"), fmtDate(b.closed_at), esc(b.chosen_distributor || "-")]), "No basket closed yet.")}`;
    $("#cb").onclick = guard(async () => { if (!(await confirmDlg("Close the basket now? Orders are locked and sellers are asked for quotes. New orders go to the next basket.", "Close basket", false))) return; const r = await cpost("/api/collector/close-basket"); toast("Basket closed. Waiting for quotes."); location.hash = `#/approval/${r.basket_id}`; });
  },
  async comparison(c, arg) { await comparisonPage(c, arg, false); },
  async approval(c, arg) { await comparisonPage(c, arg, true); },
  async payments(c) {
    const { cycles } = await cget("/api/collector/bills");
    c.innerHTML = `<div class="note">UPI is simulated in this prototype. The delivery partner records money received by hand; no payment is verified.</div>${head("Payments")}` + (cycles.length ? cycles.map((x) => `<div class="card" style="margin-bottom:14px"><h3>Cycle ${x.cycle_id} · ${esc(x.distributor)}</h3>
      ${billsTable(x, [["Household", (b) => esc(b.name)], ["Phone", (b) => esc(b.phone)], ["#Bill (pay)", (b) => rs(b.pay)], ["#Shop price", (b) => rs(b.local_cost)], ["#Saved", (b) => rs(b.saved)], ["Chosen", (b) => esc(b.payment_choice || "-")],
        ["Status", (b) => b.paid ? `<span class="badge">received (${esc(b.payment_mode === "upi" ? "UPI, simulated" : "cash")})</span>` : '<span class="badge warn">unpaid</span>'],
        ["Record", (b) => b.paid ? `<button class="btn small outline" data-u="${x.cycle_id}/${b.bill_id}">Undo</button>` : `<div class="pill-actions"><button class="btn small" data-p="${x.cycle_id}/${b.bill_id}/cod">Cash received</button><button class="btn small outline" data-p="${x.cycle_id}/${b.bill_id}/upi">UPI received</button></div>`]])}
      <p><b>Total village bill: ${rs(x.summary.pay_total)}</b> · Received so far: ${rs(x.bills.filter((b) => b.paid).reduce((a, b) => a + b.pay, 0))} · Household savings total: ${rs(x.summary.saved_total)}</p></div>`).join("") : empty("No approved cycle yet, so there are no bills."));
    $$("[data-p]", c).forEach((b) => b.onclick = guard(async () => { const [cy, bi, mode] = b.dataset.p.split("/"); await cpost(`/api/collector/cycles/${cy}/bills/${bi}/payment`, { paid: true, mode }); toast("Recorded"); render(); }));
    $$("[data-u]", c).forEach((b) => b.onclick = guard(async () => { const [cy, bi] = b.dataset.u.split("/"); if (!(await confirmDlg("Mark this bill as unpaid again?", "Undo"))) return; await cpost(`/api/collector/cycles/${cy}/bills/${bi}/payment`, { paid: false, mode: "cod" }); render(); }));
  },
  async delivery(c) {
    const { cycles } = await cget("/api/collector/bills");
    c.innerHTML = head("Delivery and collection") + (cycles.length ? cycles.map((x) => `<div class="card" style="margin-bottom:14px"><div class="row"><h3 class="grow" style="margin:0">Cycle ${x.cycle_id} · ${esc(x.distributor)}</h3><label>Delivery status <select data-ds="${x.cycle_id}">${["pending", "dispatched", "delivered"].map((s) => `<option ${s === x.delivery_status ? "selected" : ""}>${s}</option>`).join("")}</select></label></div><div class="spacer"></div>
      ${billsTable(x, [["Household", (b) => esc(b.name)], ["Phone", (b) => esc(b.phone)], ["#Bill", (b) => rs(b.pay)], ["Payment", (b) => b.paid ? '<span class="badge">received</span>' : '<span class="badge warn">unpaid</span>'], ["Collected", (b) => `<input type="checkbox" data-co="${x.cycle_id}/${b.bill_id}" ${b.collected ? "checked" : ""} aria-label="Collected by ${esc(b.name)}">`]])}</div>`).join("") : empty("No approved cycle yet."));
    $$("[data-ds]", c).forEach((s) => s.onchange = guard(async () => { await cpost(`/api/collector/cycles/${s.dataset.ds}/delivery`, { status: s.value }); toast("Delivery status updated"); }));
    $$("[data-co]", c).forEach((s) => s.onchange = guard(async () => { const [cy, bi] = s.dataset.co.split("/"); await cpost(`/api/collector/cycles/${cy}/bills/${bi}/collected`, { collected: s.checked }); toast("Updated"); }));
  },
  async reports(c) {
    const { cycles } = await cget("/api/collector/bills");
    const tot = cycles.reduce((a, x) => ({ pay: a.pay + x.summary.pay_total, saved: a.saved + x.summary.saved_total, hh: a.hh + x.summary.households }), { pay: 0, saved: 0, hh: 0 });
    c.innerHTML = `${head("Reports", '<span class="grow"></span><button class="btn" id="csv">Download CSV</button>')}<div class="stats">${stat("Cycles", cycles.length)}${stat("Total billed", rs(tot.pay), 1)}${stat("Total household savings", rs(tot.saved), 1)}${stat("Avg saving per household bill", rs(tot.hh ? tot.saved / tot.hh : 0))}</div>
      ${table(["Cycle", "Closed", "Seller", "#Households", "#Billed", "#Saved", "#Saved per household", "Delivery"], cycles.map((x) => [x.cycle_id, fmtDate(x.closed_at), esc(x.distributor), x.summary.households, rs(x.summary.pay_total), rs(x.summary.saved_total), rs(x.summary.saved_per_household), statusBadge(x.delivery_status)]), "No completed cycles yet.")}
      ${cycles.length ? `<div class="spacer"></div><div class="card"><h3>Savings per household (all cycles)</h3>${bars(cycles.flatMap((x) => x.bills.map((b) => ({ l: `${b.name} · c${x.cycle_id}`, v: b.saved }))))}</div>` : ""}`;
    $("#csv").onclick = () => { const rows = [["cycle", "distributor", "household", "phone", "pay", "shop_price", "saved", "payment_choice", "received", "collected", "delivery"]]; cycles.forEach((x) => x.bills.forEach((b) => rows.push([x.cycle_id, x.distributor, b.name, b.phone, b.pay, b.local_cost, b.saved, b.payment_choice, b.paid ? "yes" : "no", b.collected ? "yes" : "no", x.delivery_status]))); csv("village_report.csv", rows); };
  },
  async settings(c) { c.innerHTML = settingsCard(); wireSettings(c); },
};

/* ------------------------------------------------------------------ customer orders, finance, maps (all roles) */
const ST = { placed: "Placed", confirmed: "Confirmed", processing: "Seller processing", ready: "Confirmed by seller, ready for delivery partner", assigned: "Delivery Partner assigned", out_for_delivery: "Out for delivery", delivered: "Delivered", cancelled: "Cancelled" };
const PAY = { unpaid: "Not paid", pending: "Pending", paid: "Paid", failed: "Failed" };
const pbadge = (s) => `<span class="badge ${s === "paid" || s === "delivered" ? "" : s === "failed" || s === "cancelled" ? "bad" : "warn"}">${esc(ST[s] || PAY[s] || s)}</span>`;
const GREEN = "#00BF6D", ORANGE = "#FE9901", DARK = "#087949", GREY = "#9aa5a0", RED = "#F03738";
const todayStr = () => new Date().toISOString().slice(0, 10);
const monthStart = (d) => d.slice(0, 8) + "01";
const monthEnd = (d) => { const x = new Date(+d.slice(0, 4), +d.slice(5, 7), 0); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`; };
const shiftMonth = (d, n) => { const x = new Date(+d.slice(0, 4), +d.slice(5, 7) - 1 + n, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-01`; };

function svgPie(slices) {
  const tot = slices.reduce((a, s) => a + s.v, 0);
  if (!tot) return empty("No successful payments in this range.");
  let a0 = -Math.PI / 2, paths = "";
  slices.forEach((s) => {
    if (!s.v) return;
    const a1 = a0 + (s.v / tot) * 2 * Math.PI, big = a1 - a0 > Math.PI ? 1 : 0;
    if (s.v === tot) paths += `<circle cx="100" cy="100" r="80" fill="${s.c}"/>`;
    else paths += `<path d="M100 100 L${100 + 80 * Math.cos(a0)} ${100 + 80 * Math.sin(a0)} A80 80 0 ${big} 1 ${100 + 80 * Math.cos(a1)} ${100 + 80 * Math.sin(a1)} Z" fill="${s.c}"/>`;
    a0 = a1;
  });
  return `<div class="pie"><svg viewBox="0 0 200 200" role="img" aria-label="Cash versus UPI">${paths}<circle cx="100" cy="100" r="42" fill="var(--surface)"/></svg>
    <div>${slices.map((s) => `<div class="leg"><i style="background:${s.c}"></i>${esc(s.l)}: <b>${rs(s.v)}</b> (${Math.round(s.v / tot * 100)}%)</div>`).join("")}</div></div>`;
}
function svgBars(daily, key, color, label) {
  const max = Math.max(1, ...daily.map((d) => d[key])), W = Math.max(320, daily.length * 22), H = 160;
  const bw = W / daily.length;
  return `<div class="scrollx"><svg viewBox="0 0 ${W} ${H + 28}" style="min-width:${Math.min(W, 900)}px;width:100%" role="img" aria-label="${esc(label)}">
    ${daily.map((d, i) => { const h = (d[key] / max) * H; return `<g><rect x="${i * bw + 3}" y="${H - h}" width="${Math.max(2, bw - 6)}" height="${h}" rx="3" fill="${color}"><title>${esc(d.date)}: ${key === "orders" ? d[key] : rs(d[key])}</title></rect>
      ${daily.length <= 31 && (i % Math.ceil(daily.length / 12) === 0) ? `<text x="${i * bw + bw / 2}" y="${H + 16}" font-size="10" text-anchor="middle" fill="${GREY}">${esc(d.date.slice(8))}</text>` : ""}</g>`; }).join("")}</svg></div>`;
}
function svgLine(daily) {
  let run = 0; const pts = daily.map((d) => (run += d.gross));
  const max = Math.max(1, ...pts), W = 600, H = 150, step = W / Math.max(1, pts.length - 1);
  const p = pts.map((v, i) => `${i * step},${H - (v / max) * H}`).join(" ");
  return `<svg viewBox="0 0 ${W} ${H + 20}" style="width:100%" role="img" aria-label="Cumulative gross sales"><polyline points="${p}" fill="none" stroke="${GREEN}" stroke-width="3"/>
    <text x="0" y="${H + 16}" font-size="10" fill="${GREY}">${esc(daily[0].date)}</text><text x="${W}" y="${H + 16}" font-size="10" text-anchor="end" fill="${GREY}">${esc(daily[daily.length - 1].date)} · ${rs(run)}</text></svg>`;
}
const stackBar = (counts) => {
  const parts = [["delivered", "Completed", GREEN], ["cancelled", "Cancelled", RED]];
  const rest = Object.entries(counts).filter(([k]) => !["delivered", "cancelled"].includes(k)).reduce((a, [, v]) => a + v, 0);
  const all = [...parts.map(([k, l, c]) => ({ l, v: counts[k], c })), { l: "In progress", v: rest, c: ORANGE }];
  const tot = all.reduce((a, x) => a + x.v, 0);
  if (!tot) return empty("No orders in this range.");
  return `<div class="stackbar">${all.filter((x) => x.v).map((x) => `<span style="width:${x.v / tot * 100}%;background:${x.c}" title="${x.l}: ${x.v}"></span>`).join("")}</div>
    <div>${all.map((x) => `<div class="leg"><i style="background:${x.c}"></i>${x.l}: <b>${x.v}</b></div>`).join("")}</div>`;
};

async function financePage(c) {
  const admin = me.role === "admin";
  const f = { from: monthStart(todayStr()), to: todayStr(), method: "", status: "", village: "" };
  const qs = (o = f) => Object.entries(o).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const title = { admin: "Financial overview", distributor: "My earnings", collector: "My collections" }[me.role];
  c.innerHTML = `${head(title, admin ? '<span class="grow"></span><a class="btn outline" id="exp" href="#">Export report (CSV)</a>' : "")}
    <div class="card"><div class="toolbar"><button class="btn small outline" id="pm">‹ Month</button><input type="date" id="fd" aria-label="From"><input type="date" id="td" aria-label="To">
      <button class="btn small outline" id="nm">Month ›</button><button class="btn small outline" id="tdy">Today</button>
      <select id="fm" aria-label="Payment method"><option value="">All methods</option><option value="cod">Cash</option><option value="upi">UPI</option></select>
      <select id="fs" aria-label="Order status"><option value="">All statuses</option>${Object.entries(ST).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
      ${admin ? '<input id="fv" placeholder="Village (optional)" aria-label="Village">' : ""}</div></div><div id="fin"><div class="empty"><span class="spinner"></span></div></div>`;
  const draw = guard(async () => {
    $("#fd").value = f.from; $("#td").value = f.to;
    const d = await get("/api/finance?" + qs());
    const k = d.kpis, tdy = todayStr();
    const todayD = d.daily.find((x) => x.date === tdy);
    const tiles = [["Gross sales", rs(k.gross_sales), 1], ["Collected (cash + UPI)", rs(k.collections_total), 1], ["Cash", rs(k.cash_collected)], ["UPI", rs(k.upi_received)],
      ["Pending payments", `${rs(k.pending_payments)} (${k.pending_count})`], ["Completed orders", k.orders_completed], ["Cancelled orders", `${k.orders_cancelled} · ${rs(k.cancelled_value)}`], ["Completion rate", k.completion_rate + "%"]];
    if (k.distributor_earnings != null) tiles.push(["Seller earnings", rs(k.distributor_earnings)]);
    if (k.platform_revenue != null) tiles.push(["Platform revenue (hub fee)", rs(k.platform_revenue)]);
    if (todayD) tiles.unshift(["Today: delivered sales", rs(todayD.gross)]);
    $("#fin").innerHTML = `<div class="stats">${tiles.map(([l, v, a]) => stat(l, v, a)).join("")}</div>
      <div class="cols2"><div class="card"><h3>Cash vs UPI</h3>${svgPie([{ l: "Cash", v: k.cash_collected, c: ORANGE }, { l: "UPI", v: k.upi_received, c: GREEN }])}</div>
      <div class="card"><h3>Orders: completed, cancelled, in progress</h3>${stackBar(d.status_counts)}</div></div>
      <div class="card" style="margin-top:14px"><h3>Daily gross sales (delivered orders)</h3>${svgBars(d.daily, "gross", GREEN, "Daily sales")}</div>
      <div class="cols2" style="margin-top:14px"><div class="card"><h3>Month overview (cumulative sales)</h3>${svgLine(d.daily)}</div>
      <div class="card"><h3>Compare two days</h3><div class="toolbar"><input type="date" id="c1" value="${tdy}"><input type="date" id="c2"><button class="btn small" id="cmp">Compare</button></div><div id="cmpout" class="muted">Pick two days.</div></div></div>
      ${d.by_distributor ? `<h3>Earnings by seller</h3>${table(["Seller", "#Earnings"], d.by_distributor.map((r) => [esc(r.distributor), rs(r.earnings)]), "No completed cycles in this range.")}` : ""}
      ${d.by_collector ? `<h3>Cash collected by delivery partner</h3>${table(["Delivery Partner", "#Cash collected"], d.by_collector.map((r) => [esc(r.collector), rs(r.cash_collected)]), "No cash recorded in this range.")}` : ""}
      <h3>Transactions</h3>${table(["When", "Order", "Method", "#Amount", "Status", "Gateway id", "Village"], d.transactions.map((t) => [fmtDate(t.paid_at), "#" + t.order_id, t.method === "upi" ? "UPI" : "Cash", rs(t.amount), pbadge("paid"), esc(t.provider_payment_id || "-"), esc(t.village)]), "No payments in this range.")}
      <details class="card" style="margin-top:14px"><summary><b>How these numbers are worked out</b></summary><ul>${Object.entries(d.definitions).map(([a, b]) => `<li><b>${esc(a.replace(/_/g, " "))}</b>: ${esc(b)}</li>`).join("")}</ul></details>`;
    $("#cmp").onclick = guard(async () => {
      const a = $("#c1").value, b = $("#c2").value; if (!a || !b) return;
      const [x, y] = await Promise.all([get(`/api/finance?from=${a}&to=${a}`), get(`/api/finance?from=${b}&to=${b}`)]);
      const row = (n, r) => `<tr><td>${n}</td><td>${rs(r.kpis.gross_sales)}</td><td>${rs(r.kpis.collections_total)}</td><td>${r.kpis.orders_completed}</td></tr>`;
      $("#cmpout").innerHTML = `<table class="tbl"><thead><tr><th>Day</th><th>Sales</th><th>Collected</th><th>Completed</th></tr></thead><tbody>${row(a, x)}${row(b, y)}</tbody></table>`;
    });
    const e = $("#exp"); if (e) e.href = "/api/finance/export?" + qs();
  });
  const bind = (id, fn) => { $(id).onchange = () => { fn(); draw(); }; };
  bind("#fd", () => (f.from = $("#fd").value)); bind("#td", () => (f.to = $("#td").value)); bind("#fm", () => (f.method = $("#fm").value)); bind("#fs", () => (f.status = $("#fs").value));
  if (admin) $("#fv").onchange = () => { f.village = $("#fv").value.trim(); draw(); };
  $("#pm").onclick = () => { const s = shiftMonth(f.from, -1); f.from = s; f.to = monthEnd(s); draw(); };
  $("#nm").onclick = () => { const s = shiftMonth(f.from, 1); f.from = s; f.to = monthEnd(s) > todayStr() ? todayStr() : monthEnd(s); draw(); };
  $("#tdy").onclick = () => { f.from = f.to = todayStr(); draw(); };
  await draw();
}

const NEXT = { distributor: { processing: ["ready", "Confirm order (ready for delivery partner)"] }, collector: { ready: ["assigned", "Take this order"], assigned: ["out_for_delivery", "Start delivery"], out_for_delivery: ["delivered", "Mark delivered"] }, admin: {} };
async function customerOrdersPage(c) {
  let status = "";
  const load = guard(async () => {
    const d = await get("/api/orders" + (status ? `?status=${status}` : ""));
    $("#olist").innerHTML = table(["Order", "Customer", "Village", "Items", "#Total", "Payment", "Status", "Actions"], d.orders.map((o) => {
      const act = [];
      const nx = (NEXT[me.role] || {})[o.status];
      if (nx) act.push(`<button class="btn small" data-st="${o.id}" data-to="${nx[0]}">${nx[1]}</button>`);
      if (me.role === "collector" && o.status === "delivered" && o.payment_method === "cod" && o.payment_status !== "paid") act.push(`<button class="btn small" data-cod="${o.id}">Cash collected</button>`);
      if (me.role !== "distributor" && !["delivered", "cancelled"].includes(o.status)) act.push(`<button class="btn small danger" data-can="${o.id}">Cancel</button>`);
      return [`#${o.id}<div class="muted" style="font-size:12px">${fmtDate(o.created_at)}</div>`, esc(o.customer || "") + `<div class="muted" style="font-size:12px">${esc(o.phone || "")}</div>`, esc(o.village),
        o.lines.map((l) => `${esc(l.name)} ${esc(l.qty)} ${esc(l.unit)}`).join("<br>"), rs(o.final_total != null ? o.final_total : o.est_total) + (o.final_total == null ? ' <span class="muted">est.</span>' : ""),
        `${o.payment_method === "upi" ? "UPI" : "Cash"} ${pbadge(o.payment_status)}`, pbadge(o.status), `<div class="pill-actions">${act.join("")}</div>`];
    }), "No customer orders yet.");
    $$("[data-st]").forEach((b) => b.onclick = guard(async () => { await post(`/api/orders/${b.dataset.st}/status`, { status: b.dataset.to }); toast("Updated"); load(); }));
    $$("[data-cod]").forEach((b) => b.onclick = guard(async () => { if (await confirmDlg("Confirm you received the cash for this order?", "Cash received", false)) { await post(`/api/orders/${b.dataset.cod}/cod-collected`); toast("Cash recorded"); load(); } }));
    $$("[data-can]").forEach((b) => b.onclick = guard(async () => {
      const r = prompt("Reason for cancelling (required):"); if (!r) return;
      await post(`/api/orders/${b.dataset.can}/cancel`, { reason: r }); toast("Cancelled"); load();
    }));
  });
  c.innerHTML = `${head("Customer orders")}<p class="muted">Lifecycle: placed → confirmed → seller processing → ready → delivery partner assigned → out for delivery → delivered.</p>
    <div class="toolbar"><select id="sf" aria-label="Status"><option value="">All statuses</option>${Object.entries(ST).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select><button class="btn small outline" id="rf">Refresh</button></div><div id="olist"></div>`;
  $("#sf").onchange = () => { status = $("#sf").value; load(); }; $("#rf").onclick = load;
  await load();
}

/* Live tracking for admin and distributor: every delivery that is out, with the collector's last position. */
async function trackingPage(c) {
  c.innerHTML = `${head("Live tracking")}<p class="muted">Shows only deliveries that are out for delivery. Delivery Partner positions refresh every 5 seconds and are not stored as history.</p>
    <div class="card"><div id="mmap" class="mapbox tall"></div><div id="mlist" style="margin-top:10px"></div></div>`;
  const map = PKMap.create($("#mmap"), [12.97, 77.59], 11); const layer = map ? L.layerGroup().addTo(map) : null; let fit = false;
  const tick = async () => {
    if (!$("#mmap")) return clearInterval(timer);
    let d; try { d = await get("/api/monitor"); } catch (e) { return; }
    $("#mlist").innerHTML = table(["Order", "Village", "Delivery Partner", "Customer", "Delivery Partner position"], d.deliveries.map((x) => ["#" + x.id, esc(x.village), esc(x.collector || "-"), esc(x.customer || ""), x.collector_location ? `updated ${fmtDate(x.collector_location.ts)}` : "waiting for GPS"]), "Nothing is out for delivery right now.");
    if (!map) return; layer.clearLayers(); const pts = [];
    d.deliveries.forEach((x) => {
      if (x.destination.lat != null) { PKMap.pin(layer, x.destination.lat, x.destination.lng, `#${x.id} ${x.destination.address || ""}`, ORANGE); pts.push([x.destination.lat, x.destination.lng]); }
      if (x.collector_location) { PKMap.pin(layer, x.collector_location.lat, x.collector_location.lng, `${x.collector || "Delivery Partner"} (#${x.id})`, GREEN); pts.push([x.collector_location.lat, x.collector_location.lng]); }
    });
    if (pts.length && !fit) { map.fitBounds(L.latLngBounds(pts).pad(0.3)); fit = true; }
  };
  await tick(); const timer = setInterval(tick, 5000);
}

/* Delivery Partner: deliveries map, own live location (only while something is out for delivery), route to the chosen next stop. */
let shareStop = null;
async function deliveriesPage(c) {
  c.innerHTML = `${head("Deliveries map")}<div class="card"><div class="row"><span id="gpsmsg" class="muted grow">Location is shared only while an order is out for delivery.</span></div>
    <div id="dmap" class="mapbox tall"></div><div id="dinfo" class="muted" style="margin-top:8px"></div></div><div id="dlist" style="margin-top:14px"></div>`;
  const map = PKMap.create($("#dmap"), [12.97, 77.59], 12); const layer = map ? L.layerGroup().addTo(map) : null;
  let me_pos = null, mepin = null, target = null, routeLine = null, lastSend = 0, sharing = false, lastRoute = 0, data = [];
  const msg = (t, bad) => { const e = $("#gpsmsg"); if (e) { e.textContent = t; e.style.color = bad ? "var(--error)" : ""; } };
  const startShare = () => {
    if (sharing) return; sharing = true;
    shareStop = PKMap.watch(async (p) => {
      me_pos = p; msg("Sharing live location ✓ (accuracy ±" + Math.round(p[2] || 0) + " m)");
      if (map) { if (mepin) mepin.setLatLng([p[0], p[1]]); else mepin = PKMap.pin(map, p[0], p[1], "You", DARK); }
      if (Date.now() - lastSend > 5000) { lastSend = Date.now(); try { await post("/api/collector/location", { lat: p[0], lng: p[1], accuracy: p[2] }); } catch (e) { msg(e.message, true); } }
      routeTo();
    }, (e) => msg(e.message, true));
  };
  const stopShare = () => { if (shareStop) { shareStop(); shareStop = null; } sharing = false; if (mepin && map) { map.removeLayer(mepin); mepin = null; } msg("Location is shared only while an order is out for delivery."); };
  const routeTo = async () => {
    if (!target || !me_pos || !map || Date.now() - lastRoute < 15000) return; lastRoute = Date.now();
    const r = await PKMap.route([me_pos[0], me_pos[1]], [target.lat, target.lng]);
    if (routeLine) map.removeLayer(routeLine); routeLine = L.polyline(r.coords, { color: GREEN, weight: 5, dashArray: r.road ? null : "6 8" }).addTo(map);
    $("#dinfo").innerHTML = `Next stop #${target.id}: ~${r.minutes} min · ${r.km.toFixed(1)} km${r.road ? "" : " (straight line; road route unavailable)"} · <a target="_blank" rel="noopener" href="${PKMap.gmapsLink(target.lat, target.lng)}">Navigate (Google Maps)</a> · <a target="_blank" rel="noopener" href="${PKMap.navLink(target.lat, target.lng)}">Navigate (OpenStreetMap)</a>`;
  };
  const load = guard(async () => {
    if (!$("#dmap")) return stopShare();
    data = (await get("/api/collector/deliveries")).deliveries;
    const out = data.filter((o) => o.status === "out_for_delivery");
    if (out.length) startShare(); else stopShare();
    if (layer) { layer.clearLayers(); data.forEach((o) => { if (o.lat != null) PKMap.pin(layer, o.lat, o.lng, `#${o.id} ${o.address || ""}`, o.status === "out_for_delivery" ? ORANGE : GREY); }); }
    $("#dlist").innerHTML = table(["Order", "Customer", "Address", "Status", "Actions"], data.map((o) => {
      const nx = NEXT.collector[o.status];
      return ["#" + o.id, esc(o.customer || ""), (o.address ? esc(o.address) : '<span class="muted">no address</span>') + (o.lat != null ? "" : ' <span class="badge warn">no map location</span>'), pbadge(o.status),
        `<div class="pill-actions">${o.lat != null ? `<button class="btn small outline" data-go="${o.id}">Go here next</button>` : ""}${nx ? `<button class="btn small" data-st="${o.id}" data-to="${nx[0]}">${nx[1]}</button>` : ""}</div>`];
    }), "No orders are ready for collection or delivery.");
    $$("[data-go]").forEach((b) => b.onclick = () => { const o = data.find((x) => x.id === +b.dataset.go); target = { id: o.id, lat: o.lat, lng: o.lng }; lastRoute = 0; if (!me_pos) $("#dinfo").innerHTML = `Next stop #${o.id}. Start a delivery to share your position and see the route.`; routeTo(); if (map) map.setView([o.lat, o.lng], 15); });
    $$("[data-st]").forEach((b) => b.onclick = guard(async () => { await post(`/api/orders/${b.dataset.st}/status`, { status: b.dataset.to }); toast("Updated"); load(); }));
  });
  await load();
  const t = setInterval(() => { if (!$("#dmap")) { clearInterval(t); stopShare(); } else load(); }, 15000);
}

PAGES.admin.custorders = PAGES.distributor.custorders = PAGES.collector.custorders = customerOrdersPage;
PAGES.admin.finance = PAGES.distributor.finance = PAGES.collector.finance = financePage;
PAGES.admin.tracking = PAGES.distributor.tracking = trackingPage;
PAGES.collector.deliveries = deliveriesPage;

/* ------------------------------------------------------------------ start */
window.addEventListener("hashchange", () => { if (me) render(); });
/* ------------------------------------------------------------------ CUSTOMER ORDERS, FINANCE, TRACKING (all roles) */
const OST = { placed: "New order", confirmed: "Waiting for prices", processing: "With seller", ready: "Packed, ready for delivery partner", assigned: "Delivery Partner has it", out_for_delivery: "On the way", delivered: "Delivered", cancelled: "Cancelled" };
const ostBadge = (s) => `<span class="badge ${s === "cancelled" ? "bad" : s === "delivered" ? "" : "warn"}">${esc(OST[s] || s)}</span>`;
const payBadge = (o) => `<span class="badge ${o.payment_status === "paid" ? "" : o.payment_status === "failed" ? "bad" : "warn"}">${esc((o.payment_method || "").toUpperCase())} · ${esc(o.payment_status)}</span>`;
const ymd = (d = new Date()) => { const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000); return z.toISOString().slice(0, 10); };
const mxSvgPie = (parts) => {
  const total = parts.reduce((a, p) => a + p.v, 0);
  if (!total) return `<div class="empty">No data in this range.</div>`;
  let a0 = -Math.PI / 2, out = "";
  parts.forEach((p) => {
    const a1 = a0 + (p.v / total) * Math.PI * 2, big = a1 - a0 > Math.PI ? 1 : 0;
    const pt = (a) => `${60 + 54 * Math.cos(a)},${60 + 54 * Math.sin(a)}`;
    out += parts.filter((q) => q.v > 0).length === 1 ? `<circle cx="60" cy="60" r="54" fill="${p.c}"/>` : p.v > 0 ? `<path d="M60,60 L${pt(a0)} A54,54 0 ${big} 1 ${pt(a1)} Z" fill="${p.c}"/>` : "";
    a0 = a1;
  });
  return `<div class="pie"><svg viewBox="0 0 120 120" role="img" aria-label="pie chart">${out}<circle cx="60" cy="60" r="26" fill="var(--surface)"/></svg><div>${parts.map((p) => `<div class="lg"><i style="background:${p.c}"></i>${esc(p.l)}: <b>${esc(p.t || rs(p.v))}</b> <span class="muted">(${Math.round(p.v / total * 100)}%)</span></div>`).join("")}</div></div>`;
};
const mxSvgBars = (rows, key, color, fmt = rs) => {
  const W = 640, H = 190, pad = 28, max = Math.max(1, ...rows.map((r) => r[key])), bw = (W - pad * 2) / Math.max(rows.length, 1);
  return `<svg viewBox="0 0 ${W} ${H}" class="barsvg" role="img" aria-label="bar chart"><line x1="${pad}" y1="${H - 24}" x2="${W - pad}" y2="${H - 24}" stroke="var(--line)"/>` +
    rows.map((r, i) => { const h = (r[key] / max) * (H - 60), x = pad + i * bw; return `<g><rect x="${x + 2}" y="${H - 24 - h}" width="${Math.max(bw - 4, 2)}" height="${h}" rx="3" fill="${color}"><title>${esc(r.date)}: ${esc(fmt(r[key]))}</title></rect>${rows.length <= 16 || i % Math.ceil(rows.length / 12) === 0 ? `<text x="${x + bw / 2}" y="${H - 8}" font-size="9" text-anchor="middle" fill="var(--muted)">${esc(r.date.slice(8))}</text>` : ""}</g>`; }).join("") +
    `<text x="${pad}" y="12" font-size="10" fill="var(--muted)">max ${esc(fmt(max))}</text></svg>`;
};
const mxSvgLine = (rows, key, color) => {
  const W = 640, H = 150, pad = 28, max = Math.max(1, ...rows.map((r) => r[key])), n = Math.max(rows.length - 1, 1);
  const pts = rows.map((r, i) => `${pad + (i / n) * (W - 2 * pad)},${H - 20 - (r[key] / max) * (H - 40)}`).join(" ");
  return `<svg viewBox="0 0 ${W} ${H}" class="barsvg" role="img" aria-label="line chart"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2.5"/>${rows.map((r, i) => `<circle cx="${pad + (i / n) * (W - 2 * pad)}" cy="${H - 20 - (r[key] / max) * (H - 40)}" r="3" fill="${color}"><title>${esc(r.date)}: ${esc(rs(r[key]))}</title></circle>`).join("")}</svg>`;
};
const mxGREEN = "#00BF6D", mxORANGE = "#FE9901", mxDARK = "#087949", mxRED = "#F03738";

const moneyPages = {
  async custorders(c) {
    const role = me.role;
    c.innerHTML = `${head("Customer orders", '<span class="grow"></span><select id="sf"><option value="">All statuses</option>' + Object.entries(OST).map(([k, v]) => `<option value="${k}">${v}</option>`).join("") + '</select>')}
      <p class="muted">Each order shows what has to happen next and who does it.</p><div id="ol"></div>`;
    const load = async () => {
      const r = await get("/api/orders" + ($("#sf").value ? `?status=${$("#sf").value}` : ""));
      const nextStep = (o) => {   // one plain sentence: what must happen now, and who does it
        const who = { collector: "collector", distributor: "distributor", admin: "admin" }[role];
        const t = {
          placed: role === "collector" ? "Close the village basket so sellers can send prices." : "Waiting for the delivery partner to close the village basket.",
          confirmed: role === "distributor" ? "Send your price for this basket." : role === "collector" ? "Compare the prices and approve one seller." : "Waiting for a seller to be approved.",
          processing: role === "distributor" ? "Pack the goods, then press Confirm order." : "The seller is packing this order.",
          ready: role === "collector" ? "Collect it from the seller, then press Take." : "Waiting for the delivery partner to take it.",
          assigned: role === "collector" ? "Press Start delivery when you leave." : "Delivery Partner will start delivery soon.",
          out_for_delivery: role === "collector" ? "Hand it to the customer, then press Delivered." : "On its way to the customer.",
          delivered: o.payment_method === "cod" && o.payment_status !== "paid" ? (role === "collector" ? "Take the cash and press Cash received." : "Cash is to be collected.") : "Done.",
          cancelled: "Cancelled."}[o.status];
        return t ? `<div class="muted" style="font-size:13px;margin-top:4px">${esc(t)}</div>` : "";
      };
      const btns = (o) => {
        const b = [];
        if (role === "distributor") {
          if (o.status === "confirmed" && o.basket_id) return `<a class="btn small" href="#/requests/${o.basket_id}">Send prices</a>`;
          if (o.status === "processing") return `<button class="btn small" data-a="ready" data-o="${o.id}">Confirm order</button>`;
          return "";
        }
        if (role === "collector" && o.status === "placed") return `<button class="btn small" data-close="${esc(o.village)}">Close basket and ask for prices</button>`;
        if (role === "collector" && o.status === "confirmed") return `<a class="btn small" href="#/comparison">Compare prices</a>`;
        if (role === "admin" && o.status === "processing") b.push(["ready", "Confirm order (ready for delivery partner)"]);
        if (role === "collector" || role === "admin") {
          if (o.status === "ready") b.push(["assigned", role === "admin" ? "Assign" : "Take"]);
          if (o.status === "assigned") b.push(["out_for_delivery", "Start delivery"]);
          if (o.status === "out_for_delivery") b.push(["delivered", "Delivered"]);
          if (o.status === "delivered" && o.payment_method === "cod" && o.payment_status !== "paid") b.push(["cod", "Cash received"]);
        }
        if (!["delivered", "cancelled"].includes(o.status)) b.push(["cancel", "Cancel"]);
        return b.map(([k, l]) => `<button class="btn small ${k === "cancel" ? "danger" : k === "ready" || k === "assigned" || k === "out_for_delivery" || k === "delivered" || k === "cod" ? "" : "outline"}" data-a="${k}" data-o="${o.id}">${l}</button>`).join(" ");
      };
      $("#ol").innerHTML = table(["#", "When", "Customer", "Village", "Items", "#Total", "Payment", "Status / next step", "Action"], r.orders.map((o) => [
        "#" + o.id, fmtDate(o.created_at), esc((o.customer || "") + " " + (o.phone || "")), esc(o.village),
        esc(o.lines.map((l) => `${l.name} ${l.qty} ${l.unit}`).join(", ")), rs(o.final_total != null ? o.final_total : o.est_total) + (o.final_total == null ? " est." : ""),
        payBadge(o), ostBadge(o.status) + nextStep(o), btns(o)]), "No customer orders yet.");
      $$("[data-close]").forEach((b) => b.onclick = async () => { try { if (!(await confirmDlg("Close the basket now? New orders will go into the next basket.", "Close basket", false))) return;
        await post("/api/collector/close-basket" + (me.villages.length > 1 ? `?village=${encodeURIComponent(b.dataset.close)}` : "")); toast("Basket closed. Sellers can now send prices."); load(); } catch (e) { toast(e.message, true); } });
      $$("[data-a]").forEach((b) => b.onclick = async () => {
        const id = b.dataset.o, a = b.dataset.a;
        try {
          if (a === "cod") { if (!(await confirmDlg("Confirm you have received the cash for this order?", "Cash received", false))) return; await post(`/api/orders/${id}/cod-collected`); }
          else if (a === "cancel") { const why = prompt("Reason for cancelling (required):"); if (!why) return; await post(`/api/orders/${id}/cancel`, { reason: why }); }
          else await post(`/api/orders/${id}/status`, { status: a });
          toast("Updated"); load();
        } catch (e) { toast(e.message, true); }
      });
    };
    $("#sf").onchange = () => load().catch((e) => toast(e.message, true));
    await load();
  },

  async finance(c) {
    const st = moneyPages._f || (moneyPages._f = { from: ymd().slice(0, 8) + "01", to: ymd(), method: "", status: "" });
    const shiftMonth = (d) => { const [y, m] = st.from.split("-").map(Number); const first = new Date(y, m - 1 + d, 1), last = new Date(y, m + d, 0); st.from = ymd(first); st.to = ymd(last); };
    const q = () => `?from=${st.from}&to=${st.to}` + (st.method ? `&method=${st.method}` : "") + (st.status ? `&status=${st.status}` : "");
    const title = me.role === "admin" ? "Financial dashboard" : me.role === "distributor" ? "Earnings" : "Collections";
    const draw = async () => {
      const f = await get("/api/finance" + q()), k = f.kpis;
      const days = f.daily, today = days.find((d) => d.date === ymd()), yest = days.find((d) => d.date === ymd(new Date(Date.now() - 864e5)));
      const cards = [["Gross sales", rs(k.gross_sales), 1], ["Collections received", rs(k.collections_total)], ["Cash collected", rs(k.cash_collected)], ["UPI received", rs(k.upi_received)],
        ["Pending payments", `${rs(k.pending_payments)} (${k.pending_count})`], ["Orders placed", k.orders_placed], ["Completed", k.orders_completed], ["Cancelled", `${k.orders_cancelled} · ${rs(k.cancelled_value)}`]];
      if (k.platform_revenue != null) cards.push(["Platform revenue (hub fee)", rs(k.platform_revenue)]);
      if (k.distributor_earnings != null) cards.push(["Seller earnings", rs(k.distributor_earnings)]);
      $("#fb").innerHTML = `<div class="stats">${cards.map(([l, v, a]) => stat(l, v, a)).join("")}</div>
        <div class="cols2"><div class="card"><h3>Cash vs UPI</h3>${mxSvgPie([{ l: "Cash on delivery", v: k.cash_collected, c: mxORANGE }, { l: "UPI", v: k.upi_received, c: mxGREEN }])}</div>
        <div class="card"><h3>Completed vs cancelled</h3>${mxSvgPie([{ l: "Completed", v: k.orders_completed, c: mxGREEN, t: String(k.orders_completed) }, { l: "Cancelled", v: k.orders_cancelled, c: mxRED, t: String(k.orders_cancelled) },
          { l: "Still open", v: Math.max(0, k.orders_placed - k.orders_completed - k.orders_cancelled), c: "#9aa8a0", t: String(Math.max(0, k.orders_placed - k.orders_completed - k.orders_cancelled)) }])}<div class="muted">Completion rate ${k.completion_rate}%</div></div></div>
        <div class="card"><h3>Daily gross sales</h3>${mxSvgBars(days, "gross", mxGREEN)}</div>
        <div class="cols2"><div class="card"><h3>Monthly overview: collections per day</h3>${mxSvgLine(days.map((d) => ({ date: d.date, v: d.cash + d.upi })), "v", mxDARK)}</div>
        <div class="card"><h3>Today vs yesterday</h3>${table(["", "#Today", "#Yesterday"], [["Gross sales", rs(today ? today.gross : 0), rs(yest ? yest.gross : 0)], ["Cash", rs(today ? today.cash : 0), rs(yest ? yest.cash : 0)], ["UPI", rs(today ? today.upi : 0), rs(yest ? yest.upi : 0)], ["Completed orders", today ? today.orders : 0, yest ? yest.orders : 0]])}
          <p class="muted" style="font-size:12px">Only days inside the selected range are compared.</p></div></div>
        ${f.by_distributor ? `<div class="card"><h3>By seller</h3>${table(["Seller", "#Earnings"], f.by_distributor.map((r) => [esc(r.distributor), rs(r.earnings)]), "No completed deliveries in this range.")}</div>` : ""}
        ${f.by_collector ? `<div class="card" style="margin-top:14px"><h3>By delivery partner (cash held)</h3>${table(["Delivery Partner", "#Cash collected"], f.by_collector.map((r) => [esc(r.collector), rs(r.cash_collected)]), "No cash collected in this range.")}</div>` : ""}
        <div class="card" style="margin-top:14px"><h3>Transaction history</h3>${table(["Payment", "Order", "Method", "#Amount", "Gateway id", "When", "Village"], f.transactions.map((t) => ["#" + t.payment_id, "#" + t.order_id, esc(t.method.toUpperCase()), rs(t.amount), esc(t.provider_payment_id || "cash"), fmtDate(t.paid_at), esc(t.village)]), "No payments in this range.")}</div>
        <details class="card" style="margin-top:14px"><summary><b>How these numbers are worked out</b></summary><ul>${Object.entries(f.definitions).map(([a, b]) => `<li><b>${esc(a.replace(/_/g, " "))}</b>: ${esc(b)}</li>`).join("")}</ul><p class="muted">Dates use the server time zone (UTC${f.timezone_offset_min >= 0 ? "+" : ""}${f.timezone_offset_min / 60}).</p></details>`;
    };
    c.innerHTML = `${head(title, me.role === "admin" ? '<span class="grow"></span><a class="btn outline" id="ex" href="#">Export CSV (audit report)</a>' : "")}
      <div class="toolbar"><button class="btn small outline" id="pm">‹ Month</button><label class="muted">From <input type="date" id="df" value="${st.from}"></label><label class="muted">To <input type="date" id="dt" value="${st.to}"></label>
      <button class="btn small outline" id="nm">Month ›</button><select id="fm"><option value="">All methods</option><option value="cod">Cash</option><option value="upi">UPI</option></select>
      <select id="fs"><option value="">All statuses</option>${Object.entries(OST).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></div><div id="fb"><span class="spinner"></span></div>`;
    $("#fm").value = st.method; $("#fs").value = st.status;
    const go = () => draw().catch((e) => { $("#fb").innerHTML = `<div class="err">${esc(e.message)}</div>`; });
    $("#df").onchange = (e) => { st.from = e.target.value; go(); }; $("#dt").onchange = (e) => { st.to = e.target.value; go(); };
    $("#pm").onclick = () => { shiftMonth(-1); $("#df").value = st.from; $("#dt").value = st.to; go(); }; $("#nm").onclick = () => { shiftMonth(1); $("#df").value = st.from; $("#dt").value = st.to; go(); };
    $("#fm").onchange = (e) => { st.method = e.target.value; go(); }; $("#fs").onchange = (e) => { st.status = e.target.value; go(); };
    if ($("#ex")) $("#ex").onclick = (e) => { e.preventDefault(); location.href = "/api/finance/export" + q(); };
    await go();
  },

  /* Admin and distributor: every delivery that is out right now, with the collector's last known position. */
  async tracking(c) {
    c.innerHTML = `${head("Live tracking")}<p class="muted">Shows orders that are out for delivery. A collector's position is shared only while a delivery is out and is hidden again after delivery. Updates every 5 seconds.</p>
      <div id="tm" class="mapbox tall"></div><div id="tl" style="margin-top:12px"></div>`;
    const map = PKMap.create($("#tm"), [12.97, 77.59], 11); const layer = map ? L.layerGroup().addTo(map) : null; let fit = false;
    const tick = async () => {
      if (!document.body.contains($("#tm"))) return clearInterval(timer);
      const r = await get("/api/monitor");
      if (layer) { layer.clearLayers(); const pts = [];
        r.deliveries.forEach((d) => { if (d.destination.lat != null) { PKMap.pin(layer, d.destination.lat, d.destination.lng, `#${d.id} ${d.customer || ""}`, mxORANGE); pts.push([d.destination.lat, d.destination.lng]); }
          if (d.collector_location) { PKMap.pin(layer, d.collector_location.lat, d.collector_location.lng, `${d.collector || "Delivery Partner"} (#${d.id})`, mxGREEN); pts.push([d.collector_location.lat, d.collector_location.lng]); } });
        if (pts.length && !fit) { map.fitBounds(L.latLngBounds(pts).pad(0.3)); fit = true; } }
      $("#tl").innerHTML = table(["Order", "Village", "Delivery Partner", "Destination", "Delivery Partner position"], r.deliveries.map((d) => ["#" + d.id, esc(d.village), esc(d.collector || "-"), esc(d.destination.address || (d.destination.lat != null ? "map pin" : "not set")), d.collector_location ? "live · " + fmtDate(d.collector_location.ts) : "no signal"]), "Nothing is out for delivery right now.");
    };
    let timer = setInterval(() => tick().catch(() => {}), 5000);
    await tick();
  },

  /* Delivery Partner: deliveries map, own position, route to the chosen next stop. Location is posted only while an order is out for delivery. */
  async deliveries(c) {
    c.innerHTML = `${head("Deliveries map")}<p class="muted">Your location is shared with the customer only while an order is <b>out for delivery</b>. Pick the next stop to see the route.</p>
      <div class="toolbar"><select id="next" aria-label="Next stop"></select><a class="btn small outline" id="nav" target="_blank" rel="noopener">Open navigation</a><span id="gs" class="muted"></span></div>
      <div id="dm" class="mapbox tall"></div><div id="dl" style="margin-top:12px"></div><div class="err" id="gerr"></div>`;
    const map = PKMap.create($("#dm"), [12.97, 77.59], 12); let layer = map ? L.layerGroup().addTo(map) : null, me2 = null, line = null, stopWatch = null, lastPost = 0, mine = null, list = [];
    const draw = async () => {
      const r = await get("/api/collector/deliveries"); list = r.deliveries;
      const sel = $("#next"), keep = sel.value;
      sel.innerHTML = list.filter((o) => o.lat != null).map((o) => `<option value="${o.id}">#${o.id} · ${esc(o.customer || "")} · ${esc(OST[o.status])}</option>`).join("") || '<option value="">No stops with a map pin</option>';
      if (keep) sel.value = keep;
      layer.clearLayers();
      list.forEach((o) => { if (o.lat != null) PKMap.pin(layer, o.lat, o.lng, `#${o.id} ${o.customer || ""}`, mxORANGE); });
      $("#dl").innerHTML = table(["Order", "Customer", "Address", "Items", "Status", "Actions"], list.map((o) => ["#" + o.id, esc(o.customer || ""), esc(o.address || (o.lat != null ? "map pin" : "no location")), esc(o.lines.map((l) => `${l.name} ${l.qty}`).join(", ")), ostBadge(o.status),
        o.status === "ready" ? `<button class="btn small" data-s="assigned" data-o="${o.id}">Take</button>` : o.status === "assigned" ? `<button class="btn small" data-s="out_for_delivery" data-o="${o.id}">Start delivery</button>` : o.status === "out_for_delivery" ? `<button class="btn small" data-s="delivered" data-o="${o.id}">Delivered</button>` : ""]), "No deliveries to show.");
      $$("[data-s]", $("#dl")).forEach((b) => b.onclick = async () => { try { await post(`/api/orders/${b.dataset.o}/status`, { status: b.dataset.s }); toast("Updated"); await draw(); syncWatch(); } catch (e) { toast(e.message, true); } });
      updateRoute();
    };
    const active = () => list.some((o) => o.status === "out_for_delivery");
    const updateRoute = async () => {
      const o = list.find((x) => String(x.id) === $("#next").value);
      $("#nav").classList.toggle("hidden", !o); if (!o) return;
      $("#nav").href = PKMap.gmapsLink(o.lat, o.lng);
      if (mine && map) { const rt = await PKMap.route(mine, [o.lat, o.lng]); if (line) map.removeLayer(line); line = L.polyline(rt.coords, { color: mxGREEN, weight: 5, dashArray: rt.road ? null : "6 8" }).addTo(map); $("#gs").textContent = `~${rt.minutes} min · ${rt.km.toFixed(1)} km${rt.road ? "" : " (straight line)"}`; }
    };
    const onPos = async (p) => {
      mine = [p[0], p[1]]; $("#gerr").textContent = "";
      if (map) { if (me2) me2.setLatLng(mine); else { me2 = PKMap.pin(map, mine[0], mine[1], "You", "#2563eb"); map.setView(mine, 14); } }
      if (active() && Date.now() - lastPost > 5000) { lastPost = Date.now(); try { await post("/api/collector/location", { lat: p[0], lng: p[1], accuracy: p[2] }); } catch (e) { $("#gerr").textContent = e.message; } }
    };
    const syncWatch = () => { if (!stopWatch) stopWatch = PKMap.watch(onPos, (e) => { $("#gerr").textContent = e.message + " Customers will not see live tracking until location works."; }); };
    $("#next").onchange = updateRoute;
    await draw(); syncWatch();
    const t = setInterval(() => { if (!document.body.contains($("#dm"))) { clearInterval(t); if (stopWatch) stopWatch(); return; } draw().catch(() => {}); }, 15000);
  },
};
PAGES.admin.custorders = PAGES.distributor.custorders = PAGES.collector.custorders = moneyPages.custorders;
PAGES.admin.finance = PAGES.distributor.finance = PAGES.collector.finance = moneyPages.finance;
PAGES.admin.tracking = PAGES.distributor.tracking = moneyPages.tracking;
PAGES.collector.deliveries = moneyPages.deliveries;

(async () => {
  try { const r = await get("/api/me"); me = r.user && ["admin", "distributor", "collector"].includes(r.user.role) ? r.user : null; } catch (e) { me = null; }
  
/* ================================================================== SIMPLIFIED PORTALS
   Fewer sections, plain words. Each section is one page; related old pages became tabs inside it.
   Nothing was deleted from the backend: the same APIs and rules sit behind these screens. */
const TABSEL = {};
function tabbed(hint, tabs) {
  return async (c, arg) => {
    const want = route().tab;
    const key = me.role + ":" + route().id;
    let cur = tabs.find((t) => t[0] === want) ? want : (tabs.find((t) => t[0] === TABSEL[key]) ? TABSEL[key] : tabs[0][0]);
    const draw = async () => {
      c.innerHTML = (hint ? `<p class="hint">${esc(hint)}</p>` : "") +
        (tabs.length > 1 ? `<div class="tabbar">${tabs.map(([k, l]) => `<button class="tabbtn ${k === cur ? "on" : ""}" data-t="${k}">${esc(l)}</button>`).join("")}</div>` : "") + `<div id="tabbody"></div>`;
      $$(".tabbtn", c).forEach((b) => b.onclick = () => { cur = b.dataset.t; TABSEL[key] = cur; draw(); });
      const fn = (PAGES[me.role] || {})[tabs.find((t) => t[0] === cur)[2] || cur];
      const body = $("#tabbody", c);
      try { await fn(body, arg); } catch (e) { if (e.status === 401) return fail(e); body.innerHTML = `<div class="card">${esc(e.message)}</div>`; }
    };
    await draw();
  };
}
const aliasMap = (role, section, tabsByOld) => { ALIAS[role] = ALIAS[role] || {}; Object.entries(tabsByOld).forEach(([old, tab]) => { ALIAS[role][old] = [section, tab]; }); };

// ---- Delivery Partner: 6 sections
NAV.collector = [["dashboard", "Home"], ["orders", "Village Orders"], ["group", "Group Buying"], ["quotations", "Quotations"], ["pay", "Payments"], ["deliveries", "Deliveries"]];
PAGES.collector.orders = tabbed("All orders placed by the households of your village.", [["custorders", "Orders"], ["households", "Households"]]);
PAGES.collector.group = tabbed("Orders of the village are collected in one basket. Close the basket when everyone has ordered.", [["basket", "Basket"]]);
PAGES.collector.quotations = tabbed("Sellers send prices for your basket. Compare them, then approve one.", [["approval", "Compare and approve"]]);
PAGES.collector.pay = tabbed("Record cash after you deliver. UPI is confirmed by the system, not by hand.", [["payments", "Collect payments"], ["finance", "Money summary"]]);
aliasMap("collector", "orders", { custorders: "custorders", households: "households", village: "custorders" });
aliasMap("collector", "group", { basket: "basket" });
aliasMap("collector", "quotations", { comparison: "approval", approval: "approval" });
aliasMap("collector", "pay", { payments: "payments", finance: "finance" });
aliasMap("collector", "deliveries", { delivery: "deliveries" });

// ---- Seller: 5 sections
NAV.distributor = [["dashboard", "Home"], ["inventory", "Inventory"], ["quotations", "Quotations"], ["orders", "Orders"], ["earnings", "Earnings"]];
PAGES.distributor.inventory = tabbed("What you sell, at what price, and whether it is in stock.", [["products", "My products"], ["prices", "Prices"], ["stock", "Stock"]]);
PAGES.distributor.quotations = tabbed("Villages ask for prices. Send your quote and see the answer.", [["requests", "Requests"], ["quotes", "My quotes"]]);
PAGES.distributor.orders = tabbed("New orders from villages, and the orders you won. Send prices for new ones; pack and confirm the ones you won.", [["custorders", "Orders"]]);
PAGES.distributor.earnings = tabbed("Money you have earned from delivered orders.", [["finance", "Earnings"]]);
aliasMap("distributor", "inventory", { products: "products", prices: "prices", stock: "stock" });
aliasMap("distributor", "quotations", { requests: "requests", quotes: "quotes" });
aliasMap("distributor", "orders", { custorders: "custorders", history: "custorders", tracking: "custorders" });
aliasMap("distributor", "earnings", { finance: "finance" });

// ---- Admin: 7 sections
NAV.admin = [["overview", "Overview"], ["users", "Users"], ["villages", "Villages"], ["catalogue", "Grocery Catalogue"], ["ordersgb", "Orders & Group Buying"], ["money", "Finance"], ["reportslogs", "Reports & Logs"]];
PAGES.admin.users = tabbed("Delivery Partners and sellers who can log in.", [["collectors", "Delivery Partners"], ["distributors", "Sellers"]]);
PAGES.admin.ordersgb = tabbed("Every order, village basket and seller quote.", [["custorders", "Customer orders"], ["baskets", "Village baskets"], ["quotes", "Quotes"]]);
PAGES.admin.money = tabbed("Sales, payments received and what each party earned.", [["finance", "Finance"], ["payments", "Payments"]]);
PAGES.admin.reportslogs = tabbed("Reports and a record of who did what.", [["reports", "Reports"], ["logs", "Activity log"]]);
aliasMap("admin", "users", { collectors: "collectors", distributors: "distributors" });
aliasMap("admin", "ordersgb", { orders: "custorders", custorders: "custorders", baskets: "baskets", quotes: "quotes", tracking: "custorders" });
aliasMap("admin", "money", { finance: "finance", payments: "payments" });
aliasMap("admin", "reportslogs", { reports: "reports", logs: "logs" });

// ---- profile and settings now live in the profile button (top right)
PAGES.admin.me = PAGES.collector.me = async (c) => {
  c.innerHTML = settingsCard(); wireSettings(c);
};
PAGES.distributor.me = async (c) => {
  const box = document.createElement("div"), box2 = document.createElement("div");
  c.innerHTML = ""; c.append(box, box2);
  await PAGES.distributor.profile(box); box2.innerHTML = '<div class="spacer"></div>' + settingsCard(); wireSettings(box2);
};
render();
})();
})();
