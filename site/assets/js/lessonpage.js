// Lesson and lab pages: mounts the demonstrations named in the page (<div class="demo" data-demo="...">) and the generated figures.
import { $, initTheme, initFooter, gapDef } from "./common.js";
initTheme(); initFooter("../");
const base = document.querySelector("[data-base]")?.dataset.base ?? "";
const gd = $("#gap-def"); if (gd) gd.textContent = gapDef(gd.dataset.len);
const DEMOS = {
  geometry: async h => (await import("./labs/demos.js")).mountGeometry(h, { base }),
  force: async h => (await import("./labs/demos.js")).mountForce(h, { base }),
  aw: async h => (await import("./labs/demos.js")).mountAW(h, { base }),
  sweep: async h => (await import("./labs/demos.js")).mountSweep(h, { base }),
  fair: async h => (await import("./labs/demos.js")).mountFair(h, { base }),
  delay: async h => (await import("./labs/demos.js")).mountDelay(h, { base }),
  compare: async h => (await import("./labs/demos.js")).mountCompare(h, { base }),
  robust: async h => (await import("./labs/demos.js")).mountRobust(h, { base }),
  pid: async h => (await import("./labs/pid.js")).mountPID(h, { base }),
  lqr: async h => (await import("./labs/lqr.js")).mountLQR(h, { base }),
  observer: async h => (await import("./labs/observer.js")).mountObserver(h, { base }),
  gof: async h => (await import("./labs/gof.js")).mountGoF(h, { base }),
};
// mount lazily: a demonstration is built when it is about to scroll into view, so a long lesson loads quickly
const io = "IntersectionObserver" in window ? new IntersectionObserver((es, o) => { for (const e of es) if (e.isIntersecting) { o.unobserve(e.target); mount(e.target); } }, { rootMargin: "400px" }) : null;
async function mount(h) {
  const k = h.dataset.demo;
  h.replaceChildren();
  try { if (!DEMOS[k]) throw new Error(`unknown demonstration ${k}`); await DEMOS[k](h); h.dataset.ready = "1"; }
  catch (err) { h.append(Object.assign(document.createElement("p"), { className: "note", textContent: `This demonstration could not start: ${err.message}` })); console.error(err); h.dataset.ready = "error"; }
}
for (const h of document.querySelectorAll(".demo[data-demo]")) (io ? io.observe(h) : mount(h));
if (new URLSearchParams(location.search).has("eager")) for (const h of document.querySelectorAll(".demo[data-demo]")) { io?.unobserve(h); if (!h.dataset.ready) mount(h); }
const { mountFigure } = await import("./figures.js");
for (const f of document.querySelectorAll("[data-figure]")) { const host = document.createElement("div"); f.append(host); await mountFigure(host, f.dataset.figure); }
