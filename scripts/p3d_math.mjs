// Build-time math renderer. Reads JSON [{id, tex, display}] on stdin, writes JSON {id: html} on stdout. Uses the vendored KaTeX (MIT).
// Output contains KaTeX HTML plus MathML (screen-reader accessible); the published site loads only katex.min.css and fonts.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const katex = require("../tools/vendor/katex/katex.min.js");
let raw = ""; for await (const c of process.stdin) raw += c;
const items = JSON.parse(raw), out = {}, errors = [];
for (const it of items) {
  try { out[it.id] = katex.renderToString(it.tex, { displayMode: !!it.display, throwOnError: true, output: "htmlAndMathml", strict: "error", trust: false }); }
  catch (e) { errors.push(`${it.id}: ${e.message} in ${it.tex}`); }
}
if (errors.length) { console.error(errors.join("\n")); process.exit(2); }
process.stdout.write(JSON.stringify(out));
