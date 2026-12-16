// A RunView ties lane rows, charts, scrubber and metrics table to one time cursor.
import { el, fmt, reducedMotion, SERIES } from "./common.js";
import { LaneRow } from "./lane.js";
import { LineChart } from "./chart.js";

const METRICS = [
  ["min_bumper_gap_m", "Minimum bumper gap [m]", 2], ["max_abs_e_m", "Max |e| [m]", 2], ["iae_m_s", "IAE [m·s]", 1],
  ["peak_decel_mps2", "Peak braking [m/s²]", 2], ["time_at_saturation_moving_s", "Time at input limit while moving [s]", 1], ["time_at_saturation_standing_s", "Time at input limit while standing still [s]", 1],
];

export class RunView {
  /** data: {t, leader:{xA,vA}, controllers:{id:{e,u,vB,xB,bumper_gap,metrics}}}; cfg: see callers */
  constructor(root, cfg) {
    this.root = root; this.cfg = cfg; this.speed = 1; this.playing = false; this.time = cfg.tStart ?? 0;
    this.tStart = cfg.tStart ?? 0;
    this.lanes = []; this.charts = [];
    this.laneBox = el("div", { class: "lane-wrap" });
    this.controls = this.makeControls();
    root.append(this.laneBox, this.controls);
    if (cfg.charts) { this.chartBox = el("div", { class: "charts", style: "margin-top:14px" }); root.append(this.chartBox); }
    if (cfg.table) { this.tableBox = el("div", { style: "margin-top:14px" }); root.append(this.tableBox); }
    document.addEventListener("themechange", () => this.refresh());
  }
  makeControls() {
    const c = el("div", { class: "controls" });
    this.playBtn = el("button", { class: "btn", type: "button", "aria-pressed": "false" }, "▶ Play");
    this.playBtn.addEventListener("click", () => this.toggle());
    this.speedSel = el("select", { "aria-label": `Playback speed, ${this.cfg.label ?? "run"}` });
    for (const s of [0.5, 1, 2, 4]) this.speedSel.append(el("option", { value: s, text: `${s}×` }));
    this.speedSel.value = "1";
    this.speedSel.addEventListener("change", () => { this.speed = +this.speedSel.value; });
    this.range = el("input", { type: "range", min: this.tStart, step: "any", value: this.time, "aria-label": `Time cursor, ${this.cfg.label ?? "run"}` });
    this.range.addEventListener("input", () => { this.pause(); this.setTime(+this.range.value); });
    // step="any" so the cursor can land on an exact terminal event time (e.g. a collision at 48.63 s); arrows move in 0.2 s steps
    this.range.addEventListener("keydown", ev => {
      const k = { ArrowLeft: -0.2, ArrowDown: -0.2, ArrowRight: 0.2, ArrowUp: 0.2, PageUp: 2, PageDown: -2 }[ev.key];
      if (k !== undefined) { ev.preventDefault(); this.pause(); this.setTime(+this.range.value + k); }
      else if (ev.key === "Home") { ev.preventDefault(); this.pause(); this.setTime(this.tStart); }
      else if (ev.key === "End") { ev.preventDefault(); this.pause(); this.setTime(this.tEnd); }
    });
    this.readout = el("span", { class: "time", "aria-hidden": "true" });
    const scrub = el("div", { class: "scrub" }, this.range, this.readout);
    c.append(this.playBtn, el("label", {}, "Speed ", this.speedSel), scrub);
    return c;
  }
  setData(data, opts = {}) {
    this.data = data; this.dt = data.t[1] - data.t[0];
    const idsAll = this.cfg.controllers ?? Object.keys(data.controllers);
    // playback ends at the last recorded terminal event of the displayed runs (the horizon when all of them completed)
    const endTimes = idsAll.filter(i => data.controllers[i]).map(i => data.controllers[i].end.time_s);
    this.tEnd = opts.tEnd ?? Math.max(...endTimes);
    this.range.max = this.tEnd; this.range.min = this.tStart;
    if (this.time > this.tEnd || this.time < this.tStart) this.time = this.tStart;
    this.range.value = this.time;
    const ids = this.cfg.controllers ?? Object.keys(data.controllers);
    this.ids = ids.filter(i => data.controllers[i]);
    this.laneBox.replaceChildren(); this.lanes = [];
    const eMax = Math.max(...this.ids.map(i => Math.max(...data.controllers[i].e.map(Math.abs))));
    const eScale = [2, 5, 10, 20, 50].find(v => v >= Math.min(eMax, 50)) ?? 50;
    for (const id of this.ids) {
      const row = new LaneRow(this.laneBox, { id, view: this.cfg.view(data), dt: this.dt, vehicleLength: this.cfg.vehicleLength,
        minGap: this.cfg.minGap, desiredBumperGap: this.cfg.desiredBumperGap(data), eScale, label: SERIES[id].name });
      row.setData({ leader: data.leader, ...data.controllers[id] });
      this.lanes.push(row);
    }
    if (this.cfg.charts) this.buildCharts();
    if (this.cfg.table) this.buildTable();
    this.setTime(this.time);
  }
  buildCharts() {
    this.charts.forEach(c => c.destroy()); this.charts = [];
    const d = this.data, C = d.controllers, tMax = this.tEnd;
    const ser = key => this.ids.map(i => ({ ...SERIES[i], y: C[i][key], t: C[i].t, end: C[i].end }));
    const defs = this.cfg.charts(d, ser);
    for (const def of defs) {
      const ch = new LineChart(this.chartBox, { ...def, dt: this.dt, tMax, onTime: t => { this.pause(); this.setTime(t); } });
      ch.setSeries(def.series, def.refs ?? []);
      this.charts.push(ch);
    }
  }
  buildTable() {
    this.tableBox.replaceChildren();
    const t = el("table");
    t.append(el("caption", { text: this.cfg.tableCaption ?? "Metrics for the whole run (generated)" }));
    const hr = el("tr", {}, el("th", { scope: "col", text: "Metric" }));
    for (const i of this.ids) hr.append(el("th", { scope: "col", text: SERIES[i].name }));
    t.append(el("thead", {}, hr));
    const tb = el("tbody");
    for (const [k, name, dp] of METRICS) {
      const tr = el("tr", {}, el("th", { scope: "row", text: name, style: "font-weight:400;text-align:left" }));
      for (const i of this.ids) tr.append(el("td", { text: fmt(this.data.controllers[i].metrics[k], dp) }));
      tb.append(tr);
    }
    const flag = (k, kt, yes) => {
      const tr = el("tr", {}, el("th", { scope: "row", text: yes, style: "font-weight:400;text-align:left" }));
      for (const i of this.ids) { const m = this.data.controllers[i].metrics; tr.append(el("td", { text: m[k] ? `yes, at ${fmt(m[kt], 1)} s` : "no" })); }
      tb.append(tr);
    };
    flag("collision", "collision_time_s", "Collision (bumper gap ≤ 0)");
    flag("close_gap_flag", "close_gap_time_s", `Closer than ${this.cfg.minGap} m`);
    t.append(tb);
    const wrap = el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": this.cfg.tableCaption ?? "Metrics table" });
    wrap.append(t);
    this.tableBox.append(wrap);
  }
  setTime(t) {
    this.time = Math.min(Math.max(t, this.tStart), this.tEnd);
    this.range.value = this.time;
    this.readout.textContent = `${fmt(this.time, 1)} s`;
    this.range.setAttribute("aria-valuetext", `${fmt(this.time, 1)} seconds`);
    this.lanes.forEach(l => l.draw(this.time));
    this.charts.forEach(c => c.setCursor(this.time));
  }
  refresh() { this.setTime(this.time); this.charts.forEach(c => c.render()); }
  toggle() { this.playing ? this.pause() : this.play(); }
  play() {
    if (this.playing) return;
    this.playing = true; this.playBtn.textContent = "❚❚ Pause"; this.playBtn.setAttribute("aria-pressed", "true");
    if (this.time >= this.tEnd - 1e-6) this.setTime(this.tStart);
    let last = performance.now();
    const step = now => {
      if (!this.playing) return;
      const dtReal = (now - last) / 1000; last = now;
      let t = this.time + dtReal * this.speed;
      if (t >= this.tEnd) t = this.cfg.loop ? this.tStart + (t - this.tEnd) : this.tEnd;
      this.setTime(t);
      if (t >= this.tEnd && !this.cfg.loop) { this.pause(); return; }
      this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
  }
  pause() {
    this.playing = false; cancelAnimationFrame(this.raf);
    this.playBtn.textContent = "▶ Play"; this.playBtn.setAttribute("aria-pressed", "false");
  }
}
export { reducedMotion };
