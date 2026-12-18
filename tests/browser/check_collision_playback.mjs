// Browser test: every what-if collision case must (1) show its terminal sample, (2) report the collision at the recorded time,
// (3) freeze afterwards instead of extrapolating, and (4) never show the stopped-run message. Exit code 1 on failure.
import fs from "node:fs";
import { launch, SITE } from "./cdp.mjs";
const W = JSON.parse(fs.readFileSync(new URL("../../site/data/whatif.json", import.meta.url), "utf8"));
const cases = [];
for (const v of W.variants) for (const [c, d] of Object.entries(v.controllers)) if (d.end.reason === "collision") cases.push({ param: v.param, value: v.value, c, end: d.end, last_gap: d.bumper_gap.at(-1), last_t: d.t.at(-1) });
const b = await launch(1100, 900);
let fail = 0; const report = [];
const ok = (cond, msg) => { report.push((cond ? "PASS " : "FAIL ") + msg); if (!cond) fail++; };
await b.goto(SITE + "lab.html");
const params = { brake_scale: "r-brake_scale", loop_delay_s: "r-loop_delay_s", noise_sigma_m: "r-noise_sigma_m" };
const byVariant = new Map();
for (const k of cases) byVariant.set(`${k.param}|${k.value}`, k);
for (const v of new Set(cases.map(k => `${k.param}|${k.value}`))) {
  const [param, value] = v.split("|"); const idx = W.states[param].findIndex(x => String(x) === value);
  await b.ev(`(()=>{const r=document.getElementById('${params[param]}'); r.value=${idx}; r.dispatchEvent(new Event('input',{bubbles:true}));})()`);
  await b.sleep(900);
  for (const k of cases.filter(x => x.param === param && String(x.value) === value)) {
    ok(Math.abs(k.last_t - k.end.time_s) < 1e-6, `${param}=${value} ${k.c}: last exported sample is the collision sample (${k.last_t} s vs event ${k.end.time_s} s)`);
    ok(k.last_gap <= 0, `${param}=${value} ${k.c}: terminal gap ${k.last_gap} m is <= 0`);
  }
  const probe = async t => b.ev(`(()=>{const s=document.querySelector('input[aria-label^="Time cursor"]'); s.value=${t}; s.dispatchEvent(new Event('input',{bubbles:true}));
     return JSON.stringify({rows:[...document.querySelectorAll('.lane-row')].map(r=>({name:r.querySelector('.name').textContent,read:r.querySelector('.read').textContent,status:r.querySelector('.status').textContent})),
     notes:[...document.querySelectorAll('.chart .note')].map(n=>n.textContent), crossMarks:document.querySelectorAll('.chart svg path[stroke="var(--bad)"]').length, cursor:s.value, max:s.max})})()`);
  const first = Math.min(...cases.filter(x => x.param === param && String(x.value) === value).map(x => x.end.time_s));
  const before = JSON.parse(await probe(first - 1.0)); const at = JSON.parse(await probe(first)); const after = JSON.parse(await probe(Math.min(first + 5, +at.max)));
  ok(before.rows.every(r => !/collision at/.test(r.status)) || cases.some(x => x.param === param && String(x.value) === value && x.end.time_s < first), `${param}=${value}: no collision shown 1 s before the first event`);
  const hit = cases.filter(x => x.param === param && String(x.value) === value);
  for (const k of hit) {
    const row = at.rows.find(r => r.name.startsWith(k.c === "pid_obs" ? "PID" : "LQR")); const row2 = after.rows.find(r => r.name.startsWith(k.c === "pid_obs" ? "PID" : "LQR"));
    if (k.end.time_s <= first + 1e-6) ok(/collision at/.test(row.status), `${param}=${value} ${k.c}: lane shows the collision at t=${first}: "${row.status}"`);
    ok(/collision at/.test(row2.status) && row2.read === (at.rows.find(r => r.name === row.name && k.end.time_s <= first + 1e-6) ?? row2).read || k.end.time_s > first + 1e-6, `${param}=${value} ${k.c}: state stays frozen after the event ("${row2.read}")`);
  }
  ok(after.notes.every(n => !/end at rest/.test(n)) && after.notes.some(n => /Collision:/.test(n)), `${param}=${value}: chart note reports the collision and never claims standstill`);
  ok(after.crossMarks >= hit.length, `${param}=${value}: >= ${hit.length} collision markers drawn on the charts (${after.crossMarks})`);
}
ok(b.errors.length === 0, `no console errors (${b.errors.join(" | ")})`);
// negative control: nominal braking must show no collision anywhere
await b.ev(`(()=>{const r=document.getElementById('r-brake_scale'); r.value=0; r.dispatchEvent(new Event('input',{bubbles:true}));})()`); await b.sleep(900);
const nom = JSON.parse(await b.ev(`(()=>{const s=document.querySelector('input[aria-label^="Time cursor"]'); s.value=s.max; s.dispatchEvent(new Event('input',{bubbles:true})); return JSON.stringify([...document.querySelectorAll('.lane-row .status')].map(x=>x.textContent))})()`));
ok(nom.every(t => !/collision/.test(t)), `negative control: nominal braking shows no collision (${JSON.stringify(nom)})`);
console.log(report.join("\n")); console.log(`${cases.length} collision cases checked, ${fail} failures`);
b.close(); process.exit(fail ? 1 : 0);
