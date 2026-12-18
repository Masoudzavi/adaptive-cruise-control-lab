// Lane view. Camera follows the follower; horizontal positions are to scale (scale bar); car shapes are schematic.
import { el, svgEl, fmt, interpT, collided, SERIES } from "./common.js";

const NICE = [5, 10, 20, 50, 100, 200, 500, 1000];

export class LaneRow {
  constructor(parent, { id, view, dt, vehicleLength, minGap, desiredBumperGap, eScale, label }) {
    Object.assign(this, { id, view, dt, L: vehicleLength, minGap, desired: desiredBumperGap, eScale });
    const s = SERIES[id];
    this.root = el("div", { class: "lane-row" });
    this.head = el("div", { class: "lane-head" });
    this.name = el("span", { class: "name" });
    const sw = el("span", { class: "sw" }); sw.style.setProperty("--c", s.color);
    if (s.dash) sw.style.borderTopStyle = s.dash === "2 4" ? "dotted" : "dashed";
    this.name.append(sw, label);
    this.read = el("span", { class: "read" });
    this.status = el("span", { class: "status" });
    this.head.append(this.name, this.read, this.status);
    this.stage = el("div", { class: "lane-stage" });
    this.svg = svgEl("svg", { "aria-hidden": "true", focusable: "false" });
    this.scale = el("span", { class: "scale" });
    this.off = el("span", { class: "off" }); this.off.hidden = true;
    this.stage.append(this.svg, this.scale, this.off);
    this.inset = el("div", { class: "inset" });
    this.insetLbl = el("span", { class: "lbl" });
    this.insetSvg = svgEl("svg", { "aria-hidden": "true", focusable: "false", viewBox: "0 0 400 30", preserveAspectRatio: "none" });
    this.inset.append(el("span", { text: `Spacing error e, magnified (\u00B1${eScale} m across):` }), this.insetSvg, this.insetLbl);
    this.root.append(this.head, this.stage, this.inset);
    parent.append(this.root);
    this.build();
    this.ro = new ResizeObserver(() => { this.build(); this.draw(this.t ?? 0); });
    this.ro.observe(this.stage);
  }
  setData(data) { this.data = data; this.build(); }
  build() {
    const w = Math.max(this.stage.clientWidth, 240);
    this.w = w;
    const gapM = this.view.gap_m;
    this.ahead = Math.max(32, 1.5 * (gapM + this.L));       // metres shown ahead of the follower's front bumper
    this.back = Math.max(6, 0.18 * this.ahead);
    this.s = w / (this.ahead + this.back);                   // px per metre
    this.svg.setAttribute("viewBox", `0 0 ${w} 122`);
    // scale bar: nice length close to 130 px
    const target = 130 / this.s;
    this.barM = NICE.reduce((a, b) => Math.abs(b - target) < Math.abs(a - target) ? b : a);
    this.scale.textContent = `${this.barM} m`;
    this.scale.style.left = `${8 + this.barM * this.s + 8}px`;
    this.rebuiltEdge = true;
  }
  car(x, y, len, cls, fill) {
    const g = svgEl("g");
    const body = svgEl("rect", { x: x - len, y: y - 20, width: len, height: 20, rx: 6, class: cls });
    if (fill) body.setAttribute("fill", fill);
    const cab = svgEl("rect", { x: x - len * 0.78, y: y - 31, width: len * 0.5, height: 13, rx: 4, class: cls });
    if (fill) cab.setAttribute("fill", fill);
    const w1 = svgEl("circle", { cx: x - len * 0.78, cy: y, r: 5, class: "wheel" });
    const w2 = svgEl("circle", { cx: x - len * 0.2, cy: y, r: 5, class: "wheel" });
    g.append(body, cab, w1, w2);
    return g;
  }
  draw(t) {
    if (!this.data) return;
    this.t = t;
    const d = this.data, dt = this.dt, s = this.s, X0 = this.back * s, ground = 80;
    // a terminated run is frozen at its terminal sample: nothing is extrapolated after the recorded end
    const tc = Math.min(t, d.end.time_s), over = t >= d.end.time_s - 1e-9, crash = collided(d) && over;
    const xA = interpT(tc, d.t, d.xA), xB = interpT(tc, d.t, d.xB);
    const gap = interpT(tc, d.t, d.bumper_gap), e = interpT(tc, d.t, d.e);
    const svg = this.svg;
    svg.replaceChildren();
    svg.append(svgEl("rect", { x: 0, y: 0, width: this.w, height: 122, class: "lane-sky" }),
               svgEl("rect", { x: 0, y: ground - 4, width: this.w, height: 28, class: "lane-road" }));
    // moving lane marks every 10 m in world coordinates
    const k0 = Math.floor((xB - this.back) / 10), k1 = Math.ceil((xB + this.ahead) / 10);
    for (let k = k0; k <= k1; k++) {
      const px = X0 + (k * 10 - xB) * s;
      svg.append(svgEl("rect", { x: px - 1, y: ground + 8, width: Math.max(4, 3 * s * 0.5), height: 3, class: "lane-mark" }));
    }
    // scale bar
    svg.append(svgEl("line", { x1: 8, x2: 8 + this.barM * s, y1: 112, y2: 112, stroke: "var(--ink-2)", "stroke-width": 2 }),
               svgEl("line", { x1: 8, x2: 8, y1: 107, y2: 117, stroke: "var(--ink-2)", "stroke-width": 2 }),
               svgEl("line", { x1: 8 + this.barM * s, x2: 8 + this.barM * s, y1: 107, y2: 117, stroke: "var(--ink-2)", "stroke-width": 2 }));
    const minLen = 24, len = Math.max(this.L * s, minLen);
    const leaderFront = X0 + (xA - xB) * s;
    // leader (hollow) and follower (filled with the series colour)
    const onScreen = leaderFront - len < this.w;
    if (onScreen) svg.append(this.car(Math.min(leaderFront, this.w + len), ground, len, "car-leader"));
    this.off.hidden = onScreen;
    if (!onScreen) this.off.textContent = `Leader ${fmt(xA - xB - this.L, 0)} m ahead →`;
    svg.append(this.car(X0, ground, len, "car-follower", SERIES[this.id].color));
    const tx = (x, y, txt, anchor = "middle") => { const t = svgEl("text", { x, y, "text-anchor": anchor, fill: "var(--ink)", "font-size": 12, "font-weight": 600 }); t.textContent = txt; return t; };
    if (crash) {   // explicit event marker at the point of contact (follower front bumper meets the leader's rear bumper)
      const cx = X0, cy = ground - 10;
      const star = svgEl("path", { d: `M${cx} ${cy - 16} L${cx + 5} ${cy - 5} L${cx + 16} ${cy} L${cx + 5} ${cy + 5} L${cx} ${cy + 16} L${cx - 5} ${cy + 5} L${cx - 16} ${cy} L${cx - 5} ${cy - 5} Z`, fill: "var(--bad)", stroke: "var(--surface)", "stroke-width": 2 });
      svg.append(star, tx(cx, cy - 22, `collision, t = ${fmt(d.end.time_s, 2)} s`));
    }
    svg.append(tx(X0 - len / 2, ground - 38, "Follower"));
    if (onScreen && leaderFront - len / 2 < this.w - 30) svg.append(tx(leaderFront - len / 2, ground - 38, "Leader"));
    // direction of travel
    svg.append(svgEl("line", { x1: this.w - 112, x2: this.w - 22, y1: 12, y2: 12, stroke: "var(--ink-2)", "stroke-width": 2 }),
               svgEl("path", { d: `M${this.w - 22} 12 l-7 -4 v8 z`, fill: "var(--ink-2)" }));
    svg.append(tx(this.w - 117, 16, "travel", "end"));
    this.read.textContent = `bumper gap ${fmt(gap, 2)} m (desired ${fmt(this.desired, 2)} m = ${fmt(this.view.gap_m, 0)} m spacing)`;
    let st = "", cls = "status";
    if (crash) { st = `✖ collision at ${fmt(d.end.time_s, 2)} s: simulation terminated, state frozen`; cls += " bad"; }
    else if (gap <= 0) { st = "✖ collision (gap ≤ 0)"; cls += " bad"; }
    else if (gap < this.minGap) { st = `▲ closer than ${this.minGap} m`; cls += " warn"; }
    this.status.textContent = st; this.status.className = cls;
    // error inset, own magnified scale
    const R = this.eScale, W = 400, mid = W / 2, ex = mid + Math.max(-R, Math.min(R, e)) / R * (mid - 10);
    const ins = this.insetSvg; ins.replaceChildren();
    ins.append(svgEl("line", { x1: 4, x2: W - 4, y1: 15, y2: 15, stroke: "var(--axis)", "stroke-width": 2 }),
               svgEl("line", { x1: mid, x2: mid, y1: 4, y2: 26, stroke: "var(--ink)", "stroke-width": 2 }),
               svgEl("circle", { cx: ex, cy: 15, r: 6, fill: SERIES[this.id].color, stroke: "var(--surface)", "stroke-width": 2 }));
    const clipped = Math.abs(e) > R ? " (off scale)" : "";
    this.insetLbl.textContent = `${e >= 0 ? "+" : ""}${fmt(e, 2)} m${clipped}`;
    this.root.dataset.gap = fmt(gap, 2);
  }
  destroy() { this.ro.disconnect(); this.root.remove(); }
}
