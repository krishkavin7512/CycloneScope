import { reduced, capturing, cursor, initReveals, magnetic, splitWords, slidingPill, tween, countTo, whenVisible } from "./fx.js";
import { bay } from "./hero.js";
import { buildMap, buildTwin, galeText, LEVEL } from "./map.js";
import { bars, columns, dumbbell, line, num, scatter, stacked } from "./charts.js";

const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const load = (n) => fetch(`data/${n}.json`).then((r) => { if (!r.ok) throw new Error(`${n}: ${r.status}`); return r.json(); });
// One dropped request on a weak connection shouldn't cost the whole page
const get = (n, tries = 3) => load(n).catch((e) => { if (tries < 2) throw e; return new Promise((r) => setTimeout(r, 600)).then(() => get(n, tries - 1)); });
const million = (v, d = 1) => (v / 1e6).toFixed(d) + " million";
const ACC = "#5fb0dd";

async function boot() {
  splitWords($("#heroTitle"), capturing ? 0 : 900);
  const n = $("#loaderN"); tween(0, 135, 1100, (v) => { n.textContent = Math.round(v); });
  const [map, arnab, history, tracks, coast] = await Promise.all(["map", "arnab", "history", "tracks", "coast"].map((n) => get(n)));
  const ctl = buildMap({ map, arnab });
  buildTwin({ map, arnab });
  people(map, arnab, ctl);
  damage();
  check(arnab);
  past(history);
  climate(history);
  seg($("#layer"), ctl.setMode);
  cursor(); initReveals(); $$("[data-magnetic]").forEach((b) => magnetic(b)); nav(); done();
  $("#yearNote").textContent = `${num(history.n_all)} storm tracks on record in the Bay of Bengal since 1842`;
  setTimeout(() => bay($("#bay"), { tracks, coast, arnab, onYear: (y) => { $("#year").textContent = y; } }), reduced ? 0 : 700);
}

