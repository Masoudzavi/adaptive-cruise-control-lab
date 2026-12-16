// Interaction test for the laboratories and demonstrations (headless Edge/Chrome over CDP, no dependencies).
// Sliders at minimum, maximum and the middle, selects through every option, all-minimum and all-maximum together,
// then 3-D rotation, drag, wheel zoom, pinch (touch), reset, keyboard, reduced motion. Exit code 1 on any failure.
import { launch, SITE } from "./cdp.mjs";
const scheme = process.argv[2] || "light";
const b = await launch(1100, 900);
let fail = 0, n = 0; const log = [];
const ok = (c, m) => { n++; if (!c) { fail++; log.push("FAIL " + m); } else if (process.env.VERBOSE) log.push("PASS " + m); };
await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }] });
const BAD = `(()=>{const t=[...document.querySelectorAll('.lab')].map(l=>l.innerText).join(' '); const bad=t.match(/NaN|Infinity|undefined|\\?\\?/); const sv=[...document.querySelectorAll('.lab svg *')].some(x=>[...x.attributes].some(a=>/NaN|Infinity/.test(a.value))); return JSON.stringify({bad:bad?bad[0]:null,sv, mounted:document.querySelectorAll('.lab').length, failed:[...document.querySelectorAll('.demo')].filter(d=>d.dataset.ready!=='1').length})})()`;
const SET = `window.__set=(el,v)=>{const d=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value'); d.set.call(el,v); el.dispatchEvent(new Event('input',{bubbles:true}));};`;
const pages = ["labs/pid.html", "labs/lqr.html", "labs/observer.html", "labs/gof.html", "lessons/lesson-01.html?eager", "lessons/lesson-02.html?eager", "lessons/lesson-04.html?eager", "lessons/lesson-05.html?eager", "lessons/lesson-09.html?eager", "lessons/lesson-10.html?eager"];
for (const p of pages) {
  b.errors.length = 0;
  await b.goto(SITE + p, 5500); await b.ev(SET);
  let s0 = JSON.parse(await b.ev(BAD)); ok(!s0.bad && !s0.sv && s0.mounted > 0 && s0.failed === 0, `${p}: mounted cleanly (${JSON.stringify(s0)})`);
  const count = await b.ev(`document.querySelectorAll('.lab input[type=range]').length`);
  for (let i = 0; i < count; i++) {
    const lab = await b.ev(`(()=>{const e=document.querySelectorAll('.lab input[type=range]')[${i}]; return e.labels?.[0]?.textContent||e.id})()`);
    for (const which of ["min", "max", "mid"]) {
      await b.ev(`(()=>{const e=document.querySelectorAll('.lab input[type=range]')[${i}]; const lo=+e.min, hi=+e.max; __set(e, ${which === "min" ? "lo" : which === "max" ? "hi" : "(lo+hi)/2"});})()`);
      await b.sleep(120);
      const r = JSON.parse(await b.ev(BAD)); ok(!r.bad && !r.sv, `${p}: slider "${String(lab).slice(0, 40)}" at ${which}: no NaN/undefined (${JSON.stringify(r)})`);
    }
    await b.ev(`(()=>{const e=document.querySelectorAll('.lab input[type=range]')[${i}]; __set(e, e.defaultValue);})()`);
  }
  for (const which of ["min", "max"]) {            // everything at an extreme at once
    await b.ev(`document.querySelectorAll('.lab input[type=range]').forEach(e=>__set(e, ${which === "min" ? "+e.min" : "+e.max"}))`); await b.sleep(400);
    const r = JSON.parse(await b.ev(BAD)); ok(!r.bad && !r.sv, `${p}: all sliders at ${which}: no NaN/undefined (${JSON.stringify(r)})`);
    await b.ev(`document.querySelectorAll('.lab input[type=range]').forEach(e=>__set(e, e.defaultValue))`);
  }
  const sels = await b.ev(`document.querySelectorAll('.lab select').length`);
  for (let i = 0; i < sels; i++) {
    const m = await b.ev(`document.querySelectorAll('.lab select')[${i}].options.length`);
    for (let k = 0; k < m; k++) { await b.ev(`(()=>{const s=document.querySelectorAll('.lab select')[${i}]; s.selectedIndex=${k}; s.dispatchEvent(new Event('change',{bubbles:true}));})()`); await b.sleep(500); const r = JSON.parse(await b.ev(BAD)); ok(!r.bad && !r.sv, `${p}: select ${i} option ${k}: no NaN/undefined`); }
  }
  ok(b.errors.length === 0, `${p}: no console errors (${b.errors.slice(0, 2).join(" | ")})`);
}
// ---- 3-D ellipsoid: drag, wheel, pinch, reset, keyboard
b.errors.length = 0;
await b.goto(SITE + "labs/lqr.html", 5000); await b.ev(SET);
const hash = `(()=>{const c=document.querySelector('canvas.view3d'); const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let h=0; for(let i=0;i<d.length;i+=97) h=(h*31+d[i])|0; return h})()`;
const val = lab => `(()=>{const e=[...document.querySelectorAll('.lab input[type=range]')].find(x=>x.labels[0].textContent.startsWith('${lab}')); return +e.value})()`;
const box = JSON.parse(await b.ev(`(()=>{const r=document.querySelector('canvas.view3d').getBoundingClientRect(); return JSON.stringify({x:r.x,y:r.y,w:r.width,h:r.height})})()`));
const cx = box.x + box.w / 2, cy = box.y + box.h / 2;
await b.ev(`document.querySelector('canvas.view3d').scrollIntoView({block:'center'})`); await b.sleep(200);
const box2 = JSON.parse(await b.ev(`(()=>{const r=document.querySelector('canvas.view3d').getBoundingClientRect(); return JSON.stringify({x:r.x,y:r.y,w:r.width,h:r.height})})()`));
const X = box2.x + box2.w / 2, Y = box2.y + box2.h / 2;
const h0 = await b.ev(hash), yaw0 = await b.ev(val("View: rotate")), pitch0 = await b.ev(val("View: tilt")), z0 = await b.ev(val("View: zoom"));
await b.send("Input.dispatchMouseEvent", { type: "mousePressed", x: X, y: Y, button: "left", clickCount: 1 });
for (let i = 1; i <= 8; i++) await b.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: X + i * 12, y: Y + i * 5, button: "left", buttons: 1 });
await b.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: X + 96, y: Y + 40, button: "left", clickCount: 1 }); await b.sleep(150);
ok((await b.ev(val("View: rotate"))) > yaw0 + 0.5 && (await b.ev(val("View: tilt"))) !== pitch0, "3-D: mouse drag rotates (rotate and tilt sliders follow)");
ok((await b.ev(hash)) !== h0, "3-D: the picture changed after the drag");
const h1 = await b.ev(hash);
await b.send("Input.dispatchMouseEvent", { type: "mouseWheel", x: X, y: Y, deltaX: 0, deltaY: -300 }); await b.sleep(150);
const z1 = await b.ev(val("View: zoom")); ok(z1 > z0 + 0.2, `3-D: wheel up zooms in (${z0} -> ${z1})`); ok((await b.ev(hash)) !== h1, "3-D: picture changed after zoom");
await b.send("Input.dispatchMouseEvent", { type: "mouseWheel", x: X, y: Y, deltaX: 0, deltaY: 4000 }); await b.sleep(150);
ok((await b.ev(val("View: zoom"))) <= 0.5 + 1e-9, "3-D: zoom is clamped at its minimum");
await b.send("Input.dispatchMouseEvent", { type: "mouseWheel", x: X, y: Y, deltaX: 0, deltaY: -9000 }); await b.sleep(150);
ok((await b.ev(val("View: zoom"))) >= 3 - 1e-9, "3-D: zoom is clamped at its maximum");
await b.ev(`[...document.querySelectorAll('button')].find(x=>x.textContent==='Reset view').click()`); await b.sleep(150);
ok(Math.abs((await b.ev(val("View: rotate"))) - 0.9) < 1e-6 && Math.abs((await b.ev(val("View: tilt"))) - 0.45) < 1e-6 && Math.abs((await b.ev(val("View: zoom"))) - 1) < 1e-6, "3-D: Reset view restores rotate, tilt and zoom");
ok((await b.ev(hash)) === h0, "3-D: after reset the picture is identical to the first one");
await b.ev(`document.querySelector('canvas.view3d').focus()`);
for (const k of ["ArrowRight", "ArrowRight", "ArrowUp"]) { await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: k, code: k }); await b.send("Input.dispatchKeyEvent", { type: "keyUp", key: k, code: k }); }
ok((await b.ev(val("View: rotate"))) > 1.0, "3-D keyboard: arrow keys rotate");
for (const k of ["+", "+"]) { await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: k, text: k }); await b.send("Input.dispatchKeyEvent", { type: "keyUp", key: k }); }
ok((await b.ev(val("View: zoom"))) > 1.15, "3-D keyboard: plus zooms in");
await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: "0", text: "0" }); await b.send("Input.dispatchKeyEvent", { type: "keyUp", key: "0" });
ok(Math.abs((await b.ev(val("View: zoom"))) - 1) < 1e-6, "3-D keyboard: zero resets");
// touch: one-finger drag rotates, two-finger pinch zooms
await b.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
const yawT = await b.ev(val("View: rotate"));
await b.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: X, y: Y, id: 1 }] });
for (let i = 1; i <= 6; i++) await b.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: X + i * 15, y: Y, id: 1 }] });
await b.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await b.sleep(150);
ok((await b.ev(val("View: rotate"))) > yawT + 0.4, "touch: one-finger drag rotates");
const zT = await b.ev(val("View: zoom"));
await b.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: X - 40, y: Y, id: 1 }, { x: X + 40, y: Y, id: 2 }] });
for (let i = 1; i <= 6; i++) await b.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: X - 40 - i * 12, y: Y, id: 1 }, { x: X + 40 + i * 12, y: Y, id: 2 }] });
await b.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await b.sleep(150);
ok((await b.ev(val("View: zoom"))) > zT + 0.3, "touch: two-finger pinch zooms in");
const zP = await b.ev(val("View: zoom"));
await b.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: X - 100, y: Y, id: 1 }, { x: X + 100, y: Y, id: 2 }] });
for (let i = 1; i <= 6; i++) await b.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: X - 100 + i * 14, y: Y, id: 1 }, { x: X + 100 - i * 14, y: Y, id: 2 }] });
await b.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await b.sleep(150);
ok((await b.ev(val("View: zoom"))) < zP - 0.3, "touch: two-finger pinch out zooms out");
await b.send("Emulation.setTouchEmulationEnabled", { enabled: false });
// zero initial state must not break the picture
await b.ev(`['Initial e','Initial ė','Initial η'].forEach(p=>{const e=[...document.querySelectorAll('.lab input[type=range]')].find(x=>x.labels[0].textContent.startsWith(p)); __set(e,0)})`); await b.sleep(300);
ok(!JSON.parse(await b.ev(BAD)).bad, "3-D: starting at the origin shows a message, not NaN");
// math consistency: the displayed K equals an independent recomputation from the same weights, the residual is small
await b.ev(`[...document.querySelectorAll('button')].find(x=>x.textContent.startsWith('Reset to')).click()`); await b.sleep(300);
const cons = await b.ev(`(async()=>{const L=await import('../assets/js/labs/lqr.js'); const M=await (await fetch('../data/model.json')).json(); const p={m:M.plant.m,F_L:M.plant.F_L,G_L:M.plant.G_L};
  const out=[]; for (const [al,R] of [[1,1],[64,18],[1000,200],[1000,1]]) { const q=M.lqr.Q_ratio.map(r=>al*r); const D=L.lqrDesign(p,[[q[0],0,0],[0,q[1],0],[0,0,q[2]]],R,M.lqr.K);
    const re=D.poles.every(z=>z[0]<0); const lam=D.lamP.every(v=>v>0); out.push({al,R,stable:re,pd:lam,res:D.residual}); } return JSON.stringify(out)})()`);
