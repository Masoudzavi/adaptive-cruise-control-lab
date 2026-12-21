"""P3E pages: premium homepage and the Research Gallery (all numbers come from generated data, none are typed here)."""
from __future__ import annotations

import html
import json
import pathlib
import re

import p3d_build as d3
import p3e_diagrams as dg
import facts

ROOT = pathlib.Path(__file__).resolve().parents[1]
E = html.escape


def lesson_metas():
    out = []
    for n in range(1, 11):
        raw = (d3.SRC / f"lesson_{n:02d}.html").read_text(encoding="utf8")
        m = json.loads(re.match(r"<!--meta\s*(\{.*?\})\s*-->", raw, re.S).group(1)); m["n"] = n
        out.append(m)
    return out


def pair(fig, which="svg", alt=""):
    f = fig["files"]
    return (f'<img class="only-light" src="{{b}}{f["light"][which]}" alt="{E(alt)}" loading="lazy" decoding="async">'
            f'<img class="only-dark" src="{{b}}{f["dark"][which]}" alt="{E(alt)}" loading="lazy" decoding="async">')


def figs():
    return {f["id"]: f for f in json.loads((ROOT / "site" / "data" / "figures.json").read_text(encoding="utf8"))}


LAB_TILES = [
    ("pid", "requirements", "Flagship 1", "PID and pole placement", "Choose the three closed-loop poles, get the three gains, and watch the HW8 requirements pass or fail live.", 3),
    ("lqr", "lyapunov-ellipsoid", "Flagship 2", "LQR, Riccati and the Lyapunov bowl", "Change the weights, solve the Riccati equation in your browser and rotate the 3-D energy ellipsoid the controller slides down.", 6),
    ("observer", "observer-error", "Flagship 3", "Observer and state estimation", "Place the observer poles, choose what the model does not know, and see the error, the noise price and the verified replay.", 7),
    ("gof", "gang-of-four", "Flagship 4", "Gang of Four, frequency domain", "S, T, PS and CS with loop gain, phase, margins and a delay you can dial in, for three loops side by side.", 8),
]


