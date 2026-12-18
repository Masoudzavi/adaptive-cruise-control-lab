import { spawnSync as __spawnSync } from "node:child_process";
import { spawn } from "node:child_process";
import fs from "node:fs";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const ROOT = "file:///C:/dev/adaptive-cruise-control-lab/site/";
const axeSrc = fs.readFileSync("C:/dev/adaptive-cruise-control-lab/.devtools/axe.min.js", "utf8");
const pages=[];
const widths = (process.argv[3] || "1440,390").split(",").map(Number);
const schemes = (process.argv[4] || "light,dark").split(",");
const shots = process.argv[5] === "shots";
const port = 9333 + Math.floor(Math.random() * 300);
const prof = "C:/dev/adaptive-cruise-control-lab/.devtools/edge_tf_" + port;
const proc = spawn(EDGE, ["--headless=new", "--disable-gpu", "--no-first-run", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "--allow-file-access-from-files", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let targets;
for (let i = 0; i < 50; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); if (targets.length) break; } catch { } await sleep(300); }
const page = targets.find(t => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener("open", r));
let id = 0; const pending = new Map(); const errs = [];
ws.addEventListener("message", ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } else if (m.method === "Runtime.exceptionThrown") errs.push(m.params.exceptionDetails.exception?.description?.slice(0, 200) || m.params.exceptionDetails.text); else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") errs.push("console.error: " + m.params.args.map(a => a.value || a.description).join(" ").slice(0, 200)); else if (m.method === "Log.entryAdded" && m.params.entry.level === "error") errs.push("log: " + m.params.entry.text + " " + (m.params.entry.url || "")); });
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); return r.result?.result?.value ?? r.result?.exceptionDetails?.text; };
await send("Runtime.enable"); await send("Page.enable"); await send("Log.enable");


for (const sc of ["light","dark"]) for (const pg of ["index.html","gallery.html"]) {
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: sc }] });
  await send("Page.navigate", { url: ROOT + pg }); await sleep(2500);
  console.log(sc, pg, await ev(`(()=>{document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager');const vis=i=>{const b=i.getBoundingClientRect();return getComputedStyle(i).display!=='none'&&b.width>0};const imgs=[...document.querySelectorAll('img.only-light,img.only-dark')];const cards=new Set(imgs.map(i=>i.parentElement));let bad=0;cards.forEach(c=>{const v=[...c.querySelectorAll('img')].filter(vis);if(v.length!==1)bad++});return JSON.stringify({pairs:cards.size,notExactlyOneVisible:bad,visibleLight:imgs.filter(i=>vis(i)&&i.classList.contains('only-light')).length,visibleDark:imgs.filter(i=>vis(i)&&i.classList.contains('only-dark')).length})})()`));
}
__spawnSync("taskkill", ["/PID", String(proc.pid), "/T", "/F"]); process.exit(0);
