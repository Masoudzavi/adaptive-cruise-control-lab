"""Text of the ten lessons. Numbers in the prose come from generated data (facts dict, built in p3_build_site.py)
or are printed by the lesson scripts; nothing numeric is typed here except definitions given in the project configs."""

M = lambda s: f"<math><mrow>{s}</mrow></math>"
LESSONS = [
 dict(n=1, title="Following at a constant distance", level="Level 2", errata="E6", topic="Gap", figure=None,
  goal="Define spacing, bumper gap and the error e, and read their signs.",
  body="""<h2>The picture</h2>
<p>A leader drives ahead; a follower must keep a set distance behind it, measuring only the gap. The controller regulates the <strong>spacing</strong>, measured front bumper to front bumper. The free distance between the cars, the <strong>bumper gap</strong>, is the spacing minus the vehicle length (4.5 m, assumed).</p>
<p>The error is """ + M("<mi>e</mi><mo>=</mo><mi>spacing</mi><mo>&#x2212;</mo><mi>desired spacing</mi>") + """. If e is positive the follower is farther away than desired and must speed up; if negative, it is too close.</p>
<h2>Run it</h2>
{script}
<p>Both desired spacings, 100 m and 15 m, are used in this project; they correspond to the two bumper gaps printed above. See the replay in the <a href="../lab.html">Lab</a> (lane view shows the bumper gap, the desired spacing and the error).</p>""",
  qa=[("Is a bumper gap of 10.5 m the same as a spacing of 10.5 m?", "No. Spacing is front bumper to front bumper, so it is the bumper gap plus the vehicle length."), ("The follower is 3 m too close. What sign does e have?", "Negative.")]),
 dict(n=2, title="From force to a linear model", level="Level 2 and 3", errata="E2", topic="Reduced model", figure=None,
  goal="See where u_ref, F_L and G_L come from and why the linear model is only valid near 20 m/s.",
  body="""<h2>Net force and its linearisation</h2>
<p>The nonlinear plant turns a command into a net force from engine torque (in second gear), drag and rolling resistance. Linearising about 20 m/s gives the command that holds that speed, u_ref, the force slope F_L and the force per unit command G_L. The corrected linear model is therefore <em>valid near 20 m/s only</em>.</p>
<h2>Run it</h2>
{script}
<p>The last line also shows the nonlinear plant's top speed: the force balance at full throttle. The source-style profiles drive the leader far beyond it, so there the nonlinear follower falls behind while the linear model does not (<a href="../replay.html">Replay and errata</a>).</p>""",
  qa=[("Why does the net force at 20 m/s and u_ref print as zero?", "u_ref is defined as the command that balances the forces at the linearisation speed."), ("What limits the follower's speed in the nonlinear model but not in the linear one?", "The force balance at full throttle in second gear (about the printed top speed).")]),
 dict(n=3, title="PID by pole placement", level="Level 2", errata="E3", topic="kD", figure=None,
  goal="Compute PID gains from a target pole pattern and check the poles.",
  body="""<h2>Design by pole placement</h2>
<p>The gains follow from the damping ratio, natural frequency and extra pole in <code>configs/controllers.yaml</code> via the mapping stated there. With the ideal derivative term the closed loop has three real poles, and the slowest sets the dominant time constant.</p>
<h2>Run it</h2>
{script}
<p>In the matched study the derivative term is replaced by an observer estimate (lesson 6), which changes the margins slightly (lesson 7).</p>""",
  qa=[("Which pole sets the dominant time constant?", "The slowest (closest to zero)."), ("Why is the check of the printed poles worth running?", "A wrong gain mapping would still give a stable-looking design; the poles show whether the design matches the target.")]),
 dict(n=4, title="Saturation and anti-windup", level="Level 2", errata="E13", topic="Rolling", figure=None,
  goal="See what the integrator does while the input is at a limit.",
  body="""<h2>Why windup happens</h2>
<p>The input is limited (here to the interval printed in the Lab's input chart). While the input sits at a limit the integrator can keep growing, so recovery is slow. Back-calculation feeds the difference between the limited and unlimited input back into the integrator.</p>
<h2>Run it</h2>
{script}
<p>The example uses the corrected linear model with an unrealistic source-style profile because it saturates long enough to show the effect; the realistic profiles barely saturate at the default braking. That is also why the mistake below belongs here: the source's "rolling" profile drives the leader far beyond what the vehicle can follow, so saturation (and windup) appear only because of that unrealistic profile.</p>""",
  qa=[("What does the integrator do without anti-windup during saturation?", "It keeps integrating the error although the input cannot respond."), ("In the printed output, which version spends longer at a limit?", "The one without anti-windup.")]),
 dict(n=5, title="LQR with integral action", level="Level 2", errata="E9", topic="poles", figure="lqr_poles",
  goal="Read the LQR gain and poles, and check the claim of equal real poles.",
  body="""<h2>State feedback with an integrator</h2>
<p>The LQR controller feeds back the error, its rate and the integral of the error. Weights Q and R come from the configs. Its closed-loop poles are not what the written report says.</p>
<h2>Run it</h2>
{script}
<p>The slow poles are a complex pair, so some overshoot is possible; "no overshoot by over-damping" cannot be concluded from the poles (it has to be checked in simulation).</p>""",
  qa=[("How can you tell the poles are not two equal real poles?", "They have a non-zero imaginary part (a complex pair)."), ("What does the CARE residual tell you?", "How well the computed gain solves the Riccati equation (numerically zero here).")]),
 dict(n=6, title="An observer from the gap alone", level="Level 3", errata="E11", topic="observer", figure="observer",
  goal="See how a rate estimate is built from the gap and where it is wrong.",
  body="""<h2>Estimating the rate</h2>
<p>The matched controllers measure only the gap. A two-state observer (poles in the config) estimates the rate of change of the error. Its model assumes the leader does not accelerate, so the estimate is biased while it does.</p>
<h2>Run it</h2>
{script}
<h2>The bias after standstill</h2>
<p>The chart shows the true spacing rate (zero once both cars are at rest) against the observer's estimate. In the last window the follower is standing still, the true rate is exactly zero, yet the estimate has drifted to {bias} m/s while the input sits at its lower limit. The controller acts on this wrong rate.</p>
<p>What the data show: the drift happens while the braking command is held at its limit and nothing moves. What the observer assumes: its model expects the follower to respond to the commanded braking, and a stopped car does not (the nonlinear plant forbids reversing). That is our reading of the cause; it is a model mismatch of the matched design, not a coding error, and it is recorded in <code>docs/ANALYSIS_NOTES.md</code>. The matched design was left unchanged on purpose.</p>
<p>Check it yourself: the table in the output above gives the error in three phases. Only the first is small.</p>""",
  qa=[("Why is the estimate nearly right while cruising?", "Nothing violates the observer's assumptions: the leader is at constant speed."), ("Which two situations break its assumptions in this run?", "The leader's braking, and the stopped follower that does not respond to the braking command.")]),
 dict(n=7, title="Frequency domain and margins", level="Level 2", errata="E4", topic="feedback", figure="bode",
  goal="Read margins, understand the lower gain margin and the delay margin.",
  body="""<h2>Loops, sensitivities, margins</h2>
<p>With the correct feedback sign, the loop is stable. The gain margin reported here is a <em>lower</em> margin: the loops are conditionally stable, they stay stable for every gain above k_min, with no upper limit in the linear model. The delay margin is the phase margin divided by the crossover frequency.</p>
<h2>Run it</h2>
{script}
<p>See all four sensitivity functions and the pole map on the <a href="../frequency.html">Frequency page</a>.</p>""",
  qa=[("What happens if the loop gain falls below k_min?", "The loop becomes unstable."), ("Can the gain be raised without bound in the linear model?", "Yes; there is no upper gain limit (delays and saturation, not modelled here, would change that).")]),
 dict(n=8, title="A fair comparison", level="Level 3", errata="E7", topic="leader", figure=None,
  goal="Compare PID and LQR on equal terms.",
  body="""<h2>Matching the study</h2>
<p>A comparison is fair only if the plant, the input limits, the leader profile, the integration step and the sensing are the same. The matched study uses the same observer poles and limits for both; the radar-rate PID uses a sensor the others do not have, so it is shown only as a reference.</p>
<h2>Run it</h2>
{script}
<p>The matched pair differs only in the control law. The reference row differs in sensing, so differences to it say nothing about PID versus LQR.</p>""",
  qa=[("Why is the radar-rate PID not part of the matched comparison?", "It measures the rate directly, which the other two do not."), ("Which matched controller keeps more room here?", "The one with the larger minimum bumper gap in the printed table.")]),
 dict(n=9, title="Robustness", level="Level 3", errata="E14", topic="Brake", figure="braking",
  goal="See how weaker braking, delay and noise change the outcome, and where collisions start.",
  body="""<h2>Sweeps</h2>
<p>The robustness study changes one parameter at a time on the nonlinear plant (grids are assumed). Mass, drag, noise and delay never caused a collision in the realistic cases; weak braking does.</p>
<h2>Run it</h2>
{script}
<p>{threshold}</p>
<p>Sensor delay and actuator delay give identical runs here because the observer is fed the commanded input; an observer fed the applied input would differ.</p>""",
  qa=[("What does a brake scale of 0.5 mean?", "The braking force per unit command is half the default."), ("Why is the unrealistic source-style profile not used for robustness?", "Its leader speeds exceed what the vehicle can follow; the study uses the realistic profiles.")]),
 dict(n=10, title="Replay, errata and testing control code", level="Level 1", errata="E1", topic="masks", figure="replay",
  goal="Reproduce a bug as written, and see what makes a test worth trusting.",
  body="""<h2>Replaying the original</h2>
<p>The historical replay runs the original equations as written. Two overlapping profile masks make the leader reverse; the "intended" profile does not. The saved results of the original belong to the profile as written.</p>
<h2>Run it</h2>
{script}
<p>The last line is a negative case: a test that cannot fail proves nothing. Each gate on the <a href="../method.html">Method page</a> has a reference value, a tolerance and, where it matters, a case that must fail.</p>""",
  qa=[("Which profile did the saved metrics of the original belong to?", "The one as written, with the overlapping masks."), ("What is a negative test for?", "To show that the check can fail when the thing it checks is wrong.")]),
]
