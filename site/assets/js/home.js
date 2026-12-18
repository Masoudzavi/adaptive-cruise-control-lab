import { $, el, svgEl, getJSON, fmt, initTheme, initFooter, reducedMotion, SERIES, spacingText } from "./common.js";
import { RunView } from "./runview.js";

initTheme(); initFooter();
const T0 = 40, T1 = 68;

function sparkline(f) {
  const W = 340, H = 130, m = { l: 34, r: 8, t: 12, b: 22 };
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Speed of leader and follower in the historical replay. Both fall below zero: the leader reaches a minimum of ${fmt(f.leader_min_speed_mps, 1)} m/s and the follower ${fmt(f.follower_min_speed_mps, 1)} m/s.` });
  const lo = Math.min(...f.vB, ...f.vA) - 4, hi = Math.max(...f.vA) + 2, tmax = f.t[f.t.length - 1];
  const X = t => m.l + t / tmax * (W - m.l - m.r), Y = v => H - m.b - (v - lo) / (hi - lo) * (H - m.t - m.b);
  const txt = (x, y, s_, a = "start", c = "var(--ink)") => { const t = svgEl("text", { x, y, "text-anchor": a, fill: c, "font-size": 11, "font-weight": 600 }); t.textContent = s_; return t; };
  svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(0), y2: Y(0), stroke: "var(--ink-2)", "stroke-width": 1.2, "stroke-dasharray": "3 3" }), txt(m.l - 4, Y(0) + 4, "0", "end", "var(--ink-2)"));
  for (const [arr, s_, w] of [[f.vA, SERIES.leader, 2.4], [f.vB, SERIES.pid_obs, 2.4]]) {
    let d = ""; arr.forEach((v, i) => { d += (i ? "L" : "M") + X(f.t[i]).toFixed(1) + " " + Y(v).toFixed(1); });
    svg.append(svgEl("path", { d, fill: "none", stroke: s_.color, "stroke-width": w, "stroke-dasharray": s_.dash || "none" }));
  }
  const imin = a => a.indexOf(Math.min(...a));
  const il = imin(f.vA), ib = imin(f.vB);
  svg.append(svgEl("circle", { cx: X(f.t[il]), cy: Y(f.vA[il]), r: 5, fill: "var(--surface)", stroke: SERIES.leader.color, "stroke-width": 2.5 }),
             svgEl("rect", { x: X(f.t[ib]) - 5, y: Y(f.vB[ib]) - 5, width: 10, height: 10, fill: SERIES.pid_obs.color, stroke: "var(--surface)", "stroke-width": 2 }));
  svg.append(txt(X(f.t[il]) + 8, Y(f.vA[il]) - 7, `leader min ${fmt(f.leader_min_speed_mps, 1)}`), txt(X(f.t[ib]) + 8, Y(f.vB[ib]) + 16, `follower min ${fmt(f.follower_min_speed_mps, 1)}`));
  svg.append(txt(m.l + 4, m.t + 8, "leader peak " + fmt(f.leader_peak_speed_mps, 1) + " m/s", "start", "var(--ink-2)"), txt(W - m.r, H - 6, "time 0\u2013" + fmt(tmax, 0) + " s", "end", "var(--ink-2)"));
  return svg;
}

async function main() {
  const [idx, run, F] = await Promise.all([getJSON("data/runs/index.json"), getJSON("data/runs/nonlinear__realistic_stop__gap15.json"), getJSON("data/findings.json")]);
  $("#home-banner").append(el("span", { text: "LEVEL 3 · NONLINEAR MODEL" }),
    el("span", { class: "sub", text: `${idx.scenarios.realistic_stop}, desired ${spacingText(run.gap_m, idx.vehicle_length_m)}. Precomputed replay of the excerpt t = ${T0}–${T1} s.` }));
  const view = new RunView($("#home-lane"), {
    label: "home animation", controllers: ["pid_obs", "lqr_obs"], tStart: T0, loop: true, vehicleLength: idx.vehicle_length_m, minGap: idx.min_gap_m,
    view: d => ({ gap_m: d.gap_m }), desiredBumperGap: d => d.gap_m - idx.vehicle_length_m,
  });
  view.setData(run, { tEnd: T1 });
  { const vA = run.leader.vA, t = run.t, i = vA.findIndex((v, k) => k > 0 && v < vA[k - 1] - 1e-9);   // braking onset and rate read from the data
    $("#home-note").textContent = `The leader brakes at ${fmt(vA[i] - vA[i - 1] > 0 ? 0 : (vA[i] - vA[i - 1]) / (t[i] - t[i - 1]), 1)} m/s² (assumed) from t = ${fmt(t[i - 1], 0)} s. Cars are schematic; the scale bar and numbers are exact.`; }
  if (!reducedMotion()) view.play();

  const f1 = F.realistic_stop_pid_vs_lqr, f2 = F.brake_threshold, f3 = F.reversing_leader_replay;
  const card = (...k) => el("article", { class: "card finding" }, ...k);
  const better = f1.lqr_obs.min_bumper_gap_m > f1.pid_obs.min_bumper_gap_m ? "LQR + observer" : "PID";
  const c1 = card(el("h3", { text: "PID vs LQR + observer, realistic stop" }),
    el("div", { class: "big", text: `${fmt(f1.pid_obs.min_bumper_gap_m)} m vs ${fmt(f1.lqr_obs.min_bumper_gap_m)} m` }),
    el("p", { text: `Smallest bumper gap, PID vs LQR + observer (${better} keeps more room). Largest distance error: ${fmt(f1.pid_obs.max_abs_e_m)} m vs ${fmt(f1.lqr_obs.max_abs_e_m)} m. ${Object.values(f1.collision).some(Boolean) ? "At least one collides." : "Neither collides."}` }),
    el("p", { class: "small muted", text: f1.note }));
  const br = c => f2.per_controller[c], fc = f2.forces_at_lowest_command;
  const c2 = card(el("h3", { text: "Where collisions begin" }),
    el("div", { class: "big", text: `${fmt(br("pid_obs").collides_up_to, 4)} · ${fmt(br("lqr_obs").collides_up_to, 4)}` }),
    el("p", { text: `Fraction of the default braking authority at or below which the run collides (PID · LQR + observer), realistic stop, ${fmt(f2.gap_m, 0)} m desired gap. PID: collides at ${fmt(br("pid_obs").collides_up_to, 4)} or less, not at ${fmt(br("pid_obs").no_collision_from, 4)} or more. LQR: collides at ${fmt(br("lqr_obs").collides_up_to, 4)} or less, not at ${fmt(br("lqr_obs").no_collision_from, 4)} or more.` }),
    el("p", { class: "small muted", text: `Found by bisection; the bracket is ${fmt(br("pid_obs").tolerance, 4)} wide. At the lowest command the brake actuator force is ${fmt(fc.actuator_N, 0)} N; the net force at the linearisation speed, after ${fmt(fc.resistance_N, 0)} N of resistance, is ${fmt(fc.net_N, 0)} N (both derived).` }));
  const c3 = card(el("h3", { text: "Historical replay: a reversing leader" }),
    el("div", { class: "big", text: `${fmt(f3.leader_min_speed_mps, 1)} m/s` }),
    el("p", { text: `The original PID script, run as written, drives the leader backwards (follower ${fmt(f3.follower_min_speed_mps, 1)} m/s) because two profile masks overlap (errata ${f3.errata}).` }),
    sparkline(f3), el("p", { class: "small muted", text: "Level 1 replay. Dash-dot grey with a circle: leader speed. Solid blue with a square: follower speed. Dashed line: zero." }));
  $("#findings").append(c1, c2, c3);
}
main().catch(e => { $("#home-note").textContent = "Could not load the data: " + e.message; });
