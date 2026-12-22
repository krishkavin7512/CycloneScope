// Small SVG charts. Each one redraws at its container's real width, so text never scales.
const NS = "http://www.w3.org/2000/svg";
export const el = (n, a = {}, kids = []) => {
  const e = document.createElementNS(NS, n);
  for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]);
  for (const c of [].concat(kids)) e.append(c);
  return e;
};
export const num = (v) => Math.round(v).toLocaleString("en-US");
const text = (x, y, s, a = {}) => el("text", { x, y, ...a }, [String(s)]);

let tip;
export function hover(node, html) {
  tip ??= document.body.appendChild(Object.assign(document.createElement("div"), { className: "map-tip", style: "position:fixed;z-index:120" }));
  const show = (e) => {
    tip.innerHTML = html; tip.classList.add("on");
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, e.clientX + 14)) + "px";
    tip.style.top = (e.clientY - h - 14 < 8 ? e.clientY + 18 : e.clientY - h - 14) + "px";
  };
  node.addEventListener("pointerenter", show);
  node.addEventListener("pointermove", show);
  node.addEventListener("pointerleave", () => tip.classList.remove("on"));
}

function chart(box, h, label, draw) {
  let last = 0;
  const go = () => {
    const w = Math.floor(box.clientWidth);
    if (!w || w === last) return;
    last = w;
    const H = typeof h === "function" ? h(w) : h;
    const svg = el("svg", { viewBox: `0 0 ${w} ${H}`, role: "img", "aria-label": label });
    draw(svg, w, H);
    box.replaceChildren(svg);
  };
  go();
  new ResizeObserver(go).observe(box);
}
const roundTop = (x, y, w, h, r = 4) => { r = Math.min(r, h, w / 2); return `M${x} ${y + h}V${y + r}Q${x} ${y} ${x + r} ${y}H${x + w - r}Q${x + w} ${y} ${x + w} ${y + r}V${y + h}Z`; };

export function columns(box, { labels, values, color, height = 260, label, tips, every = 1, showValues = true, gap = 0.34 }) {
  chart(box, height, label, (svg, W, H) => {
    const T = 24, B = 26, max = Math.max(...values), bw = W / values.length;
    values.forEach((v, i) => {
      const h = (v / max) * (H - T - B), x = i * bw + bw * gap / 2, w = bw * (1 - gap), y = H - B - h;
      const g = el("g");
      if (v) g.append(el("path", { d: roundTop(x, y, w, h), fill: Array.isArray(color) ? color[i] : color }));
      if (showValues) g.append(text(x + w / 2, y - 8, num(v), { class: "v", "text-anchor": "middle" }));
      if (i % every === 0) g.append(text(x + w / 2, H - 6, labels[i], { "text-anchor": "middle" }));
      const hit = el("rect", { x: i * bw, y: 0, width: bw, height: H, class: "hit" });
      hover(hit, tips[i]); g.append(hit); svg.append(g);
    });
    svg.append(el("line", { x1: 0, x2: W, y1: H - B, y2: H - B, class: "ax" }));
  });
}

export function bars(box, { rows, color, label }) {
  const rh = 46;
  chart(box, rows.length * rh, label, (svg, W) => {
    const max = Math.max(...rows.map((r) => r.v)), right = 66;
    rows.forEach((r, i) => {
      const y = i * rh, w = Math.max(4, (r.v / max) * (W - right));
      svg.append(text(0, y + 14, r.n, { class: "l" }), el("path", { d: `M0 ${y + 21}H${w - 4}Q${w} ${y + 21} ${w} ${y + 25}V${y + 29}Q${w} ${y + 33} ${w - 4} ${y + 33}H0Z`, fill: color }), text(w + 8, y + 32, num(r.v), { class: "v" }));
      const hit = el("rect", { x: 0, y, width: W, height: rh, class: "hit" }); hover(hit, r.tip); svg.append(hit);
    });
  });
}

export function stacked(box, { years, per, colors, names, label }) {
  chart(box, 280, label, (svg, W, H) => {
    const L = 22, B = 26, T = 8, max = Math.max(...per.map((p) => p.reduce((a, b) => a + b))), bw = (W - L) / years.length, y = (v) => H - B - (v / max) * (H - T - B);
    for (let v = 0; v <= max; v += 2) svg.append(el("line", { x1: L, x2: W, y1: y(v), y2: y(v), class: "ax", opacity: v ? .6 : 1 }), text(0, y(v) + 4, v));
    per.forEach((p, i) => {
      let base = 0; const x = L + i * bw + bw * .16, w = bw * .68;
      p.forEach((v, k) => {
        if (!v) return;
        const y1 = y(base + v), h = y(base) - y1 - (base ? 2 : 0), top = p.slice(k + 1).every((q) => !q);
        svg.append(el("path", { d: top ? roundTop(x, y1, w, h, 3) : `M${x} ${y1}h${w}v${h}h${-w}z`, fill: colors[k] }));
        base += v;
      });
      if (years[i] % (W < 560 ? 10 : 5) === 0) svg.append(text(x + w / 2, H - 6, years[i], { "text-anchor": "middle" }));
      const hit = el("rect", { x: L + i * bw, y: 0, width: bw, height: H, class: "hit" });
      hover(hit, `<b>${years[i]}: ${base} cyclone${base === 1 ? "" : "s"}</b>${p.map((v, k) => (v ? `${names[k]}: ${v}` : "")).filter(Boolean).join("<br>")}`);
      svg.append(hit);
    });
  });
}