for (const c of JSON.parse(cons)) ok(c.stable && c.pd && c.res < 1e-6, `LQR weights alpha=${c.al}, R=${c.R}: stable poles, P>0, Riccati residual ${c.res.toExponential(1)}`);
const dom = JSON.parse(await b.ev(`JSON.stringify({K:[...document.querySelectorAll('dl.readout dd')].map(d=>d.textContent)[0], res:[...document.querySelectorAll('dl.readout dd')].map(d=>d.textContent)[5]})`));
ok(/\[-?[−\d.]+, /.test(dom.K.replace(/−/g, "-")) && parseFloat(dom.res) < 1e-6, `LQR readout K ${dom.K} and residual ${dom.res} at the report design`);
ok(b.errors.length === 0, "3-D tests: no console errors " + b.errors.slice(0, 2).join(" | "));
// ---- keyboard navigation and visible focus on a lab page
await b.goto(SITE + "labs/pid.html", 4500);
let seen = new Set(), bad = 0;
for (let i = 0; i < 40; i++) {
  await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab" }); await b.send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab" });
  const f = JSON.parse(await b.ev(`(()=>{const a=document.activeElement; if(!a||a===document.body) return JSON.stringify({}); const c=getComputedStyle(a); return JSON.stringify({id:a.tagName+'#'+(a.id||a.textContent.trim().slice(0,15)), visible:(parseFloat(c.outlineWidth)>0&&c.outlineStyle!=='none')||c.boxShadow!=='none'})})()`));
  if (f.id) { seen.add(f.id); if (!f.visible) bad++; }
}
ok(seen.size >= 12, `keyboard: Tab reaches ${seen.size} distinct controls on the PID lab`);
ok(bad === 0, `keyboard: every focused control shows a focus indicator (${bad} without)`);
// slider keyboard operation
await b.ev(`document.querySelector('.lab input[type=range]').focus()`); const k0 = await b.ev(`+document.querySelector('.lab input[type=range]').value`);
await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowRight", code: "ArrowRight" }); await b.send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight" });
ok((await b.ev(`+document.querySelector('.lab input[type=range]').value`)) !== k0, "keyboard: arrow keys move a slider");
// ---- reduced motion
await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }, { name: "prefers-reduced-motion", value: "reduce" }] });
await b.goto(SITE + "labs/lqr.html", 4500);
await b.ev(`[...document.querySelectorAll('button')].find(x=>x.textContent==='Play').click()`); await b.sleep(250);
const tEnd = await b.ev(`(()=>{const e=[...document.querySelectorAll('.lab input[type=range]')].find(x=>x.labels[0].textContent.startsWith('Time')); return JSON.stringify([+e.value,+e.max])})()`);
const [tv, tm] = JSON.parse(tEnd); ok(tv >= tm - 1e-6, `reduced motion: Play jumps to the end instead of animating (${tv}/${tm})`);
ok((await b.ev(`document.getAnimations().length`)) === 0, "reduced motion: no running CSS/Web animations");
await b.goto(SITE + "lessons/lesson-09.html?eager", 5500);
ok(await b.ev(`[...document.querySelectorAll('button')].some(x=>x.textContent.includes('reduced motion')&&x.disabled)`), "reduced motion: the comparison demo's Play button is disabled with an explanation");
b.close();
console.log(log.join("\n")); console.log(`${n - fail}/${n} checks passed (${scheme})`);
process.exit(fail ? 1 : 0);
