import { $, el, svgEl, getJSON, fmt, initTheme, initFooter, reducedMotion, SERIES } from "./common.js";
import { RunView } from "./runview.js";

initTheme(); initFooter();
const T0 = 40, T1 = 68;

function sparkline(f) {
  const W = 300, H = 70, svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Speed of leader and follower in the historical replay: both fall below zero (minimum ${fmt(f.leader_min_speed_mps, 1)} and ${fmt(f.follower_min_speed_mps, 1)} m/s).` });
  const lo = Math.min(...f.vB, ...f.vA), hi = Math.max(...f.vA), tmax = f.t[f.t.length - 1];
  const X = t => 4 + t / tmax * (W - 8), Y = v => H - 4 - (v - lo) / (hi - lo) * (H - 8);
  svg.append(svgEl("line", { x1: 4, x2: W - 4, y1: Y(0), y2: Y(0), stroke: "var(--axis)", "stroke-width": 1 }));
  for (const [arr, s] of [[f.vA, SERIES.leader], [f.vB, SERIES.pid_obs]]) {
    let d = ""; arr.forEach((v, i) => { d += (i ? "L" : "M") + X(f.t[i]).toFixed(1) + " " + Y(v).toFixed(1); });
    svg.append(svgEl("path", { d, fill: "none", stroke: s.color, "stroke-width": 2.2, "stroke-dasharray": s.dash || "none" }));
  }
  return svg;
}

async function main() {
  const [idx, run, F] = await Promise.all([getJSON("data/runs/index.json"), getJSON("data/runs/nonlinear__realistic_stop__gap15.json"), getJSON("data/findings.json")]);
  $("#home-banner").append(el("span", { text: "LEVEL 3 · NONLINEAR MODEL" }),
    el("span", { class: "sub", text: `${idx.scenarios.realistic_stop}, desired gap ${run.gap_m} m. Precomputed replay of the excerpt t = ${T0}–${T1} s.` }));
  const view = new RunView($("#home-lane"), {
    label: "home animation", controllers: ["pid_obs", "lqr_obs"], tStart: T0, loop: true, vehicleLength: idx.vehicle_length_m, minGap: idx.min_gap_m,
    view: d => ({ gap_m: d.gap_m }), desiredBumperGap: d => d.gap_m - idx.vehicle_length_m,
  });
  view.setData(run, { tEnd: T1 });
  $("#home-note").textContent = "The leader brakes at −3 m/s² (assumed) from t = 45 s. Cars are schematic; the scale bar and numbers are exact.";
  if (!reducedMotion()) view.play();

  const f1 = F.realistic_stop_pid_vs_lqr, f2 = F.brake_threshold, f3 = F.reversing_leader_replay;
  const card = (...k) => el("article", { class: "card finding" }, ...k);
  const better = f1.lqr_obs.min_bumper_gap_m > f1.pid_obs.min_bumper_gap_m ? "LQR + observer" : "PID";
  const c1 = card(el("h3", { text: "PID vs LQR + observer, realistic stop" }),
    el("div", { class: "big", text: `${fmt(f1.pid_obs.min_bumper_gap_m)} m vs ${fmt(f1.lqr_obs.min_bumper_gap_m)} m` }),
    el("p", { text: `Smallest bumper gap, PID vs LQR + observer (${better} keeps more room). Largest distance error: ${fmt(f1.pid_obs.max_abs_e_m)} m vs ${fmt(f1.lqr_obs.max_abs_e_m)} m. ${Object.values(f1.collision).some(Boolean) ? "At least one collides." : "Neither collides."}` }),
    el("p", { class: "small muted", text: f1.note }));
  const mid = c => ((f2.per_controller[c].collides_up_to + f2.per_controller[c].no_collision_from) / 2) * 100;
  const c2 = card(el("h3", { text: "Where collisions begin" }),
    el("div", { class: "big", text: `${fmt(mid("pid_obs"), 1)}% / ${fmt(mid("lqr_obs"), 1)}%` }),
    el("p", { text: "of the default braking authority is the level below which the run collides (PID / LQR + observer), for the realistic stop at a 15 m desired gap." }),
    el("p", { class: "small muted", text: `Found by bisection, resolution ${fmt(f2.per_controller.pid_obs.tolerance * 100, 2)} percentage points. The default braking force at the lowest command is the derived −5617 N.` }));
  const c3 = card(el("h3", { text: "Historical replay: a reversing leader" }),
    el("div", { class: "big", text: `${fmt(f3.leader_min_speed_mps, 1)} m/s` }),
    el("p", { text: `The original PID script, run as written, drives the leader backwards (follower ${fmt(f3.follower_min_speed_mps, 1)} m/s) because two profile masks overlap (errata ${f3.errata}).` }),
    sparkline(f3), el("p", { class: "small muted", text: "Level 1 replay. Dashed: leader speed; solid: follower speed." }));
  $("#findings").append(c1, c2, c3);
}
main().catch(e => { $("#home-note").textContent = "Could not load the data: " + e.message; });
