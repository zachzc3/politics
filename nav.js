// Site menu, on every page. Included right after <nav class="sections">, so there is no flash of the plain list of links.
// It sorts the page's links into groups: drop-down menus on wide screens, one button with the grouped list on phones.
// To add a page, add its link to each page's <nav class="sections"> and its name to a group here.
(() => {
  const nav = document.querySelector("nav.sections");
  if (!nav) return;
  const link = (href, text) => Object.assign(document.createElement("a"), {href, textContent: text});
  const page = location.pathname.split("/").pop();
  const home = link("./", "Home"), evolution = link("evolution.html", "Political Evolution");
  for (const [a, on] of [[home, page === "" || page === "index.html"], [evolution, page === "evolution.html"]]) if (on) { a.classList.add("on"); a.setAttribute("aria-current", "page"); }
  nav.append(evolution);
  const header = nav.closest("header") || nav.parentElement;
  if (header && !header.querySelector(".top-util")) {
    const util = document.createElement("div");
    util.className = "top-util";
    let allProj = header.querySelector('a[href="https://zachzc3.github.io/"]');
    if (allProj) { allProj.removeAttribute("style"); allProj.classList.add("all-proj"); }
    else { allProj = Object.assign(document.createElement("a"), {href: "https://zachzc3.github.io/", textContent: "← All projects", className: "all-proj"}); }
    util.append(allProj);
    let daily = header.querySelector("a.daily");
    if (!daily && page !== "play.html") daily = Object.assign(document.createElement("a"), {href: "play.html", textContent: "Play today’s map challenge", className: "daily"});
    if (daily) util.append(daily);
    nav.before(util);
  }
  const GROUPS = [["Elections", ["Senate & House", "2024 Election", "Past Elections", "Primaries"]],
    ["Trends and power", ["Political Evolution", "American Shifts", "Congress, Court", "Winners & Losers"]],
    ["Presidents", ["Presidents", "Connections", "Ideological Spectrum"]], ["Make and play", ["Play", "Make Your Own", "Swingometer"]]];
  const css = document.createElement("style");
  css.textContent = `.top-util{display:flex;align-items:center;justify-content:space-between;gap:8px 14px;flex-wrap:wrap;margin:0 0 8px}
.top-util .all-proj{display:inline-flex;align-items:center;padding:4px 0;font-size:13.5px;color:var(--muted);text-decoration:none;white-space:nowrap}
.top-util .all-proj:hover{color:var(--ink)}
.top-util .daily{float:none!important;margin:0!important;padding:5px 13px;border-radius:99px;background:var(--ink);color:var(--bg);font-size:13px;font-weight:600;text-decoration:none;white-space:nowrap}
.top-util .daily:hover{opacity:.85}
.navrow,.navbtn{display:none}
nav.sections .navg{position:relative}
nav.sections .navt{display:block;padding:7px 14px;border:0;border-bottom:3px solid transparent;margin-bottom:-1px;background:none;color:var(--muted);font-family:inherit;font-size:14px;font-weight:600;line-height:1.45;cursor:pointer}
nav.sections .navt::after{content:" ▾";font-size:11px}
nav.sections .navt:hover,nav.sections .navg.on .navt{color:var(--ink)}
nav.sections .navg.on .navt{border-bottom-color:var(--ink)}
@media(min-width:701px){
nav.sections.fold{overflow:visible}
nav.sections .navm{display:none;position:absolute;z-index:60;left:0;top:100%;min-width:225px;padding:6px;border:1px solid var(--line);border-radius:10px;background:var(--panel);box-shadow:0 8px 24px rgba(0,0,0,.14)}
nav.sections .navg.open .navm{display:block}
nav.sections .navm a{display:block;padding:8px 10px;margin:0;border:0;border-radius:7px;white-space:nowrap;color:var(--ink)}
nav.sections .navm a:hover,html nav.sections .navm a.on{background:var(--soft);color:var(--ink)}
html nav.sections.fold>a.on{background:none;color:var(--ink)}}
@media(max-width:700px){
.navrow{display:flex;align-items:stretch;gap:8px;margin:0 0 12px}
.navbtn{display:flex;flex:1 1 auto;min-width:0;justify-content:space-between;align-items:center;margin:0;padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);color:var(--ink);font:600 15px/1.2 inherit;font-family:inherit;cursor:pointer}
.navbtn span{font-weight:400;color:var(--muted);font-size:13px;white-space:nowrap}
nav.sections.fold{display:none}
nav.sections.fold.open{display:grid;grid-template-columns:1fr 1fr;gap:0 10px;margin:-6px 0 14px;padding:6px 10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:visible}
nav.sections .navg,nav.sections .navm{display:contents}
nav.sections .navt{grid-column:1/-1;margin:10px 4px 2px;padding:0;border:0;font-weight:400;font-size:12px;text-align:left;pointer-events:none}
nav.sections .navt::after,nav.sections .navg.on .navt::after{content:none}
nav.sections.fold a{padding:10px 8px;margin:0;border:0;border-radius:7px;white-space:normal;color:var(--ink)}
nav.sections.fold a.on{background:var(--ink);color:#fff}}
@media(max-width:440px){.top-util{gap:8px}.top-util .all-proj{font-size:13px}.top-util .daily{font-size:12px;padding:5px 10px}}`;
  document.head.append(css);
  const links = [...nav.querySelectorAll("a")], phone = matchMedia("(max-width:700px)");
  const groups = GROUPS.map(([title, names], i) => {
    const g = document.createElement("div"), t = document.createElement("button"), m = document.createElement("div");
    g.className = "navg"; t.className = "navt"; m.className = "navm"; m.id = "navm" + i;
    t.type = "button"; t.textContent = title; t.setAttribute("aria-expanded", "false"); t.setAttribute("aria-controls", m.id);
    names.forEach(n => { const a = links.find(a => a.textContent.startsWith(n)); if (a) m.append(a); });
    g.append(t, m); nav.append(g);
    t.onclick = () => show(g.classList.contains("open") ? null : g);
    return g;
  });
  nav.prepend(home);
  const show = g => groups.forEach(o => { o.classList.toggle("open", o === g); o.firstChild.setAttribute("aria-expanded", o === g); });
  const tabs = () => groups.forEach(g => { g.firstChild.tabIndex = phone.matches ? -1 : 0; });   // plain headings on phones
  phone.addEventListener("change", () => { show(null); tabs(); }); tabs();
  const row = document.createElement("div"); row.className = "navrow";
  const b = document.createElement("button"); b.type = "button"; b.className = "navbtn"; b.setAttribute("aria-expanded", "false");
  nav.id = nav.id || "sections"; b.setAttribute("aria-controls", nav.id);
  const open = on => { nav.classList.toggle("open", on); b.setAttribute("aria-expanded", on); label(); };
  const label = () => {
    const on = nav.querySelector("a.on");
    b.replaceChildren(on ? on.textContent : "Menu", Object.assign(document.createElement("span"), {textContent: nav.classList.contains("open") ? "Close ▴" : "All pages ▾"}));
    groups.forEach(g => { const has = !!g.querySelector("a.on"); if (g.classList.contains("on") !== has) g.classList.toggle("on", has); });
  };
  row.append(b);
  nav.classList.add("fold"); nav.before(row); label();
  b.onclick = () => open(!nav.classList.contains("open"));
  nav.addEventListener("click", e => { if (e.target.closest("a")) { open(false); show(null); } });
  document.addEventListener("click", e => { if (!e.target.closest(".navg")) show(null); });
  nav.addEventListener("focusout", e => { if (e.relatedTarget && !e.relatedTarget.closest(".navg.open")) show(null); });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    const g = groups.find(g => g.classList.contains("open"));
    if (g) { show(null); g.firstChild.focus(); }
    if (nav.classList.contains("open")) { open(false); b.focus(); }
  });
  new MutationObserver(label).observe(nav, {subtree: true, attributes: true, attributeFilter: ["class"]});   // the map page switches tabs itself
})();
