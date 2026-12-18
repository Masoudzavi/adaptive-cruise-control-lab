// Exports the homepage hero as a sharp static image for the README: node scripts/p3h_hero.mjs
// Renders site/index.html in headless Chrome or Edge at a README-friendly width and captures the hero band at twice the pixel density.
import fs from "node:fs";
import { launch, SITE } from "../tests/browser/cdp.mjs";

const WIDTH = 1100;
const b = await launch(WIDTH, 900);
try {
  await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }, { name: "prefers-reduced-motion", value: "reduce" }] });
  await b.goto(SITE + "index.html", 5500);
  // keep the identity of the hero (title, question, laboratory visual); drop the long explanatory note and the author card, which the README says in its own words
  await b.ev(`document.querySelectorAll('#terms,.author').forEach(e=>e.style.display='none')`);
  await b.sleep(400);
  const r = await b.ev(`(()=>{const e=document.querySelector('.hero-band'),q=e.getBoundingClientRect(),c=document.querySelector('.hero-copy').getBoundingClientRect(),v=document.querySelector('.hero-visual').getBoundingClientRect();
    const bottom=Math.max(c.bottom,v.bottom)+36;return JSON.stringify({x:q.left,y:q.top+scrollY,w:q.width,h:Math.ceil(bottom-q.top)})})()`);
  const q = JSON.parse(r);
  const s = await b.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: q.x, y: q.y, width: q.w, height: q.h, scale: 2 } });
  fs.mkdirSync("docs/assets", { recursive: true });
  fs.writeFileSync("docs/assets/hero.png", Buffer.from(s.result.data, "base64"));
  console.log(`hero.png ${q.w * 2} x ${q.h * 2}; page errors: ${b.errors.length}`);
} finally { b.close(); }
