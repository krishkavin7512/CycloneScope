// Opening animation: every recorded Bay of Bengal storm track, drawn in order of year.
import { reduced } from "./fx.js";

export function bay(canvas, { tracks, coast, arnab, onYear }) {
  const ctx = canvas.getContext("2d");
  const base = document.createElement("canvas"), bx = base.getContext("2d");
  let W, H, S, OX, OY, dpr, drawn = 0, raf, started = 0, visible = true;
  const DUR = 7000, TAIL = 2600;
  const my = (la) => (180 / Math.PI) * Math.log(Math.tan(Math.PI / 4 + (la * Math.PI) / 360));
  const X = (lo) => (lo - 82) * S + OX, Y = (la) => (my(16.2) - my(la)) * S + OY;

  function poly(c, a) { c.beginPath(); for (let i = 0; i < a.length; i += 2) c[i ? "lineTo" : "moveTo"](X(a[i] / 10), Y(a[i + 1] / 10)); }
  // The land shapes are cut to a box; its straight edges aren't coast, so they aren't drawn
  const edge = (lo, la, l2, a2) => (lo === l2 && (lo <= 740 || lo >= 1000)) || (la === a2 && (la <= 40 || la >= 280));
  function shore(c, a) { for (let i = 2; i < a.length; i += 2) if (!edge(a[i - 2], a[i - 1], a[i], a[i + 1])) { c.moveTo(X(a[i - 2] / 10), Y(a[i - 1] / 10)); c.lineTo(X(a[i] / 10), Y(a[i + 1] / 10)); } }
  function setup() {
    dpr = Math.min(2, devicePixelRatio || 1); W = canvas.clientWidth; H = canvas.clientHeight;
    canvas.width = base.width = W * dpr; canvas.height = base.height = H * dpr;
    const small = W < 820;
    S = small ? W / 15 : Math.max(H / 17, W / 26); OX = small ? W * .42 : W * .60; OY = small ? H * .27 : H * .47;
    bx.setTransform(dpr, 0, 0, dpr, 0, 0);
    bx.fillStyle = "#071320"; bx.fillRect(0, 0, W, H);
    bx.fillStyle = "#0e1a26"; bx.strokeStyle = "rgba(154,223,255,.28)"; bx.lineWidth = 1;
    for (const c of coast) { poly(bx, c); bx.closePath(); bx.fill(); }
    drawn = 0;
  }
  function upTo(n) {
    bx.lineJoin = "round"; bx.lineWidth = .9; bx.strokeStyle = "rgba(150,190,220,.12)";
    for (; drawn < n; drawn++) { poly(bx, tracks[drawn][1]); bx.stroke(); }
  }
  function storm(k, now) {
    const P = arnab.points, n = (P.length - 1) * k, i = Math.min(P.length - 1, Math.floor(n)), f = n - i;
    ctx.lineCap = ctx.lineJoin = "round"; ctx.strokeStyle = "#9adfff"; ctx.lineWidth = 3.5;
    ctx.beginPath(); for (let j = 0; j <= i; j++) ctx[j ? "lineTo" : "moveTo"](X(P[j].lon), Y(P[j].lat));
    const a = P[i], b = P[Math.min(P.length - 1, i + 1)], x = X(a.lon + (b.lon - a.lon) * f), y = Y(a.lat + (b.lat - a.lat) * f);
    ctx.lineTo(x, y); ctx.stroke();
    ctx.save(); ctx.translate(x, y); ctx.rotate(-now / 900); const r = W < 820 ? 11 : 15;
    ctx.fillStyle = "#9adfff"; ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); ctx.fill();
    ctx.lineWidth = r * .55; for (const s of [0, Math.PI]) { ctx.beginPath(); ctx.arc(r * .75 * Math.cos(s), r * .75 * Math.sin(s), r, s - .2, s - 1.9, true); ctx.stroke(); }
    ctx.fillStyle = "#060a10"; ctx.beginPath(); ctx.arc(0, 0, r * .38, 0, 7); ctx.fill(); ctx.restore();
    if (k >= 1 && W >= 820) { ctx.font = "600 14px Inter, sans-serif"; ctx.fillStyle = "#ecf3f9"; ctx.strokeStyle = "rgba(6,10,16,.8)"; ctx.lineWidth = 4; const lx = x + r * 2.2; ctx.strokeText("Arnab, 2026", lx, y + 5); ctx.fillText("Arnab, 2026", lx, y + 5); }
  }
  function frame(now) {
    started ||= now;
    const t = reduced ? 1e9 : now - started, k = Math.min(1, t / DUR), n = Math.floor((tracks.length) * (k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2));
    upTo(n); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(base, 0, 0); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.strokeStyle = "rgba(154,223,255,.75)"; ctx.lineWidth = 1.3; ctx.lineJoin = "round"; ctx.beginPath(); for (const c of coast) shore(ctx, c); ctx.stroke();
    onYear(tracks[Math.max(0, Math.min(tracks.length - 1, n - 1))][0], k >= 1);
    if (k >= 1) storm(Math.min(1, (t - DUR) / TAIL), reduced ? 0 : now);
    if (visible && !reduced) raf = requestAnimationFrame(frame); else raf = 0;
  }
  setup(); raf = requestAnimationFrame(frame);
  let w = W;
  addEventListener("resize", () => { if (canvas.clientWidth === w && Math.abs(canvas.clientHeight - H) < 120) return; w = canvas.clientWidth; setup(); if (!raf) raf = requestAnimationFrame(frame); });
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible && !raf && !reduced) raf = requestAnimationFrame(frame); }).observe(canvas);
}