function people(map, arnab, ctl) {
  const e = arnab.exposure, red = arnab.levels.red;
  $("#figs").innerHTML = `<div class="fig"><b><span data-count="${(e.gale / 1e6).toFixed(1)}" data-decimals="1">0</span>M</b><p>people lived where Arnab's winds reached gale force, on the US track data</p></div>
    <div class="fig"><b>${(red[1] / 1e6).toFixed(1)}M</b><p>people lived in the ${red[0]} districts we found under an IMD red warning</p></div>
    <div class="fig"><b>100,000</b><p>people were told to leave home in Andhra Pradesh and Odisha before it arrived, AFP reported</p></div>`;
  const rows = map.districts.filter((d) => d.w).map((d) => ({ d, n: d.n, s: d.s, l: LEVEL[d.w][0], rank: Object.keys(LEVEL).indexOf(d.w), p: d.p || 0, km: d.km ?? 9999, g: d.g && d.p ? Math.min(1, d.g / d.p) : 0 }));
  const states = [...new Set(rows.map((r) => r.s))].sort((a, b) => rows.filter((r) => r.s === b).length - rows.filter((r) => r.s === a).length);
  let state = null, key = "km", dir = 1;
  const COLS = [["n", "District"], ["s", "State"], ["rank", "Warning"], ["p", "Residents, 2020", 1], ["km", "Closest pass", 1], ["g", "In gale winds", 1]];
  const box = $("#states"), tbl = $("#dtable");
  box.innerHTML = [null, ...states].map((s, i) => `<button class="chip-btn${i ? "" : " on"}" data-i="${i}">${s ?? "All warned districts"}</button>`).join("");
  $$("button", box).forEach((b) => b.addEventListener("click", () => { state = [null, ...states][b.dataset.i]; $$("button", box).forEach((x) => x.classList.toggle("on", x === b)); draw(); }));
  const view = () => rows.filter((r) => !state || r.s === state).sort((a, b) => (typeof a[key] === "string" ? a[key].localeCompare(b[key]) : a[key] - b[key]) * dir || a.km - b.km);
  function draw() {
    const v = view();
    tbl.innerHTML = `<thead><tr>${COLS.map(([k, t, n]) => `<th scope="col" class="${n ? "num" : ""}" ${k === key ? `aria-sort="${dir > 0 ? "ascending" : "descending"}"` : ""}><button data-k="${k}">${t}</button></th>`).join("")}</tr></thead>
      <tbody>${v.map((r, i) => `<tr data-i="${i}"><td><a href="#storm">${r.n}</a></td><td>${r.s}</td><td><span class="lvl" style="--col:${LEVEL[r.d.w][1]}">${r.l}</span></td><td class="num">${num(r.p)}</td><td class="num">${r.km > 9000 ? "–" : r.km < 5 ? "Overhead" : r.km + " km"}</td><td class="num">${galeText(r.d)}</td></tr>`).join("")}</tbody>`;
    $$("th button", tbl).forEach((b) => b.addEventListener("click", () => { const k = b.dataset.k; dir = k === key ? -dir : ["p", "g"].includes(k) ? -1 : 1; key = k; draw(); }));
    $$("tbody tr", tbl).forEach((tr) => tr.addEventListener("click", (e) => { e.preventDefault(); ctl.select(v[tr.dataset.i].d, true); $("#mapbox").scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" }); }));
  }
  draw();
  $("#csv").addEventListener("click", () => {
    const q = (s) => `"${String(s).replaceAll('"', '""')}"`;
    const out = ["district,state,warning,residents_2020,closest_pass_km,share_in_gale_winds,districts_split_off_in_2022", ...view().map((r) => [q(r.n), q(r.s), q(r.l), r.p, r.km > 9000 ? "" : r.km, r.d.late ? "" : r.g.toFixed(3), q((r.d.now || []).join("; "))].join(","))].join("\n");
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([out], { type: "text/csv" })), download: "cyclonescope-arnab-districts.csv" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
}

function damage() {
  columns($("#cCrops"), { labels: ["28 Oct", "29 Oct", "10 Nov"], values: [70900, 224000, 351055], color: ["#2f6f9c", "#5fb0dd", "#c9efff"], gap: .3, label: "Crop damage reported: 70,900 hectares on 28 October, 224,000 on 29 October and 351,055 on 10 November",
    tips: ["<b>28 October</b>Chief minister's letter: about 70,900 ha, mainly paddy", "<b>29 October</b>About 224,000 ha of crops and orchards in 14 districts", "<b>10 November</b>327,843 ha of field crops and 23,211 ha of orchards and plantations"] });
  bars($("#cDist"), { color: ACC, label: "Field crops damaged by district", rows: [["West Godavari", 76176, "About 82% of its paddy area was under water"], ["Konaseema", 44232, "About 75% of its paddy area was under water"], ["Kakinada", 42222, "About 48% of its paddy area was under water"], ["East Godavari", 29866, ""], ["Krishna", 22339, ""]].map(([n, v, t]) => ({ n, v, tip: `<b>${n}</b>${num(v)} ha of field crops${t ? "<br>" + t : ""}` })) });
}

function check(a) {
  const when = { "2026-10-26 05:30": "26 Oct, 5:30 am", "2026-10-27 03:30": "27 Oct, 3:30 am", "2026-10-27 05:30": "27 Oct, 5:30 am" };
  dumbbell($("#cCheck"), { rows: a.checks.map((c) => ({ ...c, when: when[c.t] })), a: "#ecf3f9", b: "#5fb0dd", label: "Distances in IMD bulletins compared with the recorded track: " + a.checks.map((c) => `${c.city} ${c.imd} against ${c.track} km`).join(", ") });
  const d = new Date(a.landfall.nearest_t), m = Math.round(d.getMinutes() / 30) * 30;
  d.setMinutes(m); $("#llKm").textContent = a.landfall.nearest_km; $("#llT").textContent = `${((d.getHours() + 11) % 12) + 1}${d.getMinutes() ? ":30" : ""} ${d.getHours() < 12 ? "am" : "pm"}`;
}

function past(h) {
  $("#nCyc").textContent = h.n_cyc;
  stacked($("#cYears"), { years: h.years, per: h.per, colors: ["#2f6f9c", "#5fb0dd", "#c9efff"], names: ["Cyclonic storm", "Severe", "Very severe and above"], label: `Cyclones a year in the Bay of Bengal, 1990 to 2025, ${h.n_cyc} in all` });
  const M = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  columns($("#cMonths"), { labels: M.map((m) => m[0]), values: h.month, color: h.month.map((v) => (v >= 18 ? "#5fb0dd" : "#2f6f9c")), gap: .28, label: "Cyclones by month: " + M.map((m, i) => `${m} ${h.month[i]}`).join(", "), tips: M.map((m, i) => `<b>${m}</b>${h.month[i]} cyclone${h.month[i] === 1 ? "" : "s"}`) });
  const mon = (m) => M[m - 1].slice(0, 3);
  $("#near").innerHTML = h.close.map((c) => `<li><b>${c.y}</b><span>${c.name === "Unnamed" ? "Unnamed" : c.name} <i>${mon(c.m)}, ${c.kmh} km/h</i></span><i>${c.d} km</i></li>`).join("") + `<li class="is-now"><b>2026</b><span>Arnab <i>Oct, 125–135 km/h</i></span><i>45 km</i></li>`;
}

function climate(h) {
  const S = { DJF: "December to February", JFM: "January to March", FMA: "February to April", MAM: "March to May", AMJ: "April to June", MJJ: "May to July", JJA: "June to August", JAS: "July to September", ASO: "August to October", SON: "September to November", OND: "October to December", NDJ: "November to January" };
  line($("#cRoni"), { color: "#5fb0dd", min: -1.5, max: 2.5, step: .5, unit: "°C", label: "Relative Niño-3.4 index from early 2025, reaching +2.15 in September to November 2026", pts: h.roni.map(([s, y, v], i) => ({ v, name: `${S[s]} ${y}`, tick: s === "DJF" ? `Early ${y}` : i === h.roni.length - 1 ? "Autumn" : "" })) });
  const e = h.enso, [r, lo, hi] = e.ratio, less = Math.round((1 - r) * 100);
  scatter($("#cEnso"), { xs: e.x, ks: e.k, years: h.years, b: e.b, color: "#5fb0dd", label: "October to December cyclones against the El Niño index" });
  $("#ensoNote").textContent = `Each extra degree of El Niño went with about ${less}% fewer cyclones. The likely range runs from ${Math.round((1 - lo) * 100)}% fewer to ${Math.round((hi - 1) * 100)}% more, so this could still be chance. Poisson regression on ${h.years.length} seasons, 95% bootstrap interval.`;
}

function seg(box, pick) {
  const move = slidingPill(box, $(".tabs__pill", box), "button.active");
  $$("button", box).forEach((b) => { b.setAttribute("aria-pressed", b.classList.contains("active")); b.addEventListener("click", () => { $$("button", box).forEach((x) => { x.classList.toggle("active", x === b); x.setAttribute("aria-pressed", x === b); }); move(); pick(b.dataset.mode); }); });
  document.fonts?.ready.then(move);
}

function nav() {
  const links = $$("#navLinks a"), pill = $(".nav__pill"), bar = $("#nav"), prog = $("#progress"); let last = 0, act;
  const on = () => {
    const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? y / max : 0})`; bar.classList.toggle("hidden", y > last && y > 500); last = y;
    const a = links.filter((l) => $(l.getAttribute("href")).getBoundingClientRect().top < innerHeight * .4).at(-1);
    if (a !== act) { act = a; links.forEach((l) => l.classList.toggle("active", l === a)); if (a) { pill.style.width = a.offsetWidth + "px"; pill.style.transform = `translateX(${a.offsetLeft}px)`; } pill.style.opacity = a ? 1 : 0; }
  };
  addEventListener("scroll", on, { passive: true }); on();
}

function done() {
  const l = $("#loader");
  const end = () => { l.classList.add("done"); document.body.classList.remove("is-loading"); $("#heroTitle").classList.add("in"); setTimeout(() => l.remove(), 1100); };
  if (reduced) { l.remove(); document.body.classList.remove("is-loading"); $("#heroTitle").classList.add("in"); } else setTimeout(end, 700);
}

boot().catch((e) => {
  console.error(e); $("#loader")?.remove(); document.body.classList.remove("is-loading");
  $$("[data-reveal], #heroTitle").forEach((x) => x.classList.add("in"));
  $("#storm .lead").textContent = "The storm data didn't load. Check your connection and refresh the page.";
});
