/* Shared light/dark mode toggle for zachzc3.github.io/politics */
(function () {
  const KEY = "politics_theme";
  const saved = (() => { try { return localStorage.getItem(KEY); } catch (_) { return null; } })();
  const initial = saved === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = initial;

  const css = `
[data-theme="dark"]{
  color-scheme:dark;
  --bg:#121418;
  --panel:#1a1d24;
  --ink:#e8eaef;
  --muted:#9aa1af;
  --line:#2d323e;
  --soft:#232833;
  --dem:#5a95db;
  --rep:#e3615c;
  --ind:#a276d4;
}
[data-theme="dark"] body{background:var(--bg);color:var(--ink)}
[data-theme="dark"] .panel,[data-theme="dark"] .card,[data-theme="dark"] .tip,[data-theme="dark"] #tip,
[data-theme="dark"] .cty-box,[data-theme="dark"] .kpi,[data-theme="dark"] .cty-pin,
[data-theme="dark"] select,[data-theme="dark"] input[type="text"],[data-theme="dark"] input[type="search"],
[data-theme="dark"] .zb button,[data-theme="dark"] .back,[data-theme="dark"] .cty-btn,[data-theme="dark"] .pill,
[data-theme="dark"] .race-tabs button,[data-theme="dark"] .chips button,[data-theme="dark"] .st-box h4 button{
  background:var(--panel);color:var(--ink);border-color:var(--line)
}
[data-theme="dark"] .st-box,[data-theme="dark"] .cty-panel,[data-theme="dark"] .leg-item,
[data-theme="dark"] .quick-picks button,[data-theme="dark"] .map-btn,[data-theme="dark"] .tl-ev,
[data-theme="dark"] svg.map,[data-theme="dark"] .shapes .th svg{
  background:#20242e;border-color:var(--line);color:var(--ink)
}
[data-theme="dark"] .zoom-back{background:rgba(26,29,36,.95);color:var(--ink);border-color:var(--line)}
[data-theme="dark"] .zoom-back:hover,[data-theme="dark"] .seg button.on,[data-theme="dark"] .race-tabs button.on,
[data-theme="dark"] .quick-picks button.on,[data-theme="dark"] .chips button.on,[data-theme="dark"] .map-btn:hover{
  background:#e8eaef;color:#121418;border-color:#e8eaef
}
[data-theme="dark"] .leg-item.on,[data-theme="dark"] .pill.on{background:#2d3342;border-color:#9aa1af;color:var(--ink)}
[data-theme="dark"] .about,[data-theme="dark"] .note,[data-theme="dark"] .kpi .kd,[data-theme="dark"] .shapes .th{color:#c5cad4}
[data-theme="dark"] table.c td,[data-theme="dark"] td{border-bottom-color:#262b36}
[data-theme="dark"] tr.row:hover td,[data-theme="dark"] .cty-tbl tr.jump:hover td{background:#232833}
[data-theme="dark"] .cty-tbl tr.cur td{background:#2a3040}
[data-theme="dark"] .race-note,[data-theme="dark"] .warn-box{background:#2d2616;border-color:#574721;color:#f0d48a}
[data-theme="dark"] .flag{background:#272c38;color:#d6c289}
[data-theme="dark"] .pill.cty,[data-theme="dark"] .src-badge.votes{background:#183327;color:#7fd4a8}
[data-theme="dark"] .pill.band,[data-theme="dark"] .src-badge.band{background:#192b42;color:#8bbbf0}
[data-theme="dark"] .pill.conv{background:#362817;color:#e8ba78}
[data-theme="dark"] .pill.top2{background:#2c203d;color:#c7a4f0}
[data-theme="dark"] .tag.s{background:#1b2c44;color:#8dbcf2}
[data-theme="dark"] .tag.g{background:#2c203d;color:#c7a4f0}
[data-theme="dark"] .tag.p{background:#362c16;color:#ebd07c}
[data-theme="dark"] .ax line,[data-theme="dark"] .ax path{stroke:#333947}
[data-theme="dark"] svg#pmap path.st,[data-theme="dark"] svg#db-map path.st,[data-theme="dark"] svg.map path.st{stroke:#1a1d24}
[data-theme="dark"] svg#pmap path.st-outline,[data-theme="dark"] svg.map path.smesh{stroke:#1a1d24}
[data-theme="dark"] svg#pmap path.cty,[data-theme="dark"] svg#db-map path.cty{stroke:rgba(18,20,24,.45)}
.theme-btn{margin-left:auto;align-self:center;flex:none;border:1px solid var(--line);background:var(--panel);color:var(--muted);border-radius:999px;padding:3px 10px;font:600 12px/1.3 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;cursor:pointer;white-space:nowrap}
.theme-btn:hover{color:var(--ink);border-color:var(--ink)}
@media (max-width:700px){[data-theme="dark"] nav.sections.fold a.on{background:#e8eaef;color:#121418}}
@media (max-width:700px){.theme-btn{margin-left:0;min-height:40px;padding:6px 12px;border-radius:10px}nav.sections.fold .theme-btn{order:999;grid-column:1/-1;margin:8px 0 0;min-height:38px}}
`;
  const st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);

  function mount() {
    const nav = document.querySelector("nav.sections");
    if (!nav || document.querySelector(".theme-btn")) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "theme-btn";
    btn.setAttribute("aria-label", "Toggle dark mode");
    const paint = () => {
      const dark = document.documentElement.dataset.theme === "dark";
      btn.textContent = dark ? "☀ Light" : "☾ Dark";
      btn.title = dark ? "Switch to light mode" : "Switch to dark mode";
    };
    paint();
    btn.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem(KEY, next); } catch (_) {}
      paint();
    });
    const mq = matchMedia("(max-width:700px)");
    const place = () => {
      const row = document.querySelector(".navrow");
      if (mq.matches && row) row.appendChild(btn);
      else nav.appendChild(btn);
    };
    mq.addEventListener("change", place);
    place();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
