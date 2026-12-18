// Small SVG line chart with a shared time cursor, hover tooltip, legend and a data-table alternative.
import { el, svgEl, fmt, interp, interpT } from "./common.js";

function niceTicks(lo, hi, n = 5) {
  if (!(hi > lo)) { hi = lo + 1; }
  const span = hi - lo, raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= raw) ?? 10 * mag;
  const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step, out = [];
  for (let v = a; v <= b + step * 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

let CHART_N = 0;
export class LineChart {
  constructor(parent, { title, ylabel, series, refs = [], dt, tMax, onTime, summary, note }) {
    this.n = ++CHART_N;
    Object.assign(this, { dt, tMax, series, refs, onTime, ylabel, title });
    this.root = el("figure", { class: "chart", style: "margin:0" });
    this.root.append(el("h3", { text: title }));
    this.legend = el("div", { class: "legend" });
    this.plot = el("div", { class: "plot" });
    this.svg = svgEl("svg", { role: "img", "aria-label": summary ?? title });
    this.tt = el("div", { class: "tt", "aria-hidden": "true" });
    this.plot.append(this.svg, this.tt);
    this.details = el("details", { class: "data" });
    this.details.append(el("summary", { text: "Show data table" }));
    this.root.append(this.legend, this.plot);
    if (note) this.root.append(el("p", { class: "note", text: note }));
    this.root.append(this.details);
    parent.append(this.root);
    this.ro = new ResizeObserver(() => this.render());
    this.ro.observe(this.plot);
    this.cursor = null;
  }
  /** value of series s at time t; a series with its own time vector is clamped at its terminal sample (never extrapolated) */
  val(s, t) { return s.t ? interpT(t, s.t, s.y) : interp(t, s.y, this.dt); }
  /** number of samples drawn: a series on the shared grid (e.g. the leader) is cut at the end of the displayed window */
  nOf(s) { return s.t ? s.y.length : Math.min(s.y.length, Math.floor(this.tMax / this.dt + 1e-9) + 1); }
  ended(s, t) { return !!(s.end && t > s.end.time_s + 1e-9); }
  setSeries(series, refs = this.refs) { this.series = series; this.refs = refs; this.buildLegend(); this.buildTable(); this.render(); }
  buildLegend() {
    this.legend.replaceChildren();
    for (const s of this.series) {
      const sw = svgEl("svg", { "aria-hidden": "true", viewBox: "0 0 34 10" });
      sw.append(svgEl("line", { x1: 1, x2: 33, y1: 5, y2: 5, stroke: s.color, "stroke-width": 2.5, "stroke-dasharray": s.dash || "none" }));
      this.legend.append(el("span", {}, sw, s.name));
    }
    for (const r of this.refs) {
      const sw = svgEl("svg", { "aria-hidden": "true", viewBox: "0 0 34 10" });
      sw.append(svgEl("line", { x1: 1, x2: 33, y1: 5, y2: 5, stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "3 3" }));
      this.legend.append(el("span", {}, sw, r.label));
    }
    if (this.series.some(s => s.end && s.end.reason === "collision")) {
      const sw = svgEl("svg", { "aria-hidden": "true", viewBox: "0 0 34 10" });
      sw.append(svgEl("path", { d: "M12 1 L22 9 M22 1 L12 9", stroke: "var(--bad)", "stroke-width": 2.5, fill: "none" }));
      this.legend.append(el("span", {}, sw, "collision: run terminated"));
    }
  }
  buildTable() {
    this.details.querySelector(".table-scroll")?.remove();
    const table = el("table");
    table.append(el("caption", { text: `${this.title}: values every 1 s, plus the terminal sample of any run that ended early` }));
    const hr = el("tr", {}, el("th", { scope: "col", text: "t [s]" }));
    for (const s of this.series) hr.append(el("th", { scope: "col", text: s.name }));
    table.append(el("thead", {}, hr));
    const tb = el("tbody");
    for (let t = 0; t <= this.tMax + 1e-9; t += 1) {
      const tr = el("tr", {}, el("td", { text: fmt(t, 0) }));
      for (const s of this.series) tr.append(el("td", { text: this.ended(s, t) ? "terminated" : fmt(this.val(s, t), 3) }));
      tb.append(tr);
    }
    for (const s of this.series) {                      // terminal events as explicit rows
      if (!s.end || s.end.reason !== "collision") continue;
      const tr = el("tr", {}, el("td", { text: `${fmt(s.end.time_s, 2)} (collision)` }));
      for (const q of this.series) tr.append(el("td", { text: q === s ? fmt(s.y[s.y.length - 1], 3) : (this.ended(q, s.end.time_s) ? "terminated" : fmt(this.val(q, s.end.time_s), 3)) }));
      tb.append(tr);
    }
    table.append(tb);
    const wrap = el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": `${this.title} data table ${this.n}` });
    wrap.append(table);
    this.details.append(wrap);
  }
  render() {
    if (!this.series.length) return;
    const W = Math.max(this.plot.clientWidth, 260), H = 210, m = { l: 52, r: 14, t: 10, b: 36 };
    this.W = W; this.H = H; this.m = m;
    this.svg.setAttribute("width", W); this.svg.setAttribute("height", H); this.svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    let lo = Infinity, hi = -Infinity;
    for (const s of this.series) for (let i = 0; i < this.nOf(s); i++) { const v = s.y[i]; if (v < lo) lo = v; if (v > hi) hi = v; }
    for (const r of this.refs) { if (r.y < lo - 0.25 * (hi - lo)) continue; lo = Math.min(lo, r.y); hi = Math.max(hi, r.y); }
    const pad = (hi - lo) * 0.06 || 1;
    const yt = niceTicks(lo - pad, hi + pad, 5);
    this.y0 = yt[0]; this.y1 = yt[yt.length - 1];
    const xs = t => m.l + (t / this.tMax) * (W - m.l - m.r), ys = v => H - m.b - ((v - this.y0) / (this.y1 - this.y0)) * (H - m.t - m.b);
    this.xs = xs; this.ys = ys;
    const svg = this.svg; svg.replaceChildren();
    const ax = svgEl("g", { class: "ax" });
    for (const v of yt) {
      svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v), class: "gridline", "stroke-width": 1 }));
      const t = svgEl("text", { x: m.l - 6, y: ys(v) + 4, "text-anchor": "end" }); t.textContent = fmt(v, Math.abs(yt[1] - yt[0]) < 1 ? 1 : 0).replace(/−?0\.0$/, "0"); ax.append(t);
    }
    for (const v of niceTicks(0, this.tMax, 6).filter(v => v <= this.tMax + 1e-9)) {
      const t = svgEl("text", { x: xs(v), y: H - m.b + 16, "text-anchor": "middle" }); t.textContent = fmt(v, 0); ax.append(t);
      ax.append(svgEl("line", { x1: xs(v), x2: xs(v), y1: H - m.b, y2: H - m.b + 4 }));
    }
    ax.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b }));
    const xl = svgEl("text", { x: (m.l + W - m.r) / 2, y: H - 4, "text-anchor": "middle", class: "axlabel" }); xl.textContent = "time [s]";
    const yl = svgEl("text", { transform: `translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`, "text-anchor": "middle", class: "axlabel" }); yl.textContent = this.ylabel;
    svg.append(ax, xl, yl);
    for (const r of this.refs) {
      if (r.y < this.y0 || r.y > this.y1) continue;
      svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: ys(r.y), y2: ys(r.y), stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "3 3" }));
    }
    for (const s of this.series) {
      let d = "";
      for (let i = 0; i < this.nOf(s); i++) d += (i ? "L" : "M") + xs(s.t ? s.t[i] : i * this.dt).toFixed(1) + " " + ys(s.y[i]).toFixed(1);
      svg.append(svgEl("path", { d, fill: "none", stroke: s.color, "stroke-width": s.width ?? 2.2, "stroke-dasharray": s.dash || "none", "stroke-linejoin": "round" }));
      if (s.end && s.end.reason === "collision") {      // event marker at the terminal sample + a thin line down to the axis
        const ex = xs(s.end.time_s), ey = ys(s.y[s.y.length - 1]);
        svg.append(svgEl("line", { x1: ex, x2: ex, y1: ey, y2: H - m.b, stroke: "var(--bad)", "stroke-width": 1, "stroke-dasharray": "2 3" }),
                   svgEl("path", { d: `M${ex - 5} ${ey - 5} L${ex + 5} ${ey + 5} M${ex + 5} ${ey - 5} L${ex - 5} ${ey + 5}`, stroke: "var(--bad)", "stroke-width": 3, fill: "none" }));
      }
    }
    this.cursorG = svgEl("g"); svg.append(this.cursorG);
    const hit = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent", style: "cursor:crosshair" });
    const move = ev => {
      const r = svg.getBoundingClientRect(); const px = ev.clientX - r.left;
      const t = Math.min(Math.max((px - m.l) / (W - m.l - m.r) * this.tMax, 0), this.tMax);
      this.onTime?.(t); this.showTip(t, px, ev.clientY - r.top);
    };
    hit.addEventListener("pointermove", move); hit.addEventListener("pointerdown", move);
    hit.addEventListener("pointerleave", () => { this.tt.style.display = "none"; });
    svg.append(hit);
    this.setCursor(this.cursor ?? 0);
  }
  setCursor(t) {
    this.cursor = t;
    if (!this.cursorG || !this.xs) return;
    const g = this.cursorG; g.replaceChildren();
    g.append(svgEl("line", { x1: this.xs(t), x2: this.xs(t), y1: this.m.t, y2: this.H - this.m.b, stroke: "var(--ink)", "stroke-width": 1.5 }));
    for (const s of this.series) {
      const v = this.val(s, t), tx = this.ended(s, t) ? s.end.time_s : t;     // a terminated series stays at its terminal sample
      if (v < this.y0 || v > this.y1) continue;
      g.append(svgEl("circle", { cx: this.xs(tx), cy: this.ys(v), r: 5, fill: this.ended(s, t) ? "none" : s.color, stroke: this.ended(s, t) ? s.color : "var(--surface)", "stroke-width": 2 }));
    }
  }
  showTip(t, px, py) {
    const rows = this.series.map(s => `${s.name.split(" (")[0]}: ${this.ended(s, t) ? "terminated (" + s.end.reason + " at " + fmt(s.end.time_s, 2) + " s)" : fmt(this.val(s, t), 2)}`);
    this.tt.textContent = `t = ${fmt(t, 1)} s • ` + rows.join(" • ");
    this.tt.style.display = "block";
    const w = this.tt.offsetWidth;
    this.tt.style.left = Math.max(0, Math.min(px + 12, this.W - w)) + "px";
    this.tt.style.top = Math.max(0, py - 40) + "px";
  }
  destroy() { this.ro.disconnect(); this.root.remove(); }
}