def index_body():
    V, F, metas, C = d3.values(), figs(), lesson_metas(), facts.counts()
    tiles = []
    for key, fid, tag, title, blurb, les in LAB_TILES:
        tiles.append(f'<li class="tile"><div class="thumb">{pair(F[fid], "svg", F[fid]["title"] + ": " + F[fid]["caption"])}</div><div class="body"><span class="tag">{tag}</span><h3>{E(title)}</h3><p>{E(blurb)}</p>'
                     f'<div class="go"><a class="btn primary sm" href="labs/{key}.html">Open the laboratory</a><a class="btn sm" href="lessons/lesson-{les:02d}.html">Lesson {les}</a></div></div></li>')
    lessons = "".join(f'<li><a class="lc" href="lessons/lesson-{m["n"]:02d}.html"><span class="n">{m["n"]:02d}</span><span><b>{E(m["title"])}</b><span>{E(m["goal"])}</span></span></a></li>' for m in metas)
    stats = [("PID gains", f'{V["kP"]} · {V["kI"]} · {V["kD"]}', "kP · kI · kD from the poles −" + V["pole1"] + ", −" + V["pole3"] + ", −" + V["pole2"]),
             ("LQR slow poles", f'{V["lqr_re"]} ± {V["lqr_im"]}j', f'complex pair, damping {V["lqr_zeta"]}; fast pole {V["lqr_fast"]}'),
             ("Delay margins", f'{V["dm_ideal"]} · {V["dm_pid"]} · {V["dm_lqr"]} s', "PID ideal · PID + observer · LQR + observer (nominal)"),
             ("Observer error at standstill", f'−{V["obs_stand_formula"]} m/s', "true minus estimate, under the lowest command"),
             ("Braking boundary", f'{V["thr_pid"]} · {V["thr_lqr"]}', "PID · LQR collide at or below this fraction of nominal braking"),
             ("Lyapunov bound", f'{V["tau_bound"]} s', f'guaranteed decay, against {V["tau_lqr"]} s actual: about {V["tau_ratio"]}× pessimistic')]
    stat_html = "".join(f'<div class="stat"><div class="k">{E(k)}</div><div class="v">{E(v)}</div><div class="s">{E(s)}</div></div>' for k, v, s in stats)
    gal = "".join(f'<figure class="gcard"><div class="img">{pair(F[i], "svg", F[i]["title"])}</div><figcaption><h3>{E(F[i]["title"])}</h3><span>{E(F[i]["caption"])}</span></figcaption></figure>'
                  for i in ("matched-comparison", "braking-boundary", "gang-of-four"))
    return f'''<div class="hero-band"><div class="wrap hero-grid">
<div class="hero-copy">
<p class="eyebrow" style="color:#9ccdff">An interactive control-engineering laboratory</p>
<h1 id="h1">Adaptive Cruise Control Lab <span class="sub-h">From PID to observer-based optimal control</span></h1>
<p class="lead"><strong>How do you control a vehicle when you don't know what the driver ahead will do next?</strong> An interactive exploration of vehicle dynamics, feedback control, optimal control and state estimation, from Newton's laws to Riccati equations. Derive the mathematics, experiment with the controllers and explore their limits.</p>
<div class="cta-row"><a class="btn primary" href="lessons/lesson-01.html">Start lesson 1</a><a class="btn" href="labs/index.html">Open the laboratories</a><a class="btn" href="gallery.html">Research Gallery</a><a class="btn" href="https://github.com/Masoudzavi/adaptive-cruise-control-lab" rel="noopener">GitHub repository</a></div>
<p class="note" id="terms"><strong>HW8</strong> is my master's-level control engineering project: an adaptive cruise controller designed in MATLAB for the course Control of Mechanical Systems. This site rebuilds it with the mathematics derived, the code tested and every result reproducible. Results are labelled by how they were made: <strong>Level 1</strong>, historical reproduction of the original script as written; <strong>Level 2</strong>, corrected linear analysis; <strong>Level 3</strong>, nonlinear extension.</p>
<div class="author"><span class="mono" aria-hidden="true">ME</span><div><b><a href="https://github.com/Masoudzavi" rel="noopener">Masoud Esmaeili</a></b><span>Mechatronics &amp; Robotics Engineer</span><span>MSc Mechatronics Engineering, University of Rome Tor Vergata · HW8 in Control of Mechanical Systems (2024-25)</span></div></div>
</div>
<div class="hero-visual"><div id="home-banner" class="banner" role="status"></div><div id="home-lane"></div><p class="note" id="home-note"></p></div>
</div></div>
<div class="wrap flow" style="padding-top:var(--sp-7)">
<section aria-labelledby="labs-h"><div class="sec-head"><h2 id="labs-h">{C["labs"]} flagship laboratories</h2><p>Each one runs entirely in your browser and is checked against the Python results.</p></div>
<ul class="tiles">{"".join(tiles)}</ul></section>
<section aria-labelledby="how-h"><div class="sec-head"><h2 id="how-h">One path from theory to experiment</h2><p>Every lesson has the same {C['layers']} layers, so you always know where you are.</p></div>
<ol class="path"><li><b>Intuition</b><span>Plain-English picture first.</span></li><li><b>Derivation</b><span>Every step, with units.</span></li><li><b>Code</b><span>The same equations in Python, with captured output.</span></li><li><b>Experiment</b><span>A live demo or laboratory.</span></li><li><b>Research insight</b><span>What the model hides, and the limits of the claim.</span></li><li><b>Knowledge check</b><span>Exercises, each with a worked solution.</span></li></ol>
<ul class="lessons-grid">{lessons}</ul></section>
<section aria-labelledby="res-h"><div class="sec-head"><h2 id="res-h">Verified results</h2><p>Read from the generated data, not typed.</p></div>
<div class="stats">{stat_html}</div>
<div class="findings" id="findings" style="margin-top:var(--sp-5)"></div></section>
<section aria-labelledby="gal-h"><div class="sec-head"><h2 id="gal-h">Research Gallery</h2><p>{C['figures']} figures in one style, in light and dark, each with its source and the code that made it.</p><a class="btn" href="gallery.html">Open the gallery</a></div>
<div class="gal">{gal}</div></section>
<section aria-labelledby="scope-h"><div class="sec-head"><h2 id="scope-h">What this is, and is not</h2></div>
<div class="cols3"><div class="card"><h3>A reproducible study</h3><p>Every number is produced by a script from configuration files that name their source. Tests recompute samples and fail on drift.</p></div>
<div class="card"><h3>Not driver-assistance software</h3><p>Simulation only. No safety claims. The vehicle length, brake scale and sensor models are labelled assumptions.</p></div>
<div class="card"><h3>Where it comes from</h3><p>The analysis is my own HW8 study; the software rebuilds it and checks it against the original. The <a href="https://github.com/Masoudzavi/adaptive-cruise-control-lab/blob/main/docs/DEVELOPMENT.md" rel="noopener">development notes</a> separate the original work, the software reconstruction and the third-party components.</p></div></div></section>
</div>'''


def data_links(f):
    """Download links for the data files a figure is drawn from (they live under site/data)."""
    out = []
    for s in f["sources"]:
        path = s.split(" (")[0]
        if path.startswith("site/data/"):
            out.append(f'<a class="btn sm" href="{path[len("site/"):]}" download>Data: {E(path.split("/")[-1])}</a>')
    return "".join(out)