export function dumbbell(box, { rows, a, b, label }) {
  const rh = 44;
  chart(box, rows.length * rh + 26, label, (svg, W, H) => {
    const L = Math.min(190, W * .42), max = 800, x = (v) => L + (v / max) * (W - L - 12);
    for (let v = 0; v <= max; v += W < 480 ? 400 : 200) svg.append(el("line", { x1: x(v), x2: x(v), y1: 0, y2: H - 24, class: "ax", opacity: .7 }), text(x(v), H - 6, v, { "text-anchor": v ? (v === max ? "end" : "middle") : "start" }));
    rows.forEach((r, i) => {
      const y = i * rh + rh / 2;
      svg.append(text(0, y - 3, r.city, { class: "l" }), text(0, y + 13, r.when), el("line", { x1: x(r.imd), x2: x(r.track), y1: y, y2: y, stroke: "#5b7084", "stroke-width": 2 }),
        el("circle", { cx: x(r.imd), cy: y, r: 6, fill: a, stroke: "#0c131c", "stroke-width": 2 }), el("circle", { cx: x(r.track), cy: y, r: 6, fill: b, stroke: "#0c131c", "stroke-width": 2 }));
      const hit = el("rect", { x: 0, y: y - rh / 2, width: W, height: rh, class: "hit" });
      hover(hit, `<b>${r.city}, ${r.when}</b>IMD said about ${r.imd} km<br>The track gives ${r.track} km`); svg.append(hit);
    });
  });
}

export function line(box, { pts, color, min, max, step, label, unit }) {
  chart(box, 260, label, (svg, W, H) => {
    const L = 34, R = 46, B = 26, T = 12, x = (i) => L + (i / (pts.length - 1)) * (W - L - R), y = (v) => T + (1 - (v - min) / (max - min)) * (H - T - B);
    for (let v = min; v <= max + 1e-9; v += step) svg.append(el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: "ax", opacity: Math.abs(v) < 1e-9 ? 1.6 : .6 }), text(0, y(v) + 4, (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v)));
    svg.append(el("path", { d: "M" + pts.map((p, i) => `${x(i)} ${y(p.v)}`).join("L"), fill: "none", stroke: color, "stroke-width": 2.5, "stroke-linejoin": "round" }));
    const z = pts.length - 1;
    svg.append(el("circle", { cx: x(z), cy: y(pts[z].v), r: 5, fill: color }), text(x(z) + 10, y(pts[z].v) + 5, "+" + pts[z].v.toFixed(2), { class: "v" }));
    pts.forEach((p, i) => {
      if (p.tick) svg.append(text(x(i), H - 6, p.tick, { "text-anchor": i ? "middle" : "start" }));
      const hit = el("rect", { x: x(i) - (W - L - R) / pts.length / 2, y: 0, width: (W - L - R) / pts.length, height: H, class: "hit" });
      hover(hit, `<b>${p.name}</b>${p.v > 0 ? "+" : "−"}${Math.abs(p.v).toFixed(2)} ${unit}`); svg.append(hit);
    });
  });
}

export function scatter(box, { xs, ks, years, b, color, label }) {
  chart(box, 300, label, (svg, W, H) => {
    const L = 24, B = 42, T = 10, x0 = -2.2, x1 = 2.6, mk = Math.max(...ks) + .4, x = (v) => L + ((v - x0) / (x1 - x0)) * (W - L - 8), y = (v) => T + (1 - v / mk) * (H - T - B);
    for (let k = 0; k <= mk; k++) svg.append(el("line", { x1: L, x2: W, y1: y(k), y2: y(k), class: "ax", opacity: k ? .6 : 1 }), text(0, y(k) + 4, k));
    for (const v of [-2, -1, 0, 1, 2]) svg.append(text(x(v), H - 24, (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v), { "text-anchor": "middle" }));
    svg.append(text(L, H - 5, "← La Niña"), text(W - 8, H - 5, "El Niño, °C →", { "text-anchor": "end" }));
    const c = []; for (let v = x0; v <= x1; v += .1) c.push(`${x(v)} ${y(Math.exp(b[0] + b[1] * v))}`);
    svg.append(el("path", { d: "M" + c.join("L"), fill: "none", stroke: "#8496a7", "stroke-width": 2, "stroke-dasharray": "5 5" }));
    xs.forEach((v, i) => {
      const same = xs.slice(0, i).filter((q, j) => ks[j] === ks[i] && Math.abs(q - v) < .07).length;
      const d = el("circle", { cx: x(v), cy: y(ks[i]) - same * 7, r: 5.5, fill: color, stroke: "#0c131c", "stroke-width": 1.5 }), hit = el("circle", { cx: x(v), cy: y(ks[i]) - same * 7, r: 12, class: "hit" });
      hover(hit, `<b>October to December ${years[i]}</b>${ks[i]} cyclone${ks[i] === 1 ? "" : "s"} in the Bay<br>Index ${v > 0 ? "+" : "−"}${Math.abs(v).toFixed(2)} °C`);
      svg.append(d, hit);
    });
  });
}
