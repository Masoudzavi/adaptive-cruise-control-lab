"""Control-system block diagrams as inline SVG (theme-aware through CSS variables; styles in assets/style.css under `.dg`).
Every diagram is built from the same few primitives so that all of them share one visual language."""
from __future__ import annotations

import html


def _t(x, y, txt, cls="", anchor="middle", size=None):
    st = f' font-size="{size}"' if size else ""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{cls}"{st}>{html.escape(txt)}</text>'


class Dg:
    def __init__(self, name, w, h, label):
        self.name, self.w, self.h, self.label, self.parts = name, w, h, label, []

    def block(self, x, y, w, h, title, sub=None, cls="blk"):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" class="{cls}"/>')
        cy = y + h / 2 + (-5 if sub else 5)
        self.parts.append(_t(x + w / 2, cy, title, "tt"))
        if sub:
            self.parts.append(_t(x + w / 2, cy + 17, sub, "ts"))
        return (x, y, w, h)

    def sat(self, x, y, w=62, h=46, label="limits"):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" class="blk lim"/>')
        mx, my = x + w / 2, y + h / 2 - 3
        self.parts.append(f'<path d="M{mx-17} {my+11} H{mx-7} L{mx+7} {my-11} H{mx+17}" class="sig"/>')
        self.parts.append(_t(mx, y + h - 6, label, "ts", size=11))

    def sum(self, cx, cy, signs=("+", "−")):
        self.parts.append(f'<circle cx="{cx}" cy="{cy}" r="15" class="blk"/><path d="M{cx-8} {cy-8} L{cx+8} {cy+8} M{cx-8} {cy+8} L{cx+8} {cy-8}" class="sigthin"/>')
        return cx, cy

    def arrow(self, pts, label=None, lx=None, ly=None, cls="arrow", anchor="middle"):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.parts.append(f'<path d="{d}" class="{cls}" marker-end="url(#ah-{self.name})"/>')
        if label:
            self.parts.append(_t(lx if lx is not None else (pts[0][0] + pts[1][0]) / 2, ly if ly is not None else pts[0][1] - 7, label, "ts", anchor=anchor))

    def txt(self, x, y, s, cls="ts", anchor="middle"):
        self.parts.append(_t(x, y, s, cls, anchor))

    def svg(self):
        return (f'<svg class="dg" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{html.escape(self.label)}" xmlns="http://www.w3.org/2000/svg">'
                f'<defs><marker id="ah-{self.name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="head"/></marker></defs>'
                + "".join(self.parts) + "</svg>")


def loop():
    d = Dg("loop", 640, 170, "Closed loop: the gap error e enters the controller, whose output u drives the follower car; the leader acceleration a_A is an unknown disturbance; the gap is measured and fed back with a negative sign.")
    d.sum(92, 70)
    d.arrow([(18, 70), (77, 70)], "desired gap", 46, 56); d.arrow([(107, 70), (170, 70)], "e", 138, 56)
    d.block(170, 44, 120, 52, "Controller", "PID or LQR")
    d.arrow([(290, 70), (370, 70)], "u", 330, 56)
    d.block(370, 44, 130, 52, "Follower car", "force model")
    d.arrow([(500, 70), (622, 70)], "gap", 568, 56)
    d.arrow([(435, 12), (435, 44)], None); d.txt(435, 10, "a_A  (leader, unknown)")
    d.arrow([(560, 70), (560, 138), (92, 138), (92, 85)]); d.txt(326, 130, "gap measurement: the only sensor"); d.txt(104, 108, "−", anchor="start")
    return d.svg()


def pid():
    d = Dg("pid", 640, 220, "PID structure: the error feeds three parallel paths, proportional kP, integral kI over s, and derivative kD times s, which are summed and limited to give u.")
    d.arrow([(10, 110), (70, 110)], "e", 40, 98); d.arrow([(70, 110), (70, 36), (140, 36)]); d.arrow([(70, 110), (140, 110)]); d.arrow([(70, 110), (70, 184), (140, 184)])
    d.block(140, 12, 130, 48, "P", "kP · e"); d.block(140, 86, 130, 48, "I", "kI · ∫ e dt"); d.block(140, 160, 130, 48, "D", "kD · ė  (observer or radar)")
    d.sum(350, 110, ("+", "+")); d.arrow([(270, 36), (350, 36), (350, 95)]); d.arrow([(270, 110), (335, 110)]); d.arrow([(270, 184), (350, 184), (350, 125)])
    d.arrow([(365, 110), (430, 110)], "u_req", 398, 98); d.sat(430, 87); d.arrow([(492, 110), (620, 110)], "u (applied)", 556, 98)
    return d.svg()


