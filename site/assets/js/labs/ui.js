// Shared UI helpers for the laboratories: accessible sliders, readouts, live charts, status chips.
import { el, fmt, getJSON } from "../common.js";
import { XYChart } from "../chart.js";

let UID = 0;
export const uid = p => `${p}-${++UID}`;

/** A labelled range input with a live <output>; calls onInput(value) on every change and returns { input, set }. */
export function slider(parent, { label, min, max, step, value, digits = 2, unit = "", onInput, log = false, hint }) {
  const id = uid("sl"), box = el("div", { class: "sl" });
  const lab = el("label", { for: id }), out = el("output", { for: id, class: "val" });
  lab.append(label + " ", out);
  const toVal = x => (log ? 10 ** x : x), toPos = v => (log ? Math.log10(v) : v);
  const input = el("input", { type: "range", id, min: toPos(min), max: toPos(max), step: log ? "any" : step, value: toPos(value) });
  const show = () => { out.textContent = `${fmt(toVal(+input.value), digits)}${unit ? " " + unit : ""}`; };
  input.addEventListener("input", () => { show(); onInput(toVal(+input.value)); });
  box.append(lab, input);
  if (hint) box.append(el("span", { class: "small muted", text: hint }));
  parent.append(box); show();
  return { input, get: () => toVal(+input.value), set: v => { input.value = toPos(v); show(); } };
}

/** Wraps XYChart so that live updates are cheap: the data table is only built when the <details> is opened. */
export class Live {
  constructor(parent, opts) {
    this.chart = new XYChart(parent, opts);
    const c = this.chart;
    c.details.querySelector(".table-scroll")?.remove();
    this.dirty = true;
    c.details.addEventListener("toggle", () => { if (c.details.open && this.dirty) this.fillTable(); });
  }
  fillTable() { const c = this.chart; c.details.querySelector(".table-scroll")?.remove(); c.buildTable(null); this.dirty = false; }
  set({ series, vlines, hlines, title, summary }) {
    const c = this.chart;
    c.series = series; if (vlines) c.vlines = vlines; if (hlines) c.hlines = hlines;
    if (title) { c.title = title; c.root.querySelector("h3").textContent = title; }
    if (summary) c.svg.setAttribute("aria-label", summary);
    c.legend.replaceChildren(); c.buildLegend(); c.render();
    this.dirty = true; if (c.details.open) this.fillTable();
  }
}

export const chip = (text, cls = "") => el("span", { class: `chip ${cls}`, text });
export const verdict = (ok, yes, no) => el("span", { class: `verdict ${ok ? "ok" : "bad"}`, text: `${ok ? "✔" : "✖"} ${ok ? yes : no}` });
export const row = (...kids) => el("div", { class: "lab-row" }, ...kids);
export const readout = (parent, rows) => {
  const dl = el("dl", { class: "readout" }); parent.append(dl);
  const cells = {};
  for (const [key, name] of rows) { const dd = el("dd", { text: "–" }); dl.append(el("dt", { text: name }), dd); cells[key] = dd; }
  return cells;
};
export const labShell = (host, { title, kind }) => {
  host.classList.add("lab");
  const controls = el("div", { class: "lab-controls", role: "group", "aria-label": `${title}: controls` });
  const view = el("div", { class: "lab-view" });
  host.append(el("h2", { class: "lab-title", text: title }), el("p", { class: "lab-kind" }, el("span", { class: `chip ${kind === "analytic" ? "an" : "pre"}`, text: kind === "analytic" ? "ANALYTIC · computed live in your browser" : "PRECOMPUTED · verified simulator" })), el("div", { class: "lab-grid" }, controls, view));
  return { controls, view };
};
export { el, fmt, getJSON, XYChart };
export const loadModel = base => getJSON(base + "data/model.json");
