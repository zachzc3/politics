"use strict";
// On phones, long pages start with their sections closed: tap a heading to open one. FOLD(root, open) takes every h2.sec
// that is a direct child of root, with everything up to the next one, and leaves the first `open` of them open.
// Redrawing the page keeps what the reader opened.
const FOLD_OPEN = {};
function FOLD(root, open = 1) {
  if (!root || !matchMedia("(max-width:700px)").matches) return;
  if (!document.getElementById("foldcss")) document.head.insertAdjacentHTML("beforeend", `<style id="foldcss">
h2.sec.fold{margin:10px 0 0;padding:0}h2.sec.fold button{all:unset;box-sizing:border-box;display:flex;justify-content:space-between;align-items:center;gap:10px;width:100%;min-height:44px;padding:8px 12px;border:1px solid var(--line);border-radius:9px;background:var(--panel);color:var(--ink);cursor:pointer}
h2.sec.fold button:focus-visible{outline:2px solid var(--ink)}h2.sec.fold button::after{content:"+";color:var(--muted);font-size:20px;line-height:1}h2.sec.fold button[aria-expanded=true]::after{content:"−"}.folded{display:none!important}</style>`);
  [...root.children].filter(e => e.matches("h2.sec:not(.fold)")).forEach((h, i) => {
    const t = h.textContent, body = [];
    for (let e = h.nextElementSibling; e && !e.matches("h2.sec") && !e.querySelector("h2.sec"); e = e.nextElementSibling) body.push(e);
    const b = document.createElement("button"); b.type = "button"; b.textContent = t;
    const set = on => { b.setAttribute("aria-expanded", on); body.forEach(e => e.classList.toggle("folded", !on)); };
    b.addEventListener("click", () => set(FOLD_OPEN[t] = b.getAttribute("aria-expanded") !== "true"));
    h.classList.add("fold"); h.replaceChildren(b); set(t in FOLD_OPEN ? FOLD_OPEN[t] : i < open);
  });
}