def antiwindup():
    d = Dg("aw", 640, 230, "Back-calculation anti-windup: the difference between the applied command and the requested command is fed back, scaled by 1 over Tt, into the integrator so that it stops growing while the actuator is saturated.")
    d.arrow([(10, 70), (60, 70)], "e", 34, 58); d.block(60, 46, 90, 48, "kI", "gain")
    d.sum(200, 70); d.arrow([(150, 70), (185, 70)]); d.arrow([(215, 70), (260, 70)]); d.block(260, 46, 90, 48, "∫", "integrator η")
    d.sum(410, 140); d.arrow([(350, 70), (410, 70), (410, 125)]); d.txt(396, 100, "η", anchor="end")
    d.txt(330, 160, "kP e + kD ė", anchor="end"); d.arrow([(290, 140), (395, 140)])
    d.arrow([(425, 140), (480, 140)], "u_req", 452, 128); d.sat(480, 117); d.arrow([(542, 140), (630, 140)], "u", 586, 128)
    d.sum(545, 200); d.arrow([(511, 140), (511, 200), (530, 200)]); d.arrow([(545, 140), (545, 185)])
    d.block(300, 176, 120, 48, "1 / Tt", "tracking gain"); d.arrow([(530, 200), (420, 200)]); d.arrow([(300, 200), (200, 200), (200, 85)])
    d.txt(560, 224, "u − u_req", "ts", "start")
    return d.svg()


def lqr():
    d = Dg("lqr", 640, 210, "LQR with integral action: the states e, e-dot and eta are multiplied by the gains of K and negated to give u; the integrator state eta is the integral of e.")
    d.arrow([(10, 70), (150, 70)], "e (= gap error)", 80, 58)
    d.block(150, 120, 90, 46, "∫", "η = ∫ e dt"); d.arrow([(75, 70), (75, 143), (150, 143)]); d.arrow([(240, 143), (300, 143)], "η", 270, 131)
    d.arrow([(300, 143), (300, 108)], None)
    d.block(300, 44, 130, 64, "u = −K x", "x = (e, ė, η)", "blk acc")
    d.arrow([(150, 70), (300, 70)]); d.arrow([(430, 76), (500, 76)], "u", 465, 64)
    d.block(500, 44, 130, 64, "Follower car", "ë = a_A − (F/m)ė − (G/m)u")
    d.arrow([(565, 108), (565, 186), (330, 186), (330, 160)]); d.txt(450, 200, "ė from the observer (next diagram)")
    return d.svg()


def observer():
    d = Dg("obs", 640, 250, "Observer-based output feedback: a model copy receives the same input u as the real car; the measured gap minus the predicted gap, multiplied by L, corrects the copy; the estimated state is multiplied by K to give u.")
    d.block(20, 24, 150, 56, "Real car", "(nonlinear plant)"); d.block(20, 150, 150, 56, "Model copy", "ė̂ = A x̂ + B u + L (y − ŷ)")
    d.arrow([(170, 52), (260, 52)], "measured gap y", 215, 40); d.sum(290, 52); d.arrow([(260, 52), (275, 52)])
    d.arrow([(170, 178), (225, 178), (225, 120), (290, 120), (290, 67)], "ŷ", 258, 112)
    d.arrow([(305, 52), (360, 52)], "y − ŷ", 332, 40); d.block(360, 24, 80, 56, "L", "observer gain")
    d.arrow([(400, 80), (400, 130), (95, 130), (95, 150)]); d.txt(250, 146, "correction")
    d.block(470, 150, 150, 56, "Controller", "u = −K x̂", "blk acc"); d.arrow([(170, 190), (470, 190)], "x̂ = (ê, ė̂, η)", 320, 204)
    d.arrow([(545, 206), (545, 238), (60, 238), (60, 206)]); d.arrow([(60, 238), (10, 238), (10, 52), (20, 52)], None); d.txt(300, 232, "u goes to the car and to the model copy")
    return d.svg()


def chain():
    d = Dg("chain", 680, 140, "Actuator chain: the controller's request is limited, delayed, added to the holding command, capped as throttle or brake, turned into a force and applied to the car.")
    xs = [8, 108, 208, 308, 408, 508]
    names = [("u_req", "request"), ("limits", "u_cmd"), ("delay", "u_applied"), ("+ u_ref", "u_total"), ("throttle cap", "u_real"), ("force map", "F_act")]
    for x, (a, b) in zip(xs, names):
        d.block(x, 36, 88, 52, a, b)
    for x in xs[:-1]:
        d.arrow([(x + 88, 62), (x + 100, 62)])
    d.arrow([(596, 62), (606, 62)]); d.block(606, 36, 66, 52, "car", "m·a_B")
    d.txt(340, 116, "increments are relative to u_ref; the observer is fed the commanded input", "ts")
    return d.svg()


DIAGRAMS = {
    "loop": ("The closed loop", "What is controlled and what is measured.", loop, 1),
    "pid": ("PID structure", "Three parallel paths summed and limited.", pid, 3),
    "aw": ("Back-calculation anti-windup", "How the integrator is told about the limit.", antiwindup, 4),
    "lqr": ("LQR with integral action", "State feedback on (e, ė, η).", lqr, 5),
    "obs": ("Observer-based output feedback", "A model copy corrected by the measured gap.", observer, 7),
    "chain": ("Actuator chain", "From request to force, as exported in the run files.", chain, 2),
}
