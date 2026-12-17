import { $, el, getJSON, fmt, initTheme, initFooter, SERIES, spacingText, K } from "./common.js";
import { XYChart } from "./chart.js";
initTheme(); initFooter();
const [rows, idx, W] = await Promise.all([getJSON("data/robustness.json"), getJSON("data/runs/index.json"), getJSON("data/whatif.json")]);
const L = idx.vehicle_length_m;
const sel = { scn: $("#r-scn"), gap: $("#r-gap"), met: $("#r-met") };
for (const s of ["realistic_stop", "realistic_rolling"]) sel.scn.append(el("option", { value: s, text: idx.scenarios[s] }));
for (const [k, v] of Object.entries(idx.gaps)) sel.gap.append(el("option", { value: k, text: spacingText(v, L) }));
const MET = { worst_min_bumper_gap_m: "Worst minimum bumper gap [m]", worst_max_abs_e_m: "Worst max |e| [m]", mean_iae_m_s: "Mean IAE [m·s]" };
for (const [k, v] of Object.entries(MET)) sel.met.append(el("option", { value: k, text: v }));
sel.gap.value = "gap15";
const STY = { pid_obs: { ...SERIES.pid_obs, marker: "circle" }, lqr_obs: { ...SERIES.lqr_obs, marker: "square" } };
const NOM_X = { mass: 1, drag: 1, noise: 0, actuator_delay: 0, braking: 1 };
const PAN = [["mass", "Mass scale"], ["drag", "Drag (Cd) scale"], ["noise", `Gap noise σ [m] (worst of ${K.noise_seeds} seeds)`], ["actuator_delay", "Loop delay [s] (sensor or actuator)"], ["braking", "Brake gain scale (1 = default)"]];
let charts = [];
function draw() {
  charts.forEach(c => c.destroy()); charts = [];
  const metric = sel.met.value, box = $("#r-charts"); box.replaceChildren();
  for (const [cat, xl] of PAN) {
    const series = ["pid_obs", "lqr_obs"].map(c => {
      const nom = rows.find(r => r.category === "nominal" && r.scenario === sel.scn.value && r.gap === sel.gap.value && r.controller === c);
      const pts = [{ x: NOM_X[cat], y: nom[metric], col: nom.collisions > 0 }, ...rows.filter(r => r.category === cat && r.scenario === sel.scn.value && r.gap === sel.gap.value && r.controller === c).map(r => ({ x: r.value, y: r[metric], col: r.collisions > 0 }))].sort((a, b) => a.x - b.x);
      return { name: SERIES[c].name, color: STY[c].color, dash: STY[c].dash, marker: STY[c].marker, x: pts.map(p => p.x), y: pts.map(p => p.y), flags: pts.map(p => p.col) };
    });
    const ch = new XYChart(box, { title: xl, xlabel: xl, ylabel: MET[metric], series, height: 230, summary: `${MET[metric]} against ${xl}, both controllers; crosses mark runs with a collision.`,
      note: cat === "braking" ? `Report case (−${K.brake_torque_nm} N·m at an assumed ${K.wheel_radius_m} m wheel radius) sits at scale ${+W.states.report_brake_scale.toFixed(4)}.` : (cat === "actuator_delay" ? "Sensor delay and actuator delay give identical trajectories here because the observer is fed the commanded input; an observer fed the applied input would differ." : null) });
    ch.render(); charts.push(ch);
  }
  // collisions summary table
  const t = $("#r-table"); t.replaceChildren();
  t.append(el("caption", { text: "Collisions (bumper gap ≤ 0) in the selected scenario and spacing" }), el("thead", {}, el("tr", {}, ...["Case", "Value", "PID", "LQR + observer"].map(h => el("th", { scope: "col", text: h })))));
  const tb = el("tbody");
  const sub = rows.filter(r => r.scenario === sel.scn.value && r.gap === sel.gap.value);
  const keys = [...new Set(sub.map(r => r.category + "|" + r.param + "|" + r.value))];
  for (const k of keys) {
    const [cat, par, val] = k.split("|"), g = c => sub.find(r => r.category === cat && r.param === par && String(r.value) === val && r.controller === c);
    const cell = c => { const r = g(c); return r.collisions > 0 ? `✕ ${r.collisions}/${r.n_runs} runs, min gap ${fmt(r.worst_min_bumper_gap_m, 2)} m` : `none, min gap ${fmt(r.worst_min_bumper_gap_m, 2)} m`; };
    tb.append(el("tr", {}, el("th", { scope: "row", text: cat === "nominal" ? "nominal" : (cat.endsWith("_delay") ? `${cat.replace("_", " ")} (${par})` : par), style: "font-weight:400;text-align:left;white-space:normal" }), el("td", { text: cat === "nominal" ? "" : String(+(+val).toFixed(4)) }), el("td", { text: cell("pid_obs") }), el("td", { text: cell("lqr_obs") })));
  }
  t.append(tb);
}
for (const s of Object.values(sel)) s.addEventListener("change", draw);
draw();
