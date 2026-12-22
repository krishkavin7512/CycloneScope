// The storm map: districts, the track, the gale-wind outline and the time slider.
import { reduced, setRangeFill, whenVisible } from "./fx.js";
import { el, num } from "./charts.js";

const $ = (s) => document.querySelector(s);
export const LEVEL = {
  red: ["Red warning", "var(--w-red)"], orange: ["Orange warning", "var(--w-orange)"], yellow: ["Yellow warning", "var(--w-yellow)"],
  alert: ["Heavy-rain alert", "var(--w-alert)"], relief_fund_district: ["Named for emergency funds", "var(--w-funds)"], observed: ["Heavy rain reported", "var(--w-funds)"],
};
const RAMP = ["#14283a", "#1d4a6d", "#2c74a4", "#5fb0dd", "#c9efff"];
const bin = (v, cuts) => cuts.filter((c) => v >= c).length;
const MONTHA = "#b9a2ff";
const when = (d) => `${d.getDate()} Oct, ${((d.getHours() + 11) % 12) + 1}:${String(d.getMinutes()).padStart(2, "0")} ${d.getHours() < 12 ? "am" : "pm"}`;
const STAGES = [["2026-10-26T05:30", "Cyclonic storm. IMD has just named it."], ["2026-10-26T20:00", "Severe cyclonic storm, IMD said that night."], ["2026-10-26T23:30", "Very severe cyclonic storm, by IMD's late-night update."],
  ["2026-10-28T02:00", "Landfall. IMD puts the crossing between 2 and 4 am."], ["2026-10-28T04:00", "Over land. IMD said it had weakened to a severe cyclonic storm."], ["2026-10-28T17:00", "Cyclonic storm by evening, in IMD's forecast."], ["2026-10-29T05:30", "Deep depression by morning, in IMD's forecast."]]
  .map(([t, s]) => [new Date(t), s]);

export const galeText = (d) => { const s = d.g && d.p ? Math.min(1, d.g / d.p) : 0; return d.late ? "Not recorded" : !s ? "0%" : s < .01 ? "Under 1%" : Math.round(s * 100) + "%"; };

