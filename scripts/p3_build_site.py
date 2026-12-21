"""Build the static pages (site/*.html, site/lessons/*.html). Lesson output blocks are produced by running lessons/lesson_NN.py.
Run after scripts/p3_export_site_data.py:  .venv/Scripts/python scripts/p3_build_site.py"""
import html
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))
from lessons_content import LESSONS  # noqa: E402

NAV = [("index.html", "Home", "home"), ("lessons/index.html", "Lessons", "lessons"), ("labs/index.html", "Labs", "labs"), ("gallery.html", "Gallery", "gallery"),
       ("reference.html", "Reference", "ref")]
REF_KEYS = {"lab", "freq", "rob", "replay", "method", "ref"}   # Runs, Frequency, Robustness, Replay and errata, Method all live under Reference


def head(title, key, base):
    main = '<main id="main" class="flow">' if key == "home" else '<main id="main" class="wrap">'
    cur = "ref" if key in REF_KEYS else key
    current = ' aria-current="page"'
    nav = "\n".join(f'<a href="{base}{h}"{current if k == cur else ""}>{t}</a>' for h, t, k in NAV)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} | Adaptive Cruise Control Lab</title>
<meta name="description" content="Simulation-only educational lab: two controllers keep a follower car at a distance behind a leader.">
<script>try{{var t=localStorage.getItem("acc-theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="stylesheet" href="{base}assets/style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site"><div class="wrap">
<a class="brand" href="{base}index.html">ACC Lab</a>
<nav aria-label="Main">
{nav}
</nav>
<button id="theme-toggle" class="btn theme-btn" type="button">Theme</button>
</div></header>
{main}
'''


def foot(script, base):
    return f'''</main>
<footer class="site"><div class="wrap">
<p><strong>Simulation only.</strong> This is an educational project, not ADAS software, and it makes no safety claims. Parameters marked "assumed" are the author's assumptions; unknown ones are left out. The source report is cited as "HW8 report (author's copy)".</p>
<p class="levels"><span class="chip">Level 1: historical replay (source as written, bugs included)</span><span class="chip">Level 2: corrected linear model</span><span class="chip">Level 3: nonlinear extension</span></p>
<p id="provenance"></p>
</div></footer>
<script type="module" src="{base}assets/js/{script}"></script>
</body></html>
'''


NOSCRIPT = '<noscript><div class="card"><p>The charts, animations and numbers on this page are drawn by JavaScript from the generated files in <code>data/</code>.</p></div></noscript>\n'
PAGES = {}
PAGES["index.html"] = ("Home", "home", "home.js", NOSCRIPT + '''<section class="hero" aria-labelledby="h1">
<div class="hero-text">
<h1 id="h1">Adaptive Cruise Control Lab</h1>
<p class="lead">A follower car must keep a set distance behind a leader that speeds up and then brakes, measuring only the gap: how do a PID controller and an LQR controller with an observer cope, and where do they fail?</p>
<div class="cta-row"><a class="btn primary" href="lessons/lesson-01.html">Start lesson 1</a><a class="btn" href="lab.html">Open the Lab</a></div>
</div>
<div>
<div id="home-banner" class="banner" role="status"></div>
<div id="home-lane"></div>
<p class="note" id="home-note"></p>
</div>
</section>
<section aria-labelledby="kf">
<h2 id="kf">Three findings, read from the generated data</h2>
<div class="findings" id="findings"></div>
</section>
''')
PAGES["lab.html"] = ("Lab", "lab", "lab.js", NOSCRIPT + '''<h1>Lab</h1>
<div id="banner" class="banner" role="status"></div>
<p class="glossary" id="gap-def"></p>
<section aria-labelledby="sel">
<h2 id="sel">Choose a run</h2>
<div class="controls">
<label>Scenario <select id="sel-scn"></select></label>
<label>Model <select id="sel-plant"></select></label>
<label>Desired spacing <select id="sel-gap"></select></label>
</div>
<fieldset class="controls" style="border:0;padding:0"><legend class="small muted">Controllers</legend>
<label><input type="checkbox" id="c-pid_obs" checked> PID (gap only)</label>
<label><input type="checkbox" id="c-lqr_obs" checked> LQR + observer (gap only)</label>
<label><input type="checkbox" id="c-pid_radar"> PID (radar rate, reference only)</label></fieldset>
<p class="note">Runs are precomputed by the project's Python simulator and replayed here. Cars are schematic: distances follow the scale bar; car height and shape do not.</p>
</section>
<section aria-labelledby="wi">
<h2 id="wi">What if? <span class="chip">precomputed</span></h2>
<p class="muted">Each slider moves along a grid of runs that were already simulated (realistic stop, {{v:gap_short}} m spacing, nonlinear model) and shows the result in the view below. One parameter changes at a time; the other sliders reset.</p>
<div class="whatif" id="whatif-controls"></div>
<div class="controls"><button class="btn" type="button" id="whatif-reset" disabled>Reset what-if</button></div>
<p id="whatif-msg" class="note" role="status"></p>
</section>
<section aria-label="Run replay"><div id="lab-view"></div></section>
''')
PAGES["frequency.html"] = ("Frequency", "freq", "frequency.js", NOSCRIPT + '''<h1>Frequency domain</h1>
<div class="banner"><span>LEVEL 2 · LINEAR MODEL AT {{v:vlin}} m/s</span><span class="sub">Correct feedback sign. The original scripts used the wrong sign (errata E4, E5).</span></div>
<p class="muted">Three loops: the matched PID with an observer-estimated rate, the LQR with the same observer, and the PID with an ideal derivative (a reference that no matched controller can implement).</p>
<div class="card"><h2>Conditional stability</h2><p>All three loops have a <strong>lower</strong> gain margin only: they are stable for every loop gain above k_min and unstable below it, with no upper limit in the linear model. For the ideal PID, k_min follows from the Routh condition <code>(m kI/kP − F_L)/(G_L kD)</code>; the LQR value follows from Hurwitz minors. Both are tested against python-control.</p></div>
<section aria-labelledby="mt"><h2 id="mt">Margins</h2><div class="table-scroll" role="region" tabindex="0" aria-label="Margins table"><table id="margins-table"></table></div>
<p class="note">The delay margin is the phase margin divided by the gain-crossover frequency.</p></section>
<section aria-labelledby="g4"><h2 id="g4">Gang of Four</h2><div class="charts" id="gof"></div></section>
<section aria-labelledby="bd"><h2 id="bd">Loop Bode</h2><div class="charts" id="bode"></div></section>
<section aria-labelledby="pm"><h2 id="pm">Poles</h2><div id="poles"></div><p id="lqrpoles" class="note"></p></section>
<section aria-labelledby="ac"><h2 id="ac">What the original plotted</h2><p id="ascoded"></p></section>
''')
PAGES["replay.html"] = ("Replay and errata", "replay", "replay.js", NOSCRIPT + '''<h1>Replay and errata</h1>
<div class="banner replay"><span>LEVEL 1 · HISTORICAL REPLAY</span><span class="sub">The original equations as written, bugs included. Not a recommended design.</span></div>
<section aria-labelledby="r1"><h2 id="r1">The reversing leader</h2><div id="replay-speeds"></div></section>
<section aria-labelledby="r2"><h2 id="r2">Saved values vs this replay</h2><div class="table-scroll" role="region" tabindex="0" aria-label="Replay gates table"><table id="gates"></table></div></section>
<section aria-labelledby="r3"><h2 id="r3">Why the source-style profiles break the nonlinear follower</h2><p id="topspeed-text"></p>
<div class="table-scroll" role="region" tabindex="0" aria-label="Source-style profiles table"><table id="topspeed-table"></table></div>
<p class="note">The leader exceeds this speed in the source-style profiles, so the follower saturates and falls behind by the distances in the table above; the linear model has no such ceiling.</p></section>
<section aria-labelledby="r4"><h2 id="r4">Errata of the original scripts</h2><div id="errata"></div></section>
''')
PAGES["robustness.html"] = ("Robustness", "rob", "robustness.js", NOSCRIPT + '''<h1>Robustness</h1>
<div class="banner"><span>LEVEL 3 · NONLINEAR MODEL</span><span class="sub">Realistic profiles only. The sweep grids are assumed, not measured; the real radar noise is unknown.</span></div>
<div class="filters"><label>Scenario <select id="r-scn"></select></label><label>Desired spacing <select id="r-gap"></select></label><label>Metric <select id="r-met"></select></label></div>
<h2>Parameter sweeps</h2>
<div class="charts" id="r-charts"></div>
<section aria-labelledby="rt"><h2 id="rt">Collisions</h2><div class="table-scroll" role="region" tabindex="0" aria-label="Collisions table"><table id="r-table"></table></div></section>
''')
PAGES["method.html"] = ("Method", "method", "method.js", NOSCRIPT + '''<h1>Method and verification</h1>
<section aria-labelledby="m0"><h2 id="m0">Definitions</h2><p class="glossary" id="gap-def"></p></section>
<section aria-labelledby="m1"><h2 id="m1">Gates</h2><div class="table-scroll" role="region" tabindex="0" aria-label="Gates table"><table id="gates"></table></div></section>
<section aria-labelledby="m2"><h2 id="m2">Tests</h2><p id="tests-text"></p></section>
<section aria-labelledby="m3"><h2 id="m3">Provenance</h2><p id="prov"></p>
<p>Everything on this site is read from generated files. To reproduce: run <code>scripts/p2_run.py</code>, <code>scripts/p1_gates.py</code>, <code>scripts/p3_export_site_data.py</code> (refuses to run on a dirty tree) and <code>scripts/p3_build_site.py</code>.</p></section>
<section aria-labelledby="m4"><h2 id="m4">Parameters and sources</h2><div class="filters"><label>Filter <input type="text" id="p-filter" placeholder="e.g. assumed, derived, vehicle"></label></div>
<div class="table-scroll" role="region" tabindex="0" aria-label="Parameters table" style="max-height:480px;overflow:auto"><table id="params"></table></div></section>
<section aria-labelledby="m5"><h2 id="m5">Limits</h2><ul>
<li id="limits-top"></li>
<li>The corrected linear model is valid near {{v:vlin}} m/s only; the source-style profiles leave that range.</li>
<li>Vehicle length, standstill gap, realistic-profile timings, sweep grids and the brake-limit radius are assumptions, tagged "assumed".</li>
<li>The shared observer is built on the linear model and is biased when the leader accelerates and at standstill (see lesson 6).</li>
<li>Level 3 uses an extrapolated engine torque curve and no gear shifting.</li></ul></section>
<section aria-labelledby="m6"><h2 id="m6">Credits</h2><p>Third-party libraries and fonts are listed in <code>THIRD_PARTY.md</code>. The original study is Masoud Esmaeili's; how the software reconstruction was done is described in the <a href="https://github.com/Masoudzavi/adaptive-cruise-control-lab/blob/main/docs/DEVELOPMENT.md" rel="noopener">development notes</a>.</p></section>
''')


def run_lesson(n):
    p = ROOT / "lessons" / f"lesson_{n:02d}.py"
    r = subprocess.run([sys.executable, "-W", "ignore", str(p)], capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise SystemExit(f"lesson {n} failed:\n{r.stderr}")
    return p.read_text(encoding="utf8"), r.stdout


def lesson_checks(outs, F, rob, errata):
    """The prose of the lessons makes claims; the build fails if the generated output does not support them."""
    o4 = outs["lesson_04.py"].splitlines()
    sat = [float(re.search(r"input limit\s+([0-9.]+) s", l).group(1)) for l in o4]
    iae = [float(re.search(r"IAE\s+([0-9.]+)", l).group(1)) for l in o4]
    assert sat[1] > sat[0] and iae[1] > iae[0], "lesson 4 claim (anti-windup helps) not supported by the output"
    assert all(r["collisions"] == 0 for r in rob if r["category"] not in ("braking",) and r["scenario"].startswith("realistic")), "lesson 10 claim"
    assert any(r["collisions"] > 0 for r in rob if r["category"] == "braking")
    m = re.findall(r"min bumper gap\s+([0-9.]+)", outs["lesson_09.py"])
    assert float(m[1]) > float(m[0]), "lesson 9 expects LQR+observer to keep more room"
    assert "not met" in outs["lesson_03b.py"] and "met" in outs["lesson_03b.py"], "lesson 3 verdicts missing"
    assert re.search(r"too pessimistic", outs["lesson_06.py"]), "lesson 6 output changed"
    return True


def main():
    data = SITE / "data"
    F = json.loads((data / "findings.json").read_text(encoding="utf8"))
    rob = json.loads((data / "robustness.json").read_text(encoding="utf8"))
    errata = {e["id"]: e for e in json.loads((data / "errata.json").read_text(encoding="utf8"))}
    O = json.loads((data / "observer.json").read_text(encoding="utf8"))
    bias = f'{max(w["max_abs_error_mps"] for w in O["windows"] if w["controller"] == "lqr_obs" and w["name"].startswith("after")):.1f}'
    import p3d_build
    outs = {n: p3d_build.run_script(n)[1] for n in ("lesson_04.py", "lesson_09.py", "lesson_03b.py", "lesson_06.py")}
    lesson_checks(outs, F, rob, errata)
    for fn, (title, key, js, body) in PAGES.items():
        (SITE / fn).write_text(head(title, key, "") + p3d_build.expand_page(body) + foot(js, ""), encoding="utf8")
    import p3e_pages
    (SITE / "index.html").write_text(head("Home", "home", "") + NOSCRIPT + p3e_pages.index_body().replace("{b}", "") + foot("home.js", ""), encoding="utf8")
    (SITE / "reference.html").write_text(head("Reference", "ref", "") + p3e_pages.reference_body() + foot("stubroot.js", ""), encoding="utf8")
    (SITE / "gallery.html").write_text(head("Research Gallery", "gallery", "") + p3e_pages.gallery_body().replace("{b}", "") + foot("stubroot.js", ""), encoding="utf8")
    nmath = p3d_build.build(head, foot)
    import facts
    facts.stamp_vehicle_length()
    from p3_seo import write_metadata
    write_metadata(SITE)
    print("built", len(PAGES) + 1 + 10 + 5, "pages;", nmath, "formulas typeset")


if __name__ == "__main__":
    main()
