/* Shared helpers: API calls, theme, toast, escaping, logo. No framework, no build step. */
const PK = (() => {
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  async function api(method, path, body, opts = {}) {
    const init = { method, headers: {}, credentials: "same-origin" };
    if (opts.raw) { init.body = opts.raw; init.headers["Content-Type"] = opts.type || "application/octet-stream"; }
    else if (body !== undefined) { init.body = JSON.stringify(body); init.headers["Content-Type"] = "application/json"; }
    let res;
    try { res = await fetch(path, init); } catch (e) { throw new Error("Cannot reach the server. Is it running?"); }
    if (res.status === 204) return null;
    const ct = res.headers.get("Content-Type") || "";
    const data = ct.includes("json") ? await res.json() : await res.blob();
    if (!res.ok) { const err = new Error((data && data.error) || `Error ${res.status}`); err.status = res.status; throw err; }
    return data;
  }
  const get = (p) => api("GET", p), post = (p, b) => api("POST", p, b || {}), put = (p, b) => api("PUT", p, b), del = (p) => api("DELETE", p);

  function toast(msg, isError) {
    let wrap = document.querySelector(".toast-wrap");
    if (!wrap) { wrap = document.createElement("div"); wrap.className = "toast-wrap"; document.body.appendChild(wrap); }
    const t = document.createElement("div"); t.className = "toast" + (isError ? " error" : ""); t.textContent = msg; wrap.appendChild(t);
    setTimeout(() => t.remove(), isError ? 5000 : 2800);
  }
  function theme() { try { return localStorage.getItem("pk_theme"); } catch (e) { return null; } }
  function applyTheme(t) {
    t = t || theme() || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    document.documentElement.dataset.theme = t;
  }
  function toggleTheme() {
    const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("pk_theme", t); } catch (e) {}
    applyTheme(t);
  }
  const ICON = {
    sun: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    mic: '<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>',
    send: '<svg viewBox="0 0 24 24"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/></svg>',
    back: '<svg viewBox="0 0 24 24"><path d="M15 18l-6-6 6-6"/></svg>',
    search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    speaker: '<svg viewBox="0 0 24 24"><path d="M11 5 6 9H3v6h3l5 4zM15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>',
    stop: '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
    user: '<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>',
    chat: '<svg viewBox="0 0 24 24"><path d="M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-6A8 8 0 1 1 21 12z"/></svg>',
    basket: '<svg viewBox="0 0 24 24"><path d="M3 9h18l-2 11H5zM8 9l4-6 4 6"/></svg>',
    menu: '<svg viewBox="0 0 24 24"><path d="M3 6h18M3 12h18M3 18h18"/></svg>',
    logo: '<svg viewBox="0 0 24 24"><path d="M3 9h18l-2 11H5zM8 9l4-6 4 6"/></svg>',
    out: '<svg viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/></svg>',
  };
  const logo = () => `<span class="logo"><span class="logo-mark"><img src="/img/logo-mark.png" alt=""></span>PunarKoota</span>`;
  const logoFull = (w = 220) => `<img src="/img/logo-full.png" alt="PunarKoota - One Village, Shared Pocket" style="width:${w}px;max-width:100%;height:auto;display:block;margin:0 auto">`;
  const fmtTime = (ts) => { const d = new Date((ts || 0) * 1000); return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); };
  const fmtDate = (ts) => ts ? new Date(ts * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "-";
  const rs = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  applyTheme();
  return { esc, api, get, post, put, del, toast, applyTheme, toggleTheme, ICON, logo, logoFull, fmtTime, fmtDate, rs };
})();
