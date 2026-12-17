"""P3D builder: laboratories (site/labs/*.html) and the lessons (site/lessons/*.html) from lessons_src/lesson_NN.html.

Fragment conventions (every number must come from {{v:key}}, never typed in prose):
  <!--meta {json} -->  first line: n, title, goal, level, minutes, errata, source, scripts
  $...$ and $$...$$    math, rendered at build time with the vendored KaTeX (HTML + MathML, no runtime script)
  <!--demo:name-->     interactive demonstration (see site/assets/js/lessonpage.js)
  {{code:lesson_03.py}} the script and its captured output;   {{v:key}} a generated value
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SRC = ROOT / "lessons_src"
sys.path.insert(0, str(ROOT / "scripts"))

LAB_PAGES = [
    ("pid", "PID and pole-placement laboratory", "Design a PID by choosing the closed-loop poles, and watch the error after a constant leader acceleration.", 3),
    ("lqr", "LQR and Lyapunov-geometry laboratory", "Change the weights, solve the Riccati equation live and see the energy bowl V = xᵀPx in three dimensions.", 6),
    ("observer", "Observer laboratory", "Place the observer poles, choose what the observer does not know and see the estimation error and the noise price.", 7),
    ("gof", "Gang-of-Four laboratory", "Four synchronised frequency responses, margins, delay and loop gain for three loops.", 8),
]


def J(p):
    return json.loads((ROOT / p).read_text(encoding="utf8"))


def expand_page(s: str) -> str:
    """Fill {{v:key}} placeholders in a page body from the generated values (the build fails on an unknown key)."""
    import facts
    d, n = values(), {k: str(v) for k, v in facts.counts().items()}
    missing = (set(re.findall(r"\{\{v:(\w+)\}\}", s)) - set(d)) | (set(re.findall(r"\{\{n:(\w+)\}\}", s)) - set(n))
    if missing:
        raise SystemExit("unknown {{v:...}} / {{n:...}} keys: " + ", ".join(sorted(missing)))
    s = re.sub(r"\{\{n:(\w+)\}\}", lambda m: n[m.group(1)], s)
    return re.sub(r"\{\{v:(\w+)\}\}", lambda m: d[m.group(1)], s)


def values() -> dict:
    M, R, MG, F = J("site/data/model.json"), J("results/p3c_verification.json"), J("results/margins.json"), J("site/data/findings.json")
    obs = {(w["controller"], w["window"]): w for w in R["observer_error"]["windows"]}
    cr = R["requirements"]["controllers"]
    ch = R["actuator_chain"]
    over = {round(o["u_hi"], 4): o for o in R["overspeed"]}
    uc = over[round(1 - M["plant"]["u_ref"], 4)] if round(1 - M["plant"]["u_ref"], 4) in over else min(R["overspeed"], key=lambda o: abs(o["u_hi"] - (1 - M["plant"]["u_ref"])))
    thr = F["brake_threshold"]["per_controller"]
    d = {}
    f = lambda k, x, n: d.__setitem__(k, f"{x:.{n}f}".replace("-", "−"))  # noqa: E731
    f("m", M["plant"]["m"], 0); f("FL", M["plant"]["F_L"], 3); f("GL", M["plant"]["G_L"], 2); f("uref", M["plant"]["u_ref"], 5); f("vlin", M["plant"]["v_lin"], 0)
    f("kP", M["pid"]["kP"], 5); f("kI", M["pid"]["kI"], 5); f("kD", M["pid"]["kD"], 5)
    f("zeta", M["pid"]["zeta"], 1); f("wn", M["pid"]["wn"], 1); f("tau0", M["pid"]["tau0"], 0)
    for i, k in enumerate(M["lqr"]["K"]): f(f"K{i}", k, 4)
    f("Lg1", M["observer"]["L"][0], 4); f("Lg2", M["observer"]["L"][1], 4)
    cplx = [z for z in M["lqr"]["poles"] if z[1] > 0][0]; real = [z for z in M["lqr"]["poles"] if z[1] == 0][0]
    f("lqr_re", cplx[0], 4); f("lqr_im", cplx[1], 4); f("lqr_fast", real[0], 2); f("lqr_zeta", -cplx[0] / (cplx[0] ** 2 + cplx[1] ** 2) ** 0.5, 3)
    f("tau_bound", M["lqr"]["tau_bound"], 1); f("tau_lqr", cr["lqr_obs"]["slowest_pole_time_constant_s"], 2); f("tau_pid", cr["pid_ideal_rate"]["slowest_pole_time_constant_s"], 3)
    f("u_ceiling", 1 - M["plant"]["u_ref"], 4); f("brake_force", ch["brake_actuator_force_at_min_command_N"], 0); f("net_force", ch["net_force_at_v_lin_and_min_command_N"], 0)
    f("resistance", ch["resistance_at_v_lin_N"], 0)
    f("obs_cruise", obs[("lqr_obs", "cruise, leader at constant speed")]["max_abs_measured_error_mps"], 3)
    f("obs_brake", obs[("lqr_obs", "leader braking")]["max_abs_measured_error_mps"], 3)
    f("obs_stand", obs[("lqr_obs", "after the leader has stopped")]["max_abs_measured_error_mps"], 3)
    f("obs_stand_formula", R["observer_error"]["standstill_bias_formula_mps"], 4); f("delta_stand", R["observer_error"]["delta_standstill_mps2"], 3)
    f("obs_brake_leader", obs[("lqr_obs", "leader braking")]["max_abs_unknown_leader_acceleration_mps"], 3)
    f("obs_stand_mismatch", obs[("lqr_obs", "after the leader has stopped")]["max_abs_nonlinearity_and_command_mismatch_mps"], 3)
    for k, lab in (("pid_ideal_rate", "ideal"), ("pid_obs", "pid"), ("lqr_obs", "lqr")):
        f(f"dm_{lab}", MG[k]["delay_margin_s"], 3); f(f"pm_{lab}", MG[k]["phase_margin_deg"], 1); f(f"ms_{lab}", MG[k]["Ms"], 3); f(f"mt_{lab}", MG[k]["Mt"], 3)
        f(f"kmin_{lab}", MG[k]["gain_margin"], 4); f(f"wgc_{lab}", MG[k]["w_gc"], 3)
    f("opp_lqr", cr["lqr_obs"]["a_plus_g_over_3"]["opposite_excursion_fraction"] * 100, 2)
    f("t63_pid", cr["pid_ideal_rate"]["a_plus_g_over_3"]["t63_after_peak_s"], 2); f("t63_lqr", cr["lqr_obs"]["a_plus_g_over_3"]["t63_after_peak_s"], 2)
    f("peak_aminus", abs(cr["pid_ideal_rate"]["a_minus_g_over_2"]["peak_e_m"]), 2); f("peak_aplus", cr["pid_ideal_rate"]["a_plus_g_over_3"]["peak_e_m"], 2)
    f("lag_pred", uc["predicted_lag_m"], 1); f("lag_meas", uc["max_abs_e_simulated_m"], 1); f("vcrit", uc["v_crit_mps"], 1); f("lead_acc", uc["leader_accel_mps2"], 2)
    f("thr_pid", thr["pid_obs"]["collides_up_to"], 4); f("thr_lqr", thr["lqr_obs"]["collides_up_to"], 4)
    f("conv_pid", R["bisection"]["per_dt"]["0.005"]["pid_obs"]["collides_up_to"], 4)
    f("top_speed", J("site/data/top_speed.json")["top_speed_mps"], 2)
    q = [M["lqr"]["alpha_scale"] * r for r in M["lqr"]["Q_ratio"]]
    f("alpha", M["lqr"]["alpha_scale"], 0); f("Rw", M["lqr"]["R"], 0); f("q1", q[0], 2); f("q2", q[1], 0); f("q3", q[2], 2)
    f("r1", M["lqr"]["Q_ratio"][0], 3); f("r2", M["lqr"]["Q_ratio"][1], 1); f("r3", M["lqr"]["Q_ratio"][2], 2)
    f("FLm", M["plant"]["F_L"] / M["plant"]["m"], 4); f("GLm", M["plant"]["G_L"] / M["plant"]["m"], 3); f("mFL", M["plant"]["m"] / M["plant"]["F_L"], 1)
    f("accel_full_brake", ch["net_force_at_v_lin_and_min_command_N"] / M["plant"]["m"], 3)
    for k, lab in (("pid_ideal_rate", "ideal"), ("pid_obs", "pid"), ("lqr_obs", "lqr")):
        f(f"cs_{lab}", MG[k]["peak_abs_CS"], 2); f(f"ps_{lab}", MG[k]["peak_abs_PS"], 2)
    f("pole1", M["pid"]["tau0"], 0); f("pole2", M["pid"]["wn"] * (M["pid"]["zeta"] - (M["pid"]["zeta"] ** 2 - 1) ** 0.5), 5); f("pole3", M["pid"]["wn"] * (M["pid"]["zeta"] + (M["pid"]["zeta"] ** 2 - 1) ** 0.5), 5)
    f("lqr_sigma", R["structure"]["care_residual_relative_to_Q"], 0) if False else None
    d["care_res"] = f"{R['structure']['care_residual_relative_to_Q']:.0e}"
    d["thr_scan_lo"], d["thr_scan_hi"] = f"{R['local_scan']['grid'][0]:.2f}", f"{R['local_scan']['grid'][-1]:.2f}"
    f("pid_t63_target", R["requirements"]["tau_target_s"], 2)
    f("pid_poles_kp", M["pid"]["kP"], 3)
    K = J("site/data/constants.json"); bt = thr["pid_obs"]
    f("thr_pid_hi", thr["pid_obs"]["no_collision_from"], 4); f("thr_lqr_hi", thr["lqr_obs"]["no_collision_from"], 4); f("bracket_w", bt["tolerance"], 4)
    f("tau_ratio", M["lqr"]["tau_bound"] / cr["lqr_obs"]["slowest_pole_time_constant_s"], 0)
    f("gap_short", K["gap_short_m"], 0); f("gap_long", K["gap_long_m"], 0); f("veh_len", K["vehicle_length_m"], 1)
    f("v_cruise", K["v_cruise_mps"], 0); f("v0", K["v0_mps"], 0); f("a_brake", K["a_brake_mps2"], 0); f("a_brake_neg", -K["a_brake_mps2"], 0)
    f("a_low", K["a_low_mps2"], 1); f("a_low_neg", -K["a_low_mps2"], 1); f("a_high", K["a_high_mps2"], 2); f("tau_fast", 1.0 / M["pid"]["tau0"], 1)
    f("lowest_g", abs(ch["net_force_at_v_lin_and_min_command_N"]) / M["plant"]["m"] / K["g_mps2"], 2)
    f("settle_band", K["settling_band_m"], 1); f("tau_tol_pct", K["tau_tolerance_pct"], 0)
    f("u_src_hi", K["u_src_hi"], 1); f("u_src_lo", K["u_src_lo"], 1); f("source_end", K["source_standard_end_s"], 0); f("horizon", K["horizon_s"], 0)
    f("t_end_req", R["requirements"]["t_end_s"], 0); d["n_samples"] = str(R["requirements"]["n_samples"])
    f("bis_w0", bt["initial_width"], 2); d["bis_n"] = str(bt["halvings"])
    mant, ex_ = f"{bt['initial_width'] / 2 ** bt['halvings']:.1e}".split("e"); d["bis_res"] = f"{mant}\\times10^{{{int(ex_)}}}"
    f("tol_tex_m", bt["tolerance"] / 1e-4, 0); d["tol_tex"] = f"{bt['tolerance'] / 1e-4:.0f}\\times10^{{-4}}"
    f("brake_torque", K["brake_torque_nm"], 0); f("wheel_r", K["wheel_radius_m"], 2); d["noise_seeds"] = str(K["noise_seeds"])
    f("lim_iae_pct", R["limit_sensitivity"]["max_relative_difference_pct"], 2)
    from types import SimpleNamespace
    from acc_lab.controllers import pid_gains
    lin_ = SimpleNamespace(F_L=M["plant"]["F_L"], G_L=M["plant"]["G_L"])
    g1 = pid_gains(lin_, M["plant"]["m"], M["pid"]["zeta"], M["pid"]["wn"], M["pid"]["tau0"])
    g2 = pid_gains(lin_, M["plant"]["m"], M["pid"]["zeta"], 2 * M["pid"]["wn"], M["pid"]["tau0"])
    f("wn2", 2 * M["pid"]["wn"], 1); f("kP_ratio", g2.kP / g1.kP, 6); f("kI_ratio", g2.kI / g1.kI, 3); f("kD_ratio", g2.kD / g1.kD, 3)
    f("kP_w1", g1.kP, 5); f("kP_w2", g2.kP, 5); f("kI_w1", g1.kI, 5); f("kI_w2", g2.kI, 5)
    f("pole_obs_fast", K["observer_pole_fast"], 0); f("pole_obs_slow", K["observer_pole_slow"], 0)
    return d


FIGS = {
    "loop": ("Block diagram of the loop studied in this project: the controller sees only the gap error e and commands the throttle/brake increment u. The leader acceleration a_A is an unknown disturbance. Schematic.",
             '<svg viewBox="0 0 520 150" role="img" aria-label="Block diagram: the gap error e enters the controller, whose output u drives the follower; the leader acceleration enters as a disturbance; the gap is measured and fed back with negative sign."><defs><marker id="a1" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--ink-2)"/></marker></defs><g fill="none" stroke="var(--ink-2)" stroke-width="1.6" marker-end="url(#a1)"><path d="M12 60H62"/><path d="M92 60H140"/><path d="M230 60H290"/><path d="M400 60H500"/><path d="M345 20V48"/><path d="M450 60V120H77V72"/></g><circle cx="77" cy="60" r="15" fill="var(--surface)" stroke="var(--ink-2)" stroke-width="1.6"/><g fill="var(--surface)" stroke="var(--ink-2)" stroke-width="1.6"><rect x="140" y="38" width="90" height="44" rx="8"/><rect x="290" y="38" width="110" height="44" rx="8"/></g><g fill="var(--ink)" font-size="14" font-family="system-ui,sans-serif" text-anchor="middle"><text x="26" y="50">e*</text><text x="77" y="65">Σ</text><text x="116" y="50">e</text><text x="185" y="65">controller</text><text x="262" y="50">u</text><text x="345" y="65">follower car</text><text x="345" y="14">a_A (leader, unknown)</text><text x="470" y="50">gap</text><text x="260" y="112">gap measurement (the only sensor)</text><text x="62" y="92">−</text></g></svg>'),
    "forces": ("Forces on the follower at constant speed: the engine force balances rolling resistance and aerodynamic drag. A small change of speed changes the drag, a small change of throttle changes the engine force: those two slopes are F_L and G_L. Schematic, not to scale.",
               '<svg viewBox="0 0 520 170" role="img" aria-label="A car on a road with an engine force arrow forward and rolling and drag arrows backward."><defs><marker id="a2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="currentColor"/></marker></defs><rect x="0" y="118" width="520" height="8" fill="var(--road)"/><rect x="170" y="70" width="170" height="40" rx="10" fill="var(--s1)"/><circle cx="205" cy="112" r="13" fill="var(--ink-2)"/><circle cx="305" cy="112" r="13" fill="var(--ink-2)"/><g stroke-width="3" fill="none"><path d="M340 90H440" stroke="var(--s3)" color="var(--s3)" marker-end="url(#a2)"/><path d="M170 90H90" stroke="var(--s2)" color="var(--s2)" marker-end="url(#a2)"/><path d="M170 102H110" stroke="var(--s2)" color="var(--s2)" marker-end="url(#a2)"/></g><g fill="var(--ink)" font-size="14" font-family="system-ui,sans-serif"><text x="350" y="80">engine: Y(v)·u</text><text x="40" y="76">drag ½ρ C_d A v²</text><text x="30" y="132" fill="var(--ink)">rolling m g C_r</text><text x="190" y="62">m dv/dt = Y(v) u − (m g C_r + ½ρ C_d A v²)</text></g></svg>'),
    "observer": ("The observer runs a copy of the plant model next to the real car. The only link is the measured gap: the difference between measured and predicted gap corrects the copy through the gain L. Schematic.",
                 '<svg viewBox="0 0 520 190" role="img" aria-label="A real plant and a model copy both receive the input u; the measured gap minus the predicted gap is multiplied by L and corrects the model, which outputs the estimated rate."><defs><marker id="a3" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--ink-2)"/></marker></defs><g fill="none" stroke="var(--ink-2)" stroke-width="1.6" marker-end="url(#a3)"><path d="M10 40H120"/><path d="M60 40V140H120"/><path d="M230 40H330"/><path d="M230 140H300"/><path d="M280 40V100H330"/><path d="M370 100V120"/><path d="M360 140H430"/></g><g fill="var(--surface)" stroke="var(--ink-2)" stroke-width="1.6"><rect x="120" y="20" width="110" height="40" rx="8"/><rect x="120" y="120" width="110" height="40" rx="8"/><rect x="330" y="82" width="80" height="36" rx="8"/></g><g fill="var(--ink)" font-size="14" font-family="system-ui,sans-serif" text-anchor="middle"><text x="175" y="45">real car</text><text x="175" y="145">model copy</text><text x="370" y="105">gain L</text><text x="30" y="32">u</text><text x="285" y="32">measured gap</text><text x="262" y="132">predicted gap</text><text x="395" y="156">estimated rate ė̂</text></g></svg>'),
}


def render_math(frags: list[str]) -> list[str]:
    """Replace $$..$$ and $..$ in every fragment by KaTeX output (one node call for all)."""
    items, out = [], []
    pat = re.compile(r"\$\$(.+?)\$\$|(?<![\\$])\$([^$\n]+?)\$", re.S)
    plans = []
    for fi, s in enumerate(frags):
        def sub(m):
            tex, disp = (m.group(1), True) if m.group(1) is not None else (m.group(2), False)
            i = len(items); items.append({"id": f"m{i}", "tex": html.unescape(tex.strip()), "display": disp}); return f"\u0000M{i}\u0000"
        plans.append(pat.sub(sub, s))
    r = subprocess.run(["node", str(ROOT / "scripts" / "p3d_math.mjs")], input=json.dumps(items), capture_output=True, text=True, encoding="utf8")
    if r.returncode:
        raise SystemExit(f"math rendering failed:\n{r.stderr}")
    rendered = json.loads(r.stdout)
    for s in plans:
        t = re.sub(r"\u0000M(\d+)\u0000", lambda m: rendered[f"m{m.group(1)}"], s)
        out.append(t.replace('<span class="katex-display">', '<span class="katex-display" tabindex="0" role="group" aria-label="Equation">'))
    return out, len(items)


def run_script(name: str) -> tuple[str, str]:
    p = ROOT / "lessons" / name
    r = subprocess.run([sys.executable, "-W", "ignore", str(p)], capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise SystemExit(f"{name} failed:\n{r.stderr}")
    return p.read_text(encoding="utf8"), r.stdout


def code_block(name: str) -> str:
    code, out = run_script(name)
    return (f'<pre class="code" tabindex="0" aria-label="Code of {name}"><code>{html.escape(code)}</code></pre>'
            f'<p class="small muted">Run it yourself: <code>python lessons/{name}</code>. Output captured by the site build:</p><pre class="out" tabindex="0" aria-label="Output of {name}">{html.escape(out)}</pre>')


LESSON_LAB = {3: ("pid", "PID and pole-placement laboratory"), 6: ("lqr", "LQR and Lyapunov laboratory"), 7: ("observer", "Observer laboratory"), 8: ("gof", "Gang-of-Four laboratory")}
LESSON_FIGS = {2: "", 3: "requirements", 4: "anti-windup", 5: "lqr-weight-sweep", 6: "lyapunov-ellipsoid", 7: "observer-error", 8: "gang-of-four", 9: "matched-comparison", 10: "braking-boundary"}


def lesson_links(n):
    parts = []
    if n in LESSON_LAB:
        k, t = LESSON_LAB[n]; parts.append(f'<a class="btn sm primary" href="../labs/{k}.html">Open: {html.escape(t)}</a>')
    if LESSON_FIGS.get(n):
        parts.append(f'<a class="btn sm" href="../gallery.html#{LESSON_FIGS[n]}">Figure in the Research Gallery</a>')
    parts.append('<a class="btn sm" href="../lessons/index.html">All lessons</a>')
    return f'<nav class="lesson-links" aria-label="Related material">{"".join(parts)}</nav>'


def errata_box(eid: str) -> str:
    e = next(x for x in J("site/data/errata.json") if x["id"] == eid)
    return (f'<aside class="callout warn" aria-label="Erratum {eid}"><strong>Erratum {eid} in the source: why it matters here</strong>'
            f'<p>{html.escape(e["finding"])}</p><p><em>Effect:</em> {html.escape(e["effect"])}</p>'
            f'<p class="small"><a href="../replay.html">All errata and the historical replay</a></p></aside>')


def build(head, foot, NAV_LABS=True):
    V = values()
    frags, metas = [], []
    for n in range(1, 11):
        raw = (SRC / f"lesson_{n:02d}.html").read_text(encoding="utf8")
        m = re.match(r"<!--meta\s*(\{.*?\})\s*-->", raw, re.S)
        meta = json.loads(m.group(1)); meta["n"] = n
        metas.append(meta); frags.append(raw[m.end():])
    missing = set()
    def prevals(s, meta):
        def val(m):
            if m.group(1) not in V:
                missing.add(f"{meta['n']}:{m.group(1)}"); return "??"
            return V[m.group(1)]
        return re.sub(r"\{\{v:(\w+)\}\}", val, s)
    frags = [prevals(f, m) for f, m in zip(frags, metas)]
    texts, nmath = render_math(frags)

    def expand(s, meta):
        s = re.sub(r"\{\{code:([\w.]+)\}\}", lambda m: code_block(m.group(1)), s)
        def val(m):
            if m.group(1) not in V:
                missing.add(f"{meta['n']}:{m.group(1)}"); return "??"
            return V[m.group(1)]
        s = re.sub(r"\{\{v:(\w+)\}\}", val, s)
        def figure(m):
            import p3e_diagrams as dg
            k = {"observer": "obs"}.get(m.group(1), m.group(1))
            if k in dg.DIAGRAMS:
                title, sub, fn, _ = dg.DIAGRAMS[k]; return f'<figure class="fig dgfig">{fn()}<figcaption><strong>{html.escape(title)}.</strong> {html.escape(sub)} Schematic.</figcaption></figure>'
            return f'<figure class="fig"><div role="group">{FIGS[k][1]}</div><figcaption>{html.escape(FIGS[k][0])}</figcaption></figure>'
        s = re.sub(r"\{\{fig:(\w+)\}\}", figure, s)
        s = re.sub(r"<!--demo:(\w+)-->", lambda m: f'<div class="demo" data-demo="{m.group(1)}" aria-live="polite"><p class="note">Loading the demonstration (it needs JavaScript).</p></div>', s)
        return s
    pages = []
    for meta, t in zip(metas, texts):
        body = expand(t, meta)
        layers = re.findall(r'<section class="layer" id="(\w+)" data-tag="([^"]+)"', body)
        toc = '<ul class="toc" aria-label="Sections of this lesson">' + "".join(f'<li><a href="#{i}">{html.escape(t)}</a></li>' for i, t in layers) + "</ul>"
        n = meta["n"]
        prev = f'<a class="btn" href="lesson-{n - 1:02d}.html">← Lesson {n - 1}</a>' if n > 1 else '<a class="btn" href="index.html">All lessons</a>'
        nxt = f'<a class="btn primary" href="lesson-{n + 1:02d}.html">Lesson {n + 1} →</a>' if n < len(metas) else '<a class="btn" href="../method.html">Method and verification</a>'
        page = (f'<p class="muted small">Lesson {n} of {len(metas)} · about {meta["minutes"]} minutes · <span class="chip">{html.escape(meta["level"])}</span></p><h1>{html.escape(meta["title"])}</h1>'
                f'<p class="lead"><strong>Goal:</strong> {html.escape(meta["goal"])}</p><p class="glossary" id="gap-def"></p>{toc}{lesson_links(n)}{body}'
                f'{errata_box(meta["errata"])}'
                f'<p class="src-map"><strong>Where this comes from.</strong> {html.escape(meta["source"])} Python: {html.escape(meta["python"])}. Checks: {html.escape(meta["tests"])}.</p>'
                f'<div class="lesson-nav">{prev}{nxt}</div>')
        pages.append(page)
    if missing:
        raise SystemExit("unknown {{v:...}} keys: " + ", ".join(sorted(missing)))
    (SITE / "lessons").mkdir(exist_ok=True)
    for meta, page in zip(metas, pages):
        h = head(f'Lesson {meta["n"]}: {meta["title"]}', "lessons", "../").replace('<main id="main" class="wrap">', '<main id="main" class="wrap" data-base="../">')
        h = h.replace('<link rel="stylesheet" href="../assets/style.css">', '<link rel="stylesheet" href="../assets/style.css">\n<link rel="stylesheet" href="../assets/vendor/katex/katex.min.css">')
        (SITE / "lessons" / f"lesson-{meta['n']:02d}.html").write_text(h + page + foot("lessonpage.js", "../"), encoding="utf8")
    idx = ['<h1>Lessons</h1>', '<p class="lead">{{n:lessons}} lessons that take the adaptive-cruise-control problem from first principles to observer-based optimal control. Each lesson has {{n:layers}} layers: intuition, derivation, implementation, an interactive experiment, a research-level insight and a knowledge check. Everything marked <em>analytic</em> is computed live in your browser from the linear model; everything marked <em>precomputed</em> comes from the verified Python simulator.</p>',
           '<p><a class="btn primary" href="../labs/index.html">Open the {{n:labs}} laboratories</a></p>', '<ol class="lessons">']
    for meta in metas:
        idx.append(f'<li class="card"><h2><a href="lesson-{meta["n"]:02d}.html">{meta["n"]}. {html.escape(meta["title"])}</a></h2><p>{html.escape(meta["goal"])}</p><span class="chip">{html.escape(meta["level"])}</span> <span class="small muted">about {meta["minutes"]} min</span></li>')
    idx.append("</ol>")
    (SITE / "lessons" / "index.html").write_text(head("Lessons", "lessons", "../") + expand_page("\n".join(idx)) + foot("stub.js", "../"), encoding="utf8")
    # labs
    (SITE / "labs").mkdir(exist_ok=True)
    cards = []
    for key, title, blurb, les in LAB_PAGES:
        cards.append(f'<li class="card"><h2><a href="{key}.html">{html.escape(title)}</a></h2><p>{html.escape(blurb)}</p><p class="small muted">Used in <a href="../lessons/lesson-{les:02d}.html">lesson {les}</a></p></li>')
        h = head(title, "labs", "../").replace('<main id="main" class="wrap">', '<main id="main" class="wrap" data-base="../">').replace('<link rel="stylesheet" href="../assets/style.css">', '<link rel="stylesheet" href="../assets/style.css">\n<link rel="stylesheet" href="../assets/vendor/katex/katex.min.css">')
        pg = (f'<h1>{html.escape(title)}</h1><p class="lead">{html.escape(blurb)}</p><noscript><div class="card"><p>The laboratory is drawn by JavaScript in your browser.</p></div></noscript>'
              f'<div class="demo" data-demo="{key}" aria-live="polite"><p class="note">Loading the laboratory (it needs JavaScript).</p></div><p class="glossary" id="gap-def"></p>'
              f'<p><a class="btn" href="../lessons/lesson-{les:02d}.html">Read lesson {les}</a> <a class="btn" href="index.html">All laboratories</a></p>')
        (SITE / "labs" / f"{key}.html").write_text(h + pg + foot("lessonpage.js", "../"), encoding="utf8")
    (SITE / "labs" / "index.html").write_text(head("Laboratories", "labs", "../") + expand_page('<h1>Laboratories</h1><p class="lead">{{n:labs}} interactive laboratories, each tied to a lesson. They run entirely in your browser; the numbers they compute are checked against the Python results (see Method).</p><ul class="lab-cards">') + "".join(cards) + "</ul>" + foot("stub.js", "../"), encoding="utf8")
    return nmath