def gallery_body(base=""):
    F = list(figs().values())
    by = {f["id"]: f for f in F}
    sections = [("Signature visualisation", "The energy bowl that LQR slides down.", ["lyapunov-ellipsoid"], True),
                ("Controller behaviour", "Same plant, limits and leader for every controller.", ["matched-comparison", "requirements", "lqr-weight-sweep", "anti-windup"], False),
                ("Frequency domain and estimation", "Margins, the four closed-loop functions, and where the observer is wrong.", ["gang-of-four", "poles-and-delay-margins", "observer-error"], False),
                ("Constraints and failure", "Where the design stops working.", ["braking-boundary"], False)]
    out = ['<div class="crumbs"><a class="btn sm" href="labs/index.html">Laboratories</a><a class="btn sm" href="lessons/index.html">Lessons</a></div>',
           '<h1>Research Gallery</h1><p class="lead">Every figure is generated by <code>scripts/p3e_figures.py</code> from the verified data files, in one consistent style, in light and dark. Each card names its model level, its data and the lesson and laboratory that explain it.</p>']
    for title, sub, ids, big in sections:
        out.append(f'<section><div class="sec-head"><h2>{E(title)}</h2><p>{E(sub)}</p></div><div class="gal{" one" if big else ""}">')
        for i in ids:
            f = by[i]; lab = f'<a class="btn sm" href="{f["lab"]}">Open the laboratory</a>' if f.get("lab") else ""
            out.append(f'<figure class="gcard" id="{i}"><div class="img fig-pair">{pair(f, "svg", f["title"] + ". " + f["caption"])}</div><figcaption><h3>{E(f["title"])}</h3><span>{E(f["caption"])}</span>'
                       f'<span><strong>How to read it.</strong> {E(f["how_to_read"])}</span><span><strong>Configuration.</strong> {E(f["configuration"])}</span><span><strong>Units.</strong> {E(f["units"])}</span><span><strong>Limitations.</strong> {E(f["limitations"])}</span><span class="meta"><span>{E(f["level"])}</span><span>Script: <code>{E(f["script"])}</code></span></span>'
                       f'<span class="links"><a class="btn sm" href="lessons/lesson-{f["lesson"]:02d}.html">Lesson {f["lesson"]}</a>{lab}<a class="btn sm" href="{f["files"]["light"]["svg"]}" download>SVG (light)</a><a class="btn sm" href="{f["files"]["dark"]["svg"]}" download>SVG (dark)</a><a class="btn sm" href="{f["files"]["light"]["png"]}" download>PNG</a>{data_links(f)}</span></figcaption></figure>')
        out.append("</div></section>")
    out.append('<section><div class="sec-head"><h2>Control-system diagrams</h2><p>One visual language for every block diagram used in the lessons.</p></div><div class="gal">')
    for k, (title, sub, fn, les) in dg.DIAGRAMS.items():
        out.append(f'<figure class="dgcard" id="dg-{k}">{fn()}<figcaption><strong>{E(title)}.</strong> {E(sub)} <a href="lessons/lesson-{les:02d}.html">Lesson {les}</a></figcaption></figure>')
    out.append("</div></section>")
    rows = "".join(f'<tr><th scope="row">{E(f["id"])}</th><td>{E(f["title"])}</td><td>{E(f["level"])}</td><td>{E(", ".join(f["sources"]))}</td><td><code>{E(f["script"])}</code></td><td>{f["lesson"]}</td></tr>' for f in F)
    out.append(f'<section><div class="sec-head"><h2>Figure inventory</h2><p>{len(F)} scientific figures, {len(dg.DIAGRAMS)} diagrams.</p></div><div class="table-scroll" role="region" tabindex="0" aria-label="Figure inventory"><table class="inv"><thead><tr><th scope="col">Id</th><th scope="col">Title</th><th scope="col">Model level</th><th scope="col">Data</th><th scope="col">Script</th><th scope="col">Lesson</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
    return "\n".join(out)


REFERENCE = [("lab.html", "Runs", "Every precomputed simulation run, with the what-if sliders (Level 2 and Level 3)."),
             ("frequency.html", "Frequency", "Margins and the Gang of Four for the correct-sign loops, with the original sign mistake explained."),
             ("robustness.html", "Robustness", "Mass, drag, noise, delay and weaker brakes, one parameter at a time."),
             ("replay.html", "Replay and errata", "The original scripts run as written (Level 1), and every erratum with its evidence."),
             ("method.html", "Method", "Definitions, assumptions, parameters with their sources, and how every number is produced.")]


def reference_body():
    cards = "".join(f'<li class="tile"><div class="body"><h2><a href="{h}">{E(n)}</a></h2><p>{E(d)}</p></div></li>' for h, n, d in REFERENCE)
    return f'''<h1>Reference</h1><p class="lead">The evidence behind the lessons: runs, frequency responses, robustness experiments, the replay of the original scripts, and the method.</p>
<ul class="tiles">{cards}</ul>'''