// Generic x-y chart (linear or log axes, lines and/or markers), used by the Frequency, Replay and Robustness pages.
const MARKS = ["circle", "square", "diamond", "triangle"];
function mark(kind, x, y, r, fill, stroke, hollow = false) {
  let e;
  if (kind === "circle") e = svgEl("circle", { cx: x, cy: y, r });
  else if (kind === "square") e = svgEl("rect", { x: x - r, y: y - r, width: 2 * r, height: 2 * r });
  else if (kind === "diamond") e = svgEl("path", { d: `M${x} ${y - r * 1.3} L${x + r * 1.3} ${y} L${x} ${y + r * 1.3} L${x - r * 1.3} ${y} Z` });
  else e = svgEl("path", { d: `M${x} ${y - r * 1.2} L${x + r * 1.2} ${y + r} L${x - r * 1.2} ${y + r} Z` });
  e.setAttribute("fill", hollow ? "none" : fill); e.setAttribute("stroke", hollow ? fill : stroke); e.setAttribute("stroke-width", 2.5);
  return e;
}
export class XYChart {
  /** series: [{name,color,dash,x,y,marker?,lines?:true,flags?:[bool]}]; vlines: [{x,label}]; hlines: [{y,label}] */
  constructor(parent, { title, xlabel, ylabel, series, logx = false, logy = false, vlines = [], hlines = [], summary, note, height = 230, tableRows = null, xfmt = v => fmt(v, 2) }) {
    Object.assign(this, { series, logx, logy, vlines, hlines, xlabel, ylabel, height, title, xfmt });
    this.root = el("figure", { class: "chart", style: "margin:0" });
    this.root.append(el("h3", { text: title }));
    this.legend = el("div", { class: "legend" });
    this.plot = el("div", { class: "plot" });
    this.svg = svgEl("svg", { role: "img", "aria-label": summary ?? title });
    this.tt = el("div", { class: "tt", "aria-hidden": "true" });
    this.plot.append(this.svg, this.tt);
    this.root.append(this.legend, this.plot);
    if (note) this.root.append(el("p", { class: "note", text: note }));
    this.details = el("details", { class: "data" }, el("summary", { text: "Show data table" }));
    this.root.append(this.details);
    parent.append(this.root);
    this.buildLegend(); this.buildTable(tableRows);
    this.ro = new ResizeObserver(() => this.render()); this.ro.observe(this.plot);
  }
  buildLegend() {
    this.series.forEach((s, i) => {
      const sw = svgEl("svg", { "aria-hidden": "true", viewBox: "0 0 34 12" });
      if (s.lines !== false) sw.append(svgEl("line", { x1: 1, x2: 33, y1: 6, y2: 6, stroke: s.color, "stroke-width": 2.5, "stroke-dasharray": s.dash || "none" }));
      if (s.marker) sw.append(mark(s.marker, 17, 6, Math.min(s.r ?? 4, 5), s.color, "var(--surface)", !!s.hollow));
      this.legend.append(el("span", {}, sw, s.name));
    });
    if (this.series.some(s => s.flags)) { const sw = svgEl("svg", { "aria-hidden": "true", viewBox: "0 0 34 12" }); const t = svgEl("text", { x: 17, y: 11, "text-anchor": "middle", fill: "var(--ink)", "font-size": 14, "font-weight": 700 }); t.textContent = "✕"; sw.append(t); this.legend.append(el("span", {}, sw, "collision")); }
    for (const h of [...this.vlines, ...this.hlines]) {
      const sw = svgEl("svg", { "aria-hidden": "true", viewBox: "0 0 34 12" });
      sw.append(svgEl("line", { x1: 1, x2: 33, y1: 6, y2: 6, stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "3 3" }));
      this.legend.append(el("span", {}, sw, h.label));
    }
  }
  buildTable(rows) {
    const table = el("table"); table.append(el("caption", { text: `${this.title}: values` }));
    const xs = [...new Set(this.series.flatMap(s => s.x))].sort((a, b) => a - b);
    const step = xs.length > 60 ? Math.ceil(xs.length / 40) : 1;
    table.append(el("thead", {}, el("tr", {}, el("th", { scope: "col", text: this.xlabel }), ...this.series.map(s => el("th", { scope: "col", text: s.name })))));
    const tb = el("tbody");
    for (let k = 0; k < xs.length; k += step) {
      const x = xs[k], tr = el("tr", {}, el("td", { text: this.xfmt(x) }));
      for (const s of this.series) { const i = s.x.indexOf(x); tr.append(el("td", { text: i < 0 ? "" : fmt(s.y[i], 3) + (s.flags?.[i] ? " (collision)" : "") })); }
      tb.append(tr);
    }
    table.append(tb);
    const wrap = el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": `${this.title} data table ${++CHART_N}` });
    wrap.append(table); this.details.append(wrap);
  }
  render() {
    const W = Math.max(this.plot.clientWidth, 260), H = this.height, m = { l: 56, r: 14, t: 10, b: 38 };
    const svg = this.svg; svg.replaceChildren();
    svg.setAttribute("width", W); svg.setAttribute("height", H); svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const tr = (v, log) => log ? Math.log10(v) : v;
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const s of this.series) { s.x.forEach(v => { x0 = Math.min(x0, tr(v, this.logx)); x1 = Math.max(x1, tr(v, this.logx)); }); s.y.forEach(v => { y0 = Math.min(y0, tr(v, this.logy)); y1 = Math.max(y1, tr(v, this.logy)); }); }
    for (const h of this.hlines) { y0 = Math.min(y0, tr(h.y, this.logy)); y1 = Math.max(y1, tr(h.y, this.logy)); }
    const xp = (x1 - x0) * (this.logx ? 0 : 0.04) || 0.5, yp = (y1 - y0) * 0.06 || 1;
    x0 -= xp; x1 += xp; y0 -= yp; y1 += yp;
    const X = v => m.l + (tr(v, this.logx) - x0) / (x1 - x0) * (W - m.l - m.r), Y = v => H - m.b - (tr(v, this.logy) - y0) / (y1 - y0) * (H - m.t - m.b);
    const ax = svgEl("g", { class: "ax" });
    const ticks = (lo, hi, log) => { if (log) { const a = Math.ceil(lo), b = Math.floor(hi), o = []; for (let k = a; k <= b; k++) o.push(Math.pow(10, k)); return o; } return niceTicksX(lo, hi); };
    const lab = v => Math.abs(v) >= 1000 || (Math.abs(v) < 0.01 && v !== 0) ? v.toExponential(0).replace("e+", "e") : String(+v.toPrecision(3));
    for (const v of ticks(y0, y1, this.logy)) { svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: "gridline", "stroke-width": 1 })); const t = svgEl("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }); t.textContent = lab(v).replace("-", "−"); ax.append(t); }
    for (const v of ticks(x0, x1, this.logx)) { svg.append(svgEl("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, class: "gridline", "stroke-width": 1 })); const t = svgEl("text", { x: X(v), y: H - m.b + 16, "text-anchor": "middle" }); t.textContent = lab(v).replace("-", "−"); ax.append(t); }
    ax.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b }), svgEl("line", { x1: m.l, x2: m.l, y1: m.t, y2: H - m.b }));
    const xl = svgEl("text", { x: (m.l + W - m.r) / 2, y: H - 4, "text-anchor": "middle", class: "axlabel" }); xl.textContent = this.xlabel;
    const yl = svgEl("text", { transform: `translate(12 ${(m.t + H - m.b) / 2}) rotate(-90)`, "text-anchor": "middle", class: "axlabel" }); yl.textContent = this.ylabel;
    svg.append(ax, xl, yl);
    for (const h of this.hlines) svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(h.y), y2: Y(h.y), stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "3 3" }));
    for (const v of this.vlines) svg.append(svgEl("line", { x1: X(v.x), x2: X(v.x), y1: m.t, y2: H - m.b, stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "3 3" }));
    for (const s of this.series) {
      if (s.lines !== false) { let d = ""; s.x.forEach((x, i) => { d += (i ? "L" : "M") + X(x).toFixed(1) + " " + Y(s.y[i]).toFixed(1); }); svg.append(svgEl("path", { d, fill: "none", stroke: s.color, "stroke-width": s.width ?? 2.2, "stroke-dasharray": s.dash || "none", "stroke-linejoin": "round" })); }
      if (s.marker) s.x.forEach((x, i) => svg.append(mark(s.marker, X(x), Y(s.y[i]), s.r ?? 4.5, s.color, "var(--surface)", !!s.hollow)));
      if (s.flags) s.x.forEach((x, i) => { if (s.flags[i]) { const t = svgEl("text", { x: X(x), y: Y(s.y[i]) - 9, "text-anchor": "middle", fill: "var(--ink)", "font-size": 15, "font-weight": 700 }); t.textContent = "✕"; svg.append(t); } });
    }
    const hit = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" });
    hit.addEventListener("pointermove", ev => {
      const r = svg.getBoundingClientRect(), px = ev.clientX - r.left;
      const xv = x0 + (px - m.l) / (W - m.l - m.r) * (x1 - x0), xr = this.logx ? Math.pow(10, xv) : xv;
      const rows = this.series.map(s => { let bi = 0; s.x.forEach((x, i) => { if (Math.abs(tr(x, this.logx) - xv) < Math.abs(tr(s.x[bi], this.logx) - xv)) bi = i; }); return `${s.name.split(" (")[0]}: ${fmt(s.y[bi], 3)} at ${this.xfmt(s.x[bi])}`; });
      this.tt.textContent = rows.join(" • "); this.tt.style.display = "block";
      const w = this.tt.offsetWidth; this.tt.style.left = Math.max(0, Math.min(px + 12, W - w)) + "px"; this.tt.style.top = Math.max(0, ev.clientY - r.top - 40) + "px";
    });
    hit.addEventListener("pointerleave", () => { this.tt.style.display = "none"; });
    svg.append(hit);
  }
  destroy() { this.ro.disconnect(); this.root.remove(); }
}
function niceTicksX(lo, hi) { const t = niceTicks(lo, hi, 5); return t.filter(v => v >= lo - 1e-9 && v <= hi + 1e-9); }
export { MARKS };