export function buildMap({ map, arnab }) {
  const svg = $("#map"), P = arnab.points, T0 = +new Date(P[0].t), HRS = (new Date(P.at(-1).t) - T0) / 36e5, hrs = P.map((p) => (new Date(p.t) - T0) / 36e5);
  const [lo0, , , la1] = map.frame, K = map.w / (map.frame[2] - lo0), my = (la) => (180 / Math.PI) * Math.log(Math.tan(Math.PI / 4 + (la * Math.PI) / 360));
  const px = (lo, la) => [(lo - lo0) * K, (my(la1) - my(la)) * K];
  const AR = innerWidth < 700 ? 1.02 : .8;
  const box = (lo, la, span) => { const [x, y] = px(lo, la), w = span * K; return [x - w / 2, y - (w * AR) / 2, w, w * AR]; };
  const VIEWS = { all: box(84.1, 18.3, 13.2), coast: box(82.1, 16.8, 4.6), odisha: box(84, 20, 7.4) };
  let view = [...VIEWS.all];

  svg.append(el("path", { d: map.other, class: "m-other" }));
  const gD = el("g"); svg.append(gD);
  const area = (d) => { let a = 0; for (const s of d.split("Z")) { const p = s.replace("M", "").split("L").map((q) => q.split(" ").map(Number)); for (let i = 0, n = p.length; i < n; i++) { const [x, y] = p[i], [u, v] = p[(i + 1) % n]; a += x * v - u * y; } } return Math.abs(a / 2); };
  // The US data has no wind radii after the storm's first hours on land. A district it reached later has no answer, not a zero.
  const lastRing = P.findLastIndex((p) => p.ring);
  map.districts.forEach((d) => {
    let bi = 0, bd = 1e9; P.forEach((p, i) => { const q = (p.xy[0] - d.c[0]) ** 2 + (p.xy[1] - d.c[1]) ** 2; if (q < bd) { bd = q; bi = i; } });
    d.late = !d.g && bi > lastRing && d.km < 200;
    const la = la1 - d.c[1] / K, km = (111.32 * Math.cos((la * Math.PI) / 180)) / K;
    d.dens = d.p / Math.max(1, area(d.d) * km * km);
    d.el = el("path", { d: d.d, class: "m-d" }); gD.append(d.el);
    d.el.addEventListener("pointermove", (e) => tipShow(e, d));
    d.el.addEventListener("pointerleave", () => $("#tip").classList.remove("on"));
    d.el.addEventListener("click", () => select(d));
  });
  svg.append(el("path", { d: P.filter((p) => p.ring).map((p) => "M" + p.ring.map((q) => q.join(" ")).join("L") + "Z").join(""), class: "m-swath" }));
  const gM = el("g", { opacity: 0 }); gM.style.transition = "opacity .5s";
  gM.append(el("path", { d: "M" + arnab.montha.map((m) => m.xy.join(" ")).join("L"), class: "m-line", stroke: MONTHA, "stroke-width": 3, "stroke-dasharray": "2 7" })); svg.append(gM);
  svg.append(el("path", { d: "M" + P.map((p) => p.xy.join(" ")).join("L"), class: "m-line", stroke: "#9adfff", "stroke-width": 1.4, "stroke-dasharray": "1 6", opacity: .8 }));
  const segs = P.slice(1).map((p, i) => { const s = el("path", { class: "m-line", stroke: "#ecf3f9", "stroke-width": 2 + (p.kt || 22) / 24 }); svg.append(s); return s; });
  const gale = el("path", { class: "m-gale" }); svg.append(gale);
  const cities = map.cities.map((c) => { const g = el("g", { class: "m-city", "pointer-events": "none" }, [el("circle", { r: 3 }), el("text", { x: 7, y: 4 }, [c.n])]); svg.append(g); return [g, c]; });
  const eye = el("g", { "pointer-events": "none" }), spin = el("g");
  spin.append(el("path", { d: "M0-9.500A9.500 9.500 0 0 1 9.500 0c0 7-5.500 12.500-14 14 3.500-2 5-3.500 5.300-4.600A9.500 9.500 0 0 1-9.500 0c0-7 5.500-12.500 14-14-3.500 2-5 3.500-5.300 4.600z", fill: "#9adfff", stroke: "#060a10", "stroke-width": 1.2 }), el("circle", { r: 3.6, fill: "#060a10" }));
  if (!reduced) spin.append(el("animateTransform", { attributeName: "transform", type: "rotate", from: "360", to: "0", dur: "5s", repeatCount: "indefinite" }));
  eye.append(spin); svg.append(eye);

  // ---- view
  let unit = 1, h = 0;
  function applyView() {
    svg.setAttribute("viewBox", view.map((v) => v.toFixed(1)).join(" "));
    unit = view[2] / (svg.clientWidth || 700);
    const close = view[2] < 330;
    cities.forEach(([g, c]) => { g.setAttribute("transform", `translate(${c.xy.join(" ")}) scale(${unit})`); g.style.display = close || !["Narsapur", "Yanam"].includes(c.n) ? "" : "none"; });
    placeEye();
  }
  function goto(v) {
    const from = [...view], t0 = performance.now(), D = reduced ? 1 : 900;
    const step = (now) => { const t = Math.min(1, (now - t0) / D), e = 1 - Math.pow(1 - t, 4); view = from.map((a, i) => a + (v[i] - a) * e); applyView(); if (t < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
  const zb = [...document.querySelectorAll("#zoom [data-z]")];
  const setZoom = (z) => { zb.forEach((b) => b.classList.toggle("on", b.dataset.z === z)); if (VIEWS[z]) goto(VIEWS[z]); };
  zb.forEach((b) => b.addEventListener("click", () => setZoom(b.dataset.z)));

  // ---- time
  const at = (hh) => { let i = 0; while (i < P.length - 2 && hrs[i + 1] <= hh) i++; return [i, Math.min(1, Math.max(0, (hh - hrs[i]) / (hrs[i + 1] - hrs[i])))]; };
  const mix = (a, b, f) => (a == null || b == null ? (f < .5 ? a : b) : a + (b - a) * f);
  let pos = P[0].xy;
  const placeEye = () => eye.setAttribute("transform", `translate(${pos[0]} ${pos[1]}) scale(${unit * 1.25})`);
  function setTime(v) {
    h = v; const [i, f] = at(v), a = P[i], b = P[i + 1];
    pos = [mix(a.xy[0], b.xy[0], f), mix(a.xy[1], b.xy[1], f)]; placeEye();
    segs.forEach((s, k) => s.setAttribute("d", k < i ? `M${P[k].xy.join(" ")}L${P[k + 1].xy.join(" ")}` : k === i ? `M${a.xy.join(" ")}L${pos.join(" ")}` : "M0 0"));
    const ra = a.ring, rb = b.ring, ring = ra && rb ? ra.map((q, k) => [mix(q[0], rb[k][0], f), mix(q[1], rb[k][1], f)]) : ra && f < .02 ? ra : rb && f > .98 ? rb : null;
    gale.style.opacity = ring ? 1 : 0; if (ring) gale.setAttribute("d", "M" + ring.map((q) => q.map((c) => c.toFixed(1)).join(" ")).join("L") + "Z");
    const d = new Date(T0 + v * 36e5);
    $("#clock").textContent = when(new Date(Math.round(+d / 6e5) * 6e5));
    $("#stage").textContent = STAGES.filter(([t]) => t <= d).at(-1)?.[1] ?? STAGES[0][1];
    const kt = mix(a.kt, b.kt, f), hp = mix(a.hpa, b.hpa, f), ga = mix(a.gale, b.gale, f);
    $("#kWind").textContent = a.kt && b.kt ? `${Math.round(kt * 1.852)} km/h` : "Not recorded";
     $("#miniT").textContent = $("#clock").textContent; $("#miniW").textContent = a.kt && b.kt ? `Wind ${Math.round(kt * 1.852)} km/h` : "Over land, weakening";
    $("#kHpa").textContent = a.hpa && b.hpa ? `${Math.round(hp)} hPa` : "Not recorded";
    $("#kYanam").textContent = `${Math.round(mix(a.yanam, b.yanam, f))} km`;
    $("#kGale").textContent = ring ? (ga < 1000 ? "None, still at sea" : `${(ga / 1e6).toFixed(1)} million`) : "Not recorded";
    const r = $("#time"); r.value = (v / HRS) * 100; setRangeFill(r); r.setAttribute("aria-valuetext", $("#clock").textContent);
  }
  let playing = false, last;
  const icon = () => { $("#playIcon").setAttribute("d", playing ? "M4 2h4v14H4zM11 2h4v14h-4z" : "M4 2l12 7-12 7z"); $("#play").setAttribute("aria-label", playing ? "Pause" : "Play the storm"); };
  const tick = (now) => { if (!playing) return; const nh = h + ((now - last) / 1000) * 4.6; last = now; if (nh >= HRS) { setTime(HRS); playing = false; icon(); return; } setTime(nh); requestAnimationFrame(tick); };
  const play = () => { if (h >= HRS - .1) setTime(0); playing = true; last = performance.now(); icon(); requestAnimationFrame(tick); };
  $("#play").addEventListener("click", () => { if (playing) { playing = false; icon(); } else play(); });
  $("#time").addEventListener("input", (e) => { playing = false; icon(); setTime((e.target.value / 100) * HRS); });
  if (!reduced) whenVisible($("#mapbox"), () => { if (h === 0) play(); }, .45);

  // ---- colours
  let mode = "warn";
  const swatch = (c, t, cls = "") => `<span><i class="${cls}" style="--col:${c}"></i>${t}</span>`;
  function paint() {
    map.districts.forEach((d) => { d.el.style.fill = mode === "warn" ? (d.w ? LEVEL[d.w][1] : "var(--w-none)") : mode === "people" ? RAMP[bin(d.dens, [200, 400, 700, 1200])] : RAMP[4 - bin(d.km ?? 999, [50, 100, 200, 400])]; });
    $("#legend").innerHTML = (mode === "warn"
      ? swatch("var(--w-red)", "Red warning") + swatch("var(--w-orange)", "Orange") + swatch("var(--w-yellow)", "Yellow") + swatch("var(--w-alert)", "Heavy-rain alert, colour not reported") + swatch("var(--w-funds)", "Named by Andhra Pradesh, colour not reported")
      : mode === "people" ? ["Under 200 people per km²", "200–400", "400–700", "700–1,200", "Over 1,200"].map((t, i) => swatch(RAMP[i], t)).join("")
        : ["Storm centre passed within 50 km", "50–100", "100–200", "200–400", "Over 400"].map((t, i) => swatch(RAMP[4 - i], t)).join(""))
      + swatch("#ecf3f9", "Arnab's track", "ln") + (gM.getAttribute("opacity") === "1" ? swatch(MONTHA, "Montha, 2025", "ln dash") : "");
  }
  const mb = $("#monthaBtn");
  mb.addEventListener("click", () => { const on = gM.getAttribute("opacity") !== "1"; gM.setAttribute("opacity", on ? 1 : 0); mb.classList.toggle("on", on); mb.setAttribute("aria-pressed", on); mb.textContent = on ? "Hide Montha's 2025 track" : "Add Montha's 2025 track"; paint(); });

  // ---- districts
  function tipShow(e, d) {
    if (e.pointerType === "touch") return;
    const t = $("#tip"), r = $("#mapbox").getBoundingClientRect();
    t.innerHTML = `<b>${d.n}</b>${d.w ? LEVEL[d.w][0] : "No warning in our lists"}${d.p ? `<br>${num(d.p / 1000) * 1 >= 1000 || d.p >= 1e6 ? (d.p / 1e6).toFixed(1) + " million" : num(d.p)} residents` : ""}`;
    t.classList.add("on");
    t.style.left = Math.min(r.width - t.offsetWidth - 8, e.clientX - r.left + 14) + "px"; t.style.top = Math.max(8, e.clientY - r.top - t.offsetHeight - 12) + "px";
  }
  let sel;
  function select(d, move) {
    sel?.el.classList.remove("sel"); sel = d; d.el.classList.add("sel"); gD.append(d.el);
    $("#dcard").innerHTML = `<h3>${d.n}</h3><p>${d.s ?? ""}${d.now ? `${d.s ? ". " : ""}Older borders: ${list(d.now)} ${d.now.length > 1 ? "were" : "was"} split off in 2022.` : ""}</p>
      <dl class="kv"><div><dt>Warning</dt><dd style="font:600 14px var(--font-ui);letter-spacing:0">${d.w ? `<span class="lvl" style="--col:${LEVEL[d.w][1]}">${LEVEL[d.w][0]}</span>` : "None in our lists"}</dd></div>
      <div><dt>Residents, 2020</dt><dd>${d.p ? num(d.p) : "No data"}</dd></div><div><dt>Storm centre's closest pass</dt><dd>${d.km == null ? "No data" : d.km < 5 ? "Overhead" : d.km + " km"}</dd></div><div><dt>Living in the gale-wind area</dt><dd>${galeText(d)}</dd></div></dl>`;
    if (move) { zb.forEach((b) => b.classList.remove("on")); const w = 330; goto([d.c[0] - w / 2, d.c[1] - (w * AR) / 2, w, w * AR]); }
  }
  const list = (a) => (a.length > 1 ? a.slice(0, -1).join(", ") + " and " + a.at(-1) : a[0]);

  applyView(); paint(); setTime(0); icon();
  select(map.districts.find((d) => d.n === "West Godavari"));
  new ResizeObserver(applyView).observe(svg);
  return { setMode: (m) => { mode = m; paint(); }, select, px, K };
}

export function buildTwin({ map, arnab }) {
  const svg = $("#twin"), lo0 = map.frame[0], K = map.w / (map.frame[2] - lo0), my = (la) => (180 / Math.PI) * Math.log(Math.tan(Math.PI / 4 + (la * Math.PI) / 360));
  const px = (lo, la) => [(lo - lo0) * K, (my(map.frame[3]) - my(la)) * K], [x0, y0] = px(79.6, 18.9), [x1, y1] = px(85.2, 14.2);
  svg.setAttribute("viewBox", `${x0} ${y0} ${x1 - x0} ${y1 - y0}`); svg.style.cssText = "display:block;width:100%;height:auto;background:var(--sea)";
  map.districts.forEach((d) => svg.append(el("path", { d: d.d, fill: "#14202c", stroke: "#26384a", "stroke-width": .4 })));
  const t = (x, y, s, c, a = "start") => el("text", { x, y, fill: c, "text-anchor": a, style: "font:600 9.500px var(--font-ui);paint-order:stroke;stroke:rgba(6,10,16,.85);stroke-width:2.500px" }, [s]);
  svg.append(el("path", { d: "M" + arnab.montha.map((m) => m.xy.join(" ")).join("L"), class: "m-line", stroke: MONTHA, "stroke-width": 4 }), el("path", { d: "M" + arnab.points.map((m) => m.xy.join(" ")).join("L"), class: "m-line", stroke: "#9adfff", "stroke-width": 4 }));
  const [nx, ny] = px(81.70, 16.43), L = arnab.landfall.imd.xy, [ax, ay] = px(83.75, 16.52), [mx, my2] = px(83.25, 14.9);
  svg.append(el("circle", { cx: L[0], cy: L[1], r: 5, fill: "#ecf3f9", stroke: "#060a10", "stroke-width": 1.500 }), t(L[0] + 9, L[1] - 8, "Arnab ashore (IMD)", "#ecf3f9"), el("circle", { cx: nx, cy: ny, r: 2.200, fill: "#ecf3f9" }), t(nx - 7, ny - 7, "Narsapur", "#bccad7", "end"), t(ax, ay, "Arnab, 2026", "#9adfff"), t(mx, my2, "Montha, 2025", MONTHA));
  const [vx, vy] = px(83.22, 17.69); svg.append(el("circle", { cx: vx, cy: vy, r: 2.200, fill: "#ecf3f9" }), t(vx + 6, vy + 3, "Visakhapatnam", "#bccad7"));
}
