// The daily election map challenge. Every question is drawn from the site's own results.
(async () => {
const tab = document.querySelector(".sections .on"); tab.parentNode.scrollLeft = tab.offsetLeft - 40;
const $ = s => document.querySelector(s), G = $("#game"), W = 975, H = 610, NEUT = "#e9e4da";
const MODES = [["daily", "Daily challenge"], ["margin", "Guess the margin"], ["duel", "Redder county"], ["state", "Mystery state"], ["year", "Mystery year"]];
const FIRST = Date.UTC(2026, 11, 24);              // challenge no. 1
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const fmt = d3.format(",");

let RES, GEO;
try { [RES, GEO] = await Promise.all([d3.json("data/results.json"), d3.json("data/geo.json")]); }
catch (e) { G.textContent = "The maps didn't load. Check your connection and reload the page."; return; }
const proj = d3.geoAlbersUsa().scale(1300).translate([487.5, 305]);
const states = topojson.feature(GEO, GEO.objects.states).features, counties = topojson.feature(GEO, GEO.objects.counties).features;
const stOf = Object.fromEntries(states.map(f => [f.id, f])), ctOf = Object.fromEntries(counties.map(f => [f.id, f]));
const mg = r => (r.R - r.D) / r.T * 100;
const show = m => Math.abs(m) < .05 ? "a tie" : `<span class="${m > 0 ? "R" : "D"}">${m > 0 ? "Trump" : "Harris"} +${Math.abs(m).toFixed(1)}</span>`;
const color = m => d3.interpolateLab(NEUT, m > 0 ? "#b3201c" : "#174f97")(.12 + .88 * Math.min(1, Math.abs(m) / 70));
// counties with enough voters to be guessable; Alaska reports by house district, so it is out
const POOL = Object.keys(RES.counties).filter(k => k.slice(0, 2) !== "02" && RES.counties[k].T >= 20000 && ctOf[k]).sort();
const SPOOL = Object.keys(RES.states).filter(k => k !== "02" && k !== "11" && stOf[k]).sort();
const CEN = Object.fromEntries(SPOOL.map(k => [k, d3.geoCentroid(stOf[k])]));
const YEARS = d3.range(1796, 2025, 4);
const cName = k => k === "11001" ? "Washington, D.C." : `${RES.counties[k].n}, ${RES.states[k.slice(0, 2)].n}`;

/* ---------- questions ---------- */
function rng(a) { return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const pick = (r, a) => a[Math.floor(r() * a.length)];
function shuffle(r, a) { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
const MAKE = {
  margin: r => ({t: "margin", k: pick(r, POOL)}),
  duel(r) {
    for (;;) {
      const a = pick(r, POOL), b = pick(r, POOL), gap = Math.abs(mg(RES.counties[a]) - mg(RES.counties[b]));
      if (a.slice(0, 2) !== b.slice(0, 2) && gap >= 6 && gap <= 35) return {t: "duel", o: [a, b]};
    }
  },
  state(r) {
    const k = pick(r, SPOOL), c = CEN[k];
    const near = SPOOL.filter(x => x !== k).sort((a, b) => d3.geoDistance(c, CEN[a]) - d3.geoDistance(c, CEN[b])).slice(0, 7);
    return {t: "state", k, o: shuffle(r, [k, ...shuffle(r, near).slice(0, 3)])};
  },
  year(r) {
    const y = pick(r, YEARS), near = YEARS.filter(x => x !== y && Math.abs(x - y) <= 24);
    return {t: "year", k: y, o: [y, ...shuffle(r, near).slice(0, 3)].sort((a, b) => a - b)};
  }
};
function today() { const d = new Date(); return Math.max(1, Math.round((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - FIRST) / 864e5) + 1); }
function dailySet(no) { const r = rng(no * 7919 + 1788); return ["margin", "duel", "state", "year", "margin"].map(t => MAKE[t](r)); }

/* ---------- saved scores ---------- */
const KEY = "politics-play";
let SAVE = {}; try { SAVE = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}
SAVE.days = SAVE.days || {}; SAVE.best = SAVE.best || {};
const store = () => { try { localStorage.setItem(KEY, JSON.stringify(SAVE)); } catch (e) {} };
function streak(no) { const done = n => (SAVE.days[n] || []).length === 5; let n = done(no) ? no : no - 1, s = 0; while (done(n)) { s++; n--; } return s; }

/* ---------- maps ---------- */
function svg(w = W, h = H, label = "Map") { return d3.create("svg").attr("class", "map").attr("viewBox", `0 0 ${w} ${h}`).attr("role", "img").attr("aria-label", label); }
function usMap(marks) {   // the country, with the counties in question marked
  const s = svg(W, H, "Map of the United States with the counties marked"), p = d3.geoPath(proj);
  s.append("g").selectAll("path").data(states).join("path").attr("d", p).attr("fill", "#ebe8e1").attr("stroke", "#fff");
  marks.forEach(([k, tag, fill]) => {
    s.append("path").attr("d", p(ctOf[k])).attr("fill", fill || "#1d1f24").attr("stroke", "#1d1f24").attr("stroke-width", 1);
    const c = p.centroid(ctOf[k]); if (isNaN(c[0])) return;
    s.append("circle").attr("cx", c[0]).attr("cy", c[1]).attr("r", 20).attr("fill", "none").attr("stroke", "#1d1f24").attr("stroke-width", 2.5);
    if (tag) s.append("text").attr("x", c[0]).attr("y", c[1] - 27).attr("text-anchor", "middle").attr("font-size", 24).attr("font-weight", 800).attr("stroke", "#fff").attr("stroke-width", 5).attr("paint-order", "stroke").text(tag);
  });
  return s.node();
}
function stateMap(st, only, label) {   // one state's counties in 2024 colors; only: draw that county alone, uncolored
  const f = stOf[st], c = d3.geoCentroid(f), h = 430, pr = d3.geoTransverseMercator().rotate([-c[0], -c[1]]).fitExtent([[12, 12], [W - 12, h - 12]], f), p = d3.geoPath(pr), s = svg(W, h, label);
  s.append("g").selectAll("path").data(counties.filter(x => x.id.slice(0, 2) === st)).join("path").attr("d", p)
    .attr("fill", x => only ? (x.id === only ? "#1d1f24" : "#ebe8e1") : RES.counties[x.id] ? color(mg(RES.counties[x.id])) : "#ddd").attr("stroke", "#fff").attr("stroke-width", .8);
  s.append("path").attr("d", p(f)).attr("fill", "none").attr("stroke", "#1d1f24").attr("stroke-width", 1.2);
  return s.node();
}
const YR = {};
function loadYear(y) { return YR[y] = YR[y] || d3.json(`data/studio/${y}.json`).catch(e => { delete YR[y]; throw e; }); }
function rewind(f) {   // d3 wants exterior rings clockwise
  const g = f.geometry; if (!g) return f;
  (g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : []).forEach(poly => { if (d3.geoArea({type: "Polygon", coordinates: [poly[0]]}) > 2 * Math.PI) poly.forEach(r => r.reverse()); });
  return f;
}
async function yearMap(y) {
  const d = await loadYear(y), by = Object.fromEntries(d.st.map(r => [r[0], r])), s = svg(W, H, "Electoral map of a mystery year"), p = d3.geoPath(proj);
  s.append("g").selectAll("path").data(topojson.feature(d.topo, d.topo.objects.s).features.map(rewind)).join("path").attr("d", p)
    .attr("fill", f => { const r = by[f.properties.n]; return r && r[6] && r[5] >= 0 ? d.c[r[5]].col : "#e4e0d7"; }).attr("stroke", "#fff").attr("stroke-width", 1);
  return s.node();
}

/* ---------- the game ---------- */
let mode = "daily", no = today(), set = [], log = [], at = 0, run = 0, turn = 0;
const grade = p => p >= 80 ? "g" : p >= 40 ? "y" : "r", SQ = {g: "🟩", y: "🟨", r: "⬜"};
const btn = (html, cls = "") => { const b = document.createElement("button"); b.type = "button"; b.className = cls; b.innerHTML = html; return b; };
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; e.innerHTML = html || ""; return e; };

function start(m) {
  mode = m; run = 0; no = today();
  $("#modes").replaceChildren(...MODES.map(([k, n]) => { const b = btn(n, k === mode ? "on" : ""); b.setAttribute("aria-pressed", k === mode); b.onclick = () => { history.replaceState(null, "", k === "daily" ? "#" : "#" + k); start(k); }; return b; }));
  if (mode === "daily") { set = dailySet(no); log = (SAVE.days[no] || []).slice(); at = log.length; at >= 5 ? finish() : ask(set[at]); }
  else ask(MAKE[mode](Math.random));
}
function head() {
  const b = el("div", "bar");
  if (mode === "daily") b.innerHTML = `<span>Challenge #${no} · ${at + 1} of 5</span><span class="dots">${d3.range(5).map(i => `<i class="${i < log.length ? grade(log[i]) : i === at ? "now" : ""}"></i>`).join("")}</span>`;
  else b.innerHTML = `<span>Practice</span><span>${mode === "margin" ? `Best: ${SAVE.best.margin || 0} points` : `Streak ${run} · best ${SAVE.best[mode] || 0}`}</span>`;
  return b;
}
async function ask(q) {
  const mine = ++turn, box = el("div");
  const add = (...n) => box.append(...n.filter(Boolean)), put = () => { if (mine === turn) G.replaceChildren(box); };
  add(head());
  const done = (pts, html, link) => {
    const said = el("div", "said", `<b class="pts">${pts} points</b>${html}${link ? ` <a href="${link[0]}" target="_blank" rel="noopener">${link[1]}</a>` : ""}`);
    box.append(said);
    if (mode === "daily") { log.push(pts); SAVE.days[no] = log.slice(); }
    else if (mode === "margin") SAVE.best.margin = Math.max(SAVE.best.margin || 0, pts);
    else { run = pts ? run + 1 : 0; SAVE.best[mode] = Math.max(SAVE.best[mode] || 0, run); }
    store(); box.firstChild.replaceWith(head());
    const n = btn(mode === "daily" && log.length === 5 ? "See your score" : "Next", "go");
    n.onclick = () => { if (mode !== "daily") return ask(MAKE[mode](Math.random)); at++; at >= 5 ? finish() : ask(set[at]); };
    box.append(n); n.focus({preventScroll: true}); n.scrollIntoView({block: "nearest", behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth"});
  };
  const options = (list, right, label, after) => {
    const o = el("div", "opts"), bs = list.map(k => { const b = btn(label(k)); b.onclick = () => {
      bs.forEach((x, i) => { x.disabled = true; if (list[i] === right) x.classList.add("right"); else if (x === b) x.classList.add("wrong"); });
      after(k === right, bs);
    }; return b; });
    o.append(...bs); return o;
  };

  if (q.t === "margin") {
    const r = RES.counties[q.k], m = mg(r), st = q.k.slice(0, 2);
    add(el("h2", "", `How did ${esc(cName(q.k))} vote in 2024?`), el("p", "hint", `${fmt(r.T)} votes were cast here. Slide to your guess at the margin.`));
    let map = usMap([[q.k]]); add(map);
    const g = el("div", "guess", "Even"), s = document.createElement("input"), ends = el("div", "ends", "<span>Harris +90</span><span>Even</span><span>Trump +90</span>");
    s.type = "range"; s.min = -90; s.max = 90; s.step = 1; s.value = 0; s.setAttribute("aria-label", "Your guess at the margin");
    const word = () => { const v = +s.value; g.innerHTML = v ? `<span class="${v > 0 ? "R" : "D"}">${v > 0 ? "Trump" : "Harris"} +${Math.abs(v)}</span>` : "Even"; s.setAttribute("aria-valuetext", g.textContent); };
    s.oninput = word; word();
    const ok = btn("Lock it in", "go");
    ok.onclick = () => {
      const off = Math.abs(+s.value - m), pts = Math.max(0, Math.round(100 - 2.5 * Math.max(0, off - 1)));
      s.disabled = true; ok.remove();
      const now = st === "11" ? usMap([[q.k, "", color(m)]]) : stateMap(st, null, "2024 results by county"); map.replaceWith(now);
      if (st !== "11") { const p = d3.select(now).selectAll("g path").filter(f => f.id === q.k); p.raise().attr("stroke", "#1d1f24").attr("stroke-width", 3.5); }
      done(pts, `It was <b>${show(m)}</b>. You were ${off.toFixed(1)} points off${off < 3 ? ". Superb!" : "."}`, ["./#/county/" + q.k, "See the county"]);
    };
    add(g, s, ends, ok);
  } else if (q.t === "duel") {
    const [a, b] = q.o, ma = mg(RES.counties[a]), mb = mg(RES.counties[b]), right = ma > mb ? a : b;
    add(el("h2", "", "Which county voted more for Trump in 2024?"), el("p", "hint", "Compare the margins, not the number of votes."));
    let map = usMap([[a, "A"], [b, "B"]]); add(map);
    add(options(q.o, right, k => `${k === a ? "A" : "B"} · ${esc(cName(k))}<small>${fmt(RES.counties[k].T)} votes</small>`, (hit, bs) => {
      map.replaceWith(usMap([[a, "A", color(ma)], [b, "B", color(mb)]]));
      bs.forEach((x, i) => x.querySelector("small").innerHTML = show([ma, mb][i]));
      done(hit ? 100 : 0, `${hit ? "Right." : "Not this time."} ${esc(cName(right))} was ${Math.abs(ma - mb).toFixed(1)} points redder.`);
    }));
  } else if (q.t === "state") {
    add(el("h2", "", "Which state is this?"), el("p", "hint", "Its counties, colored by how they voted in 2024. Not drawn to the same scale as other states."), stateMap(q.k, null, "Counties of a mystery state"));
    add(options(q.o, q.k, k => esc(RES.states[k].n), hit => done(hit ? 100 : 0, `${hit ? "Right." : "Not this time."} It's <b>${esc(RES.states[q.k].n)}</b>, ${show(mg(RES.states[q.k]))} in 2024.`, ["./#/state/" + RES.states[q.k].po, "See the state"])));
  } else {
    let map, d;
    try { d = await loadYear(q.k); map = await yearMap(q.k); }
    catch (e) { add(el("p", "", "That map didn't load.")); const again = btn("Try again", "go"); again.onclick = () => ask(q); add(again); return put(); }
    const won = d.c.filter(c => c.evr > 0).sort((a, b) => b.evr - a.evr);
    add(el("h2", "", "Which election is this?"), el("p", "hint", `Electoral votes: ${won.map(c => `<b style="color:${c.col}">${c.evr}</b>`).join(" · ")}`), map);
    add(options(q.o, q.k, String, hit => done(hit ? 100 : 0, `${hit ? "Right." : "Not this time."} It's <b>${q.k}</b>: ${won.slice(0, 4).map(c => `${esc(c.n)} ${c.evr}`).join(", ")}.`, [q.k === 2024 ? "./#/" : "./#/history/" + q.k, "See the county map"])));
  }
  put();
}
function finish() {
  turn++;
  const sum = d3.sum(log), sq = log.map(p => SQ[grade(p)]).join(""), names = {margin: q => cName(q.k), duel: () => "Redder county", state: q => RES.states[q.k].n, year: q => q.k};
  const past = Object.values(SAVE.days).filter(d => d.length === 5);
  const word = sum >= 450 ? "Landslide!" : sum >= 350 ? "A solid win" : sum >= 250 ? "Too close to call" : sum >= 150 ? "Headed for a recount" : "Time to concede";
  const box = el("div", "final", `<div class="hint">Challenge #${no}</div><h2>${word}</h2><div class="big">${sum}<span class="hint" style="letter-spacing:0"> / 500</span></div><div class="sq" aria-hidden="true">${sq}</div>
    <div class="stats"><div><b>${streak(no)}</b><span>day streak</span></div><div><b>${past.length}</b><span>played</span></div><div><b>${d3.max(past, d => d3.sum(d))}</b><span>best score</span></div></div>
    <ul class="recap">${set.map((q, i) => `<li><span>${esc(names[q.t](q))}</span><b>${log[i]}</b></li>`).join("")}</ul>`);
  const row = el("div", "btns"), share = btn("Share your score", "go"), more = btn("Keep practicing", "go alt");
  share.onclick = async () => {
    const text = `Election map challenge #${no}: ${sum}/500\n${sq}\n${location.origin}${location.pathname}`;
    try { if (navigator.share && matchMedia("(pointer:coarse)").matches) await navigator.share({text}); else { await navigator.clipboard.writeText(text); share.textContent = "Copied. Paste it anywhere"; } }
    catch (e) { if (e.name !== "AbortError") share.textContent = "Copying is blocked in this browser"; }
  };
  more.onclick = () => $("#modes").children[1].click();
  row.append(share, more); box.append(row, el("p", "hint", "A new challenge starts at midnight.")); box.lastChild.style.marginTop = "12px";
  G.replaceChildren(box);
}
window.addEventListener("hashchange", () => { const h = location.hash.slice(1); start(MODES.some(m => m[0] === h) ? h : "daily"); });
document.addEventListener("visibilitychange", () => { if (!document.hidden && mode === "daily" && today() !== no) start("daily"); });
const h = location.hash.slice(1); start(MODES.some(m => m[0] === h) ? h : "daily");
window.PLAY = {MAKE, dailySet, rng, mg, RES, loadYear, stOf};   // for tests
})();
