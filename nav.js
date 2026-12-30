// Site menu for phones. Included right after <nav class="sections">, so there is no flash of the wide tabs.
// On wide screens the tabs are left as they are; on phones they fold into one button with a grouped list.
(() => {
  const nav = document.querySelector("nav.sections");
  if (!nav) return;
  const evolution = document.createElement("a"); evolution.href = "evolution.html"; evolution.textContent = "Political Evolution"; nav.insertBefore(evolution, nav.children[2]);
  if (location.pathname.endsWith("/evolution.html")) {
    evolution.classList.add("on");
    evolution.setAttribute("aria-current", "page");
  }
  const GROUPS = [["Elections", ["2024 Election", "Past Elections", "Senate & House", "Primaries"]], ["Make and play", ["Play", "Make Your Own", "Swingometer"]],
    ["Presidents", ["Presidents", "Connections", "Ideological Spectrum"]], ["Power and trends", ["Congress, Court", "Winners & Losers", "American Shifts", "Political Evolution"]]];
  const css = document.createElement("style");
  css.textContent = `.navbtn,.sections .navgrp{display:none}
@media(max-width:700px){
.navbtn{display:flex;justify-content:space-between;align-items:center;width:100%;margin:0 0 12px;padding:11px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);color:var(--ink);font:600 15px/1.2 inherit;font-family:inherit;cursor:pointer}
.navbtn span{font-weight:400;color:var(--muted);font-size:13px}
nav.sections.fold{display:none}
nav.sections.fold.open{display:grid;grid-template-columns:1fr 1fr;gap:0 10px;margin:-6px 0 14px;padding:6px 10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:visible}
nav.sections.fold .navgrp{display:block;grid-column:1/-1;margin:10px 4px 2px;font-size:12px;color:var(--muted)}
nav.sections.fold a{padding:10px 8px;margin:0;border:0;border-radius:7px;white-space:normal;color:var(--ink)}
nav.sections.fold a.on{background:var(--ink);color:#fff}}`;
  document.head.append(css);
  const links = [...nav.querySelectorAll("a")];
  GROUPS.forEach(([title, names], g) => {
    const h = document.createElement("span"); h.className = "navgrp"; h.textContent = title; h.style.order = g * 10; nav.append(h);
    names.forEach((n, i) => { const a = links.find(a => a.textContent.startsWith(n)); if (a) a.dataset.order = g * 10 + i + 1; });
  });
  const phone = matchMedia("(max-width:700px)");
  // the grouped order applies on phones only
  const order = () => links.forEach(a => a.style.order = phone.matches ? a.dataset.order || 99 : "");
  phone.addEventListener("change", order); order();
  const b = document.createElement("button"); b.type = "button"; b.className = "navbtn"; b.setAttribute("aria-expanded", "false");
  nav.id = nav.id || "sections"; b.setAttribute("aria-controls", nav.id);
  const open = on => { nav.classList.toggle("open", on); b.setAttribute("aria-expanded", on); label(); };
  const label = () => { const on = nav.querySelector("a.on"); b.replaceChildren(on ? on.textContent : "Menu", Object.assign(document.createElement("span"), {textContent: nav.classList.contains("open") ? "Close ▴" : "All pages ▾"})); };
  nav.classList.add("fold"); nav.before(b); label();
  b.onclick = () => open(!nav.classList.contains("open"));
  nav.addEventListener("click", e => { if (e.target.closest("a")) open(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && nav.classList.contains("open")) { open(false); b.focus(); } });
  new MutationObserver(label).observe(nav, {subtree: true, attributes: true, attributeFilter: ["class"]});   // the home page switches tabs itself
})();
