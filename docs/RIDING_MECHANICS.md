# Riding mechanics: master specification

**Status: MAIN DOCUMENT for riding mechanics, accepted by the owner on 2026-12-24. Recovery status: PARTIAL.** Version 5, 2026-12-24. It was written from an audit of the repo documents and code, from a recovery report of the project talks of September 2026 that the owner sent, and from proposals of the project advisor, which are kept here as a backlog. The working files of that audit stay outside the repository; this document is meant to be read without them.

**Order of documents.** Where documents differ about riding mechanics, this document comes first and the product requirements (PRD) second. `ROADMAP.md` names this document as the riding mechanics authority. For everything else the PRD stays the scope authority.

**What the owner's acceptance does NOT cover:**

- Every number or formula labelled ESTIMATE.
- Every value or point marked OPEN, also inside an accepted rule (for example "sizes OPEN", "limit values OPEN").
- The advisor's proposals in section 12 and every rule marked PROPOSED.
- Code status. Accepting a rule does not build it: not built stays not built (section 10), and no work is ordered.

**Valid for:** default-branch commit `5444ba49` (2026-12-23), the state just before the change that added this document. Line numbers in the Source columns are for that commit. The same change adds a few lines to the PRD, the roadmap and three other documents, so in later versions a cited line can sit a few lines lower. This version adds no mechanic and widens no scope.

**Owner decisions of 2026-12-24.** On that day the owner: (a) accepted ten answers to the questions K1 to K10 of section 9; (b) confirmed the decisions REC-001 to REC-010 of section 1.1 as the owner's own; (c) accepted this document as the main one for riding mechanics, together with the 50 rules that until then stood only in the draft product requirements v0.1; (d) decided K11: the old wording "a single 20–30 minute Alpine route" is replaced by the real Sa Calobra road. All of these are marked **OWNER DECISION 2026-12-24**. Each answer is only as wide as the text it has in this document. The acceptance is about content: it orders no programming. It did not cover the advisor's wider proposals (drafting model and numbers, power of computer riders, first solo steps): they stay PROPOSAL.

## 1. Purpose and scope

This document collects every rule about how riding works, alone and in a group, in one place, so that every agent and developer reads the same rules.

It describes. It does not order work and it starts no roadmap stage. A rule being listed here does not mean it is built: section 10 says what the code really does.

In scope: rider input, speed, braking, cornering, line, surface, weather effects on riding, riding in a group, group scale and network rules, and what the rider display and the camera need from the simulation.

Out of scope: world building, terrain, art, HUD layout, sound design, save files, rider skill progression detail (product requirements sections 22 and 23 stay the source for those).

### How to read a rule

| Field | Meaning |
|---|---|
| ID | Stable name of the rule. |
| State | **DECIDED**: written in an active repo document other than the product requirements (source given). **OWNER DECISION 2026-12-24**: decided or accepted by the owner on that day. For a rule whose only source is the PRD, this means: until then the rule stood only in the product requirements, version 0.1 with status "Draft", and the owner accepted it together with this document. A part of such a rule that is marked OPEN or ESTIMATE is not accepted. For a rule with "owner, K…" as its source, it is one of the ten answers to K1 to K10 and is only as wide as the rule text. **also REC-00x**: the rule is also one of the decisions REC-001 to REC-010, confirmed by the owner (section 1.1). **PROPOSED**: not decided: new in this document, proposed by the advisor, or only suggested in its source. **OPEN**: undecided. `K` numbers name the questions of section 9. |
| ESTIMATE | A number or formula with no source that was read. It must be replaced or confirmed before use. |

PMA is a set of architecture notes for the time after the MVP. A rule marked DECIDED with PMA as its only source is a recorded constraint, not a product promise.

Sources: **PRD** = `docs/PRODUCT_REQUIREMENTS.md` (version 0.1, draft; sections 20 to 24 are "after MVP" and frozen as Pack Dynamics v0.1), **RPP** = `docs/ROAD_PHYSICS_PROFILE.md`, **PMA** = `docs/PERFORMANCE_MULTIPLAYER_ARCHITECTURE.md` (architecture notes), **S2** = `docs/STAGE_2_RUNTIME_CONTRACT.md`, **RM** = `docs/ROADMAP.md`, **ARCH** = `docs/archive/ROADMAP_STAGE_TREE_2026-09-29.md` (archived, not a current decision). Line numbers are for default-branch commit `5444ba49`.

### 1.1 Owner decisions recovered from the September talks

Source for every row: a recovery report about project talks of 23 Sep 2026, written by an AI assistant from those talks and sent by the owner on 2026-12-24. The report is a reconstruction in the assistant's own words; it gave the REC numbers itself. The original talks are not available (recovery status PARTIAL). Status of every row: **OWNER DECISION, confirmed by the owner on 2026-12-24; the wording comes from the recovery report**. No decision is widened beyond the text in this table.

| REC | Recovery report text (English) | Rules in this document | Note |
|---|---|---|---|
| REC-001 | The player does not physically steer left or right. | SOL-01, GRP-10 | |
| REC-002 | The player controls above all power and cadence. | SOL-01 | "Above all" does not say who brakes (K1) or what cadence does (K2). |
| REC-003 | The system chooses the riding line automatically. | SOL-23, GRP-10 | Not built. |
| REC-004 | Rider models must not pass through each other. | GRP-21, GRP-31, GRP-32 | Not built. |
| REC-005 | A change of position must come from a visible, natural manoeuvre. | GRP-14, VIS-02 | Not built. |
| REC-006 | One named commercial trainer game is the positive reference for group behaviour. | none | Reference only; in no repo document. No rule follows from it alone. |
| REC-007 | The unnatural sideways sliding of riders seen in another named trainer game is rejected. | GRP-14 | The name is in no repo document. |
| REC-008 | An open road network that allows free exploration. | none (world and route scope) | Repo documents agree in direction (PMA L19, L126-144, L229; PRD section 3.1), but the first acceptance does not require a turn choice at every junction (PRD L67; RM L71). No code. |
| REC-009 | Natural navigation instead of dominant LEFT/RIGHT messages on the HUD. | none (HUD scope) | Written into the PRD, after the paragraph on guidance overlays (PRD L576), by the change that added this document. No rule here. |
| REC-010 | Future mechanics are documented without widening the MVP. | section 5 intro, section 12 | This is the rule this document follows. |

## 2. Terms

| Term | Meaning |
|---|---|
| S | Distance along the route, in metres. |
| D | Signed side distance from the route reference line, in metres. Positive is the rider's right (RPP L85-90). |
| Road Physics Profile | The one canonical description of the road for physics: elevation, grade, curvature, width, cross-slope, surface, wetness, roughness, by S and D. |
| Fixed step | One simulation step of 0.05 s. |
| CdA | Aerodynamic drag area, m². |
| Crr | Rolling resistance coefficient. |
| Grip budget | The shared limit for braking and cornering tyre force (friction circle). |
| Corner phases | Approach, Entry, Apex, Exit. |
| Drafting | Lower air drag behind or among other riders. |
| Hold wheel | Following the rider in front at a steady short gap. |
| Churn | Needless changes of position inside a group. |
| Boxed in | No safe space to pass; a valid state. |
| Hard area / soft zone | The small space a rider and bike really take, which must never overlap / a larger zone used to plan moves, which may overlap. |
| Lateral intent | The named reason for a side move. |
| Gap reservation | A short, owned claim on a gap, so two riders do not take it at once. |
| Topology check | Test that two riders are on the same connected piece of road, not only close in 3D. |
| Authoritative state | The simulation state that decides results. Display never changes it. |

## 3. General rules

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GEN-01 | The simulation is the source of truth. Rendering, animation, camera, sound and network show its state and may run at other rates. | PMA L23; S2 L307-325 | DECIDED | Run the same inputs with display on and off; the states are identical. |
| GEN-02 | The rider display never writes to physics. | PMA L1688; PRD L679-687, L1006-1014 | DECIDED | Code review rule plus a test that toggles every display option and compares states. |
| GEN-03 | Physics runs in fixed steps of 0.05 s and gives the same result at any frame rate. | PRD L132; S2 L69-76; PMA L59 | DECIDED | Existing parity tests at 30, 60 frames per second and jitter. |
| GEN-04 | Same inputs and same start state give the same result. No random result in basic manoeuvres. | PRD L558, L755; `docs/ai/policies/CODE_PHYSICS_UNREAL.md` L28 | DECIDED | Run twice, compare every state bit for bit. |
| GEN-05 | Physics reads the road only from the Road Physics Profile, never from meshes, terrain or generated scenery. | PRD L136; RPP L11 | DECIDED | Change a mesh without changing the profile; physics results stay equal. |
| GEN-06 | SI units inside; units are named in every public interface. | `docs/ai/policies/CODE_PHYSICS_UNREAL.md` L9-10 | DECIDED | Review. |
| GEN-07 | The rider simulation works on plain data and does not need an engine actor, so the same code can run many riders or run on a server. | PMA L75-95, L1740-1773 | DECIDED | Run the simulation in a test without loading a level. |
| GEN-08 | After a long frame the simulation catches up bit by bit, in whole fixed steps, and no simulation time is lost. The size of the limit per frame is not set. | owner, K5; S2 L398, L403, L405-410; PMA L822-830 | OWNER DECISION 2026-12-24; the limit value is OPEN | Feed one long frame, for example 2 s (ESTIMATE); check the defined behaviour. |
| GEN-09 | Real power is the only source of rider energy. No rule may add watts or store unused power for later. | PRD L513-517, L811-835 | OWNER DECISION 2026-12-24 | Energy check: work in equals energy gained plus losses, in every scenario. |

## 4. Solo riding

### 4.1 Input

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| SOL-01 | The player controls power and cadence. The player never steers left or right. | PRD L156, L390-392 | OWNER DECISION 2026-12-24; also REC-001, REC-002 | Input contract has no steering field. |
| SOL-02 | Power and cadence must not be negative; zero is allowed. In the MVP they come from the keyboard and a diagnostic panel. | PRD L103-112; S2 L328-348; code `RiderInput.h` L7-19 (not negative, zero allowed) | DECIDED | Existing input controller tests. |
| SOL-03 | A trainer can later replace the test input without any change to the physics equations. | PRD L112; S2 L346-347 | DECIDED | Swap the input source in a test; same values give the same ride. |
| SOL-04 | Device input is checked before physics uses it: dropout, stale sample, spike, delay, missing cadence, short zero, reconnect. Filtering must not add energy or bend the long-term average power. | PRD L1103-1119; PMA L846-881 | DECIDED (after MVP) | Replay recorded bad samples; compare total work before and after filtering. |
| SOL-05 | The game brakes by itself. A brake for the player is a separate decision for later. The player's skill is the moment of easing off the power, and the game does not fix every mistake. | owner, K1; PRD L156, L515, L1131; RPP L151 | OWNER DECISION 2026-12-24 | With no brake input, a corner entered too fast is slowed by the game; a late ease-off still costs time or line. |
| SOL-06 | If the player brakes, the command is one number from 0 (released) to 1 (full). | RPP L151 | DECIDED as a data contract. That it stays as a command of the system is PROPOSED (advisor); a player brake is a later decision (SOL-05) | Existing brake input tests. |

### 4.2 Power, speed, cadence, gears

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| SOL-10 | Speed follows from an energy balance per step: rider work (power × drivetrain efficiency × time) minus the work of gravity along the road, rolling resistance and air drag. | PRD L114-130; code `SimulationStep.cpp`, `physics_reference/src/cycling_physics/model.py` | OWNER DECISION 2026-12-24 | Existing force, step, long-run and reference-ride tests. |
| SOL-11 | Gravity force = total mass × g × sin(road angle). Rolling resistance = Crr × multiplier × total mass × g × cos(road angle). Air drag = 0.5 × air density × CdA × relative air speed × its absolute value. g = 9.80665 m/s². | code `CyclingForces.cpp` L24-121; g is defined in `CyclingForces.h` L18 | DECIDED (as built) | Existing tests for flat, climb, descent, coasting, wind. |
| SOL-12 | With zero power the bike coasts under the same forces. | PRD L128 | OWNER DECISION 2026-12-24 | Existing coasting tests. |
| SOL-13 | Speed never goes below zero. Whether the bike may roll backwards on a climb is not decided. | PMA L803-811 | OPEN | Steep climb with 0 W: no divide by zero, no flutter around zero. |
| SOL-14 | In the MVP cadence serves the animation and the corner score. It does not change drive force. | owner, K2; PRD L121, L162; S2 L66-67 | OWNER DECISION 2026-12-24 | Two runs with equal power and different cadence give equal speed. |
| SOL-15 | Gears come after the MVP, together with the trainer. How they work is not defined. | owner, K2 | OWNER DECISION 2026-12-24; the design is OPEN | n/a |
| SOL-16 | At zero power the legs stop, even if the cadence value is not 0. | owner, K2 | OWNER DECISION 2026-12-24 | Clip check: at 0 W the crank speed in the display falls to 0 within 0.5 s (ESTIMATE). |
| SOL-17 | Rider posture (seated, standing, aero, sprint) may change CdA and the space the rider takes. Today there is one fixed CdA. | PRD L224, L1202-1219 | OWNER DECISION 2026-12-24 as an aim; values and who chooses the posture are OPEN | Same power in two postures gives two speeds that match the two CdA values. |

### 4.3 Road, cornering and line

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| SOL-20 | Every rideable point has route coordinates S and D. Physics can ask for the road state at the rider's S and D, and ahead of it. | RPP L28-37, L295-311 | DECIDED | Existing profile tests. |
| SOL-21 | Curvature and banking change through transition regions, never in one sample. Profiles with jumps are rejected. | RPP L60-66, L365-378 | DECIDED | Existing transition-rate validation. |
| SOL-22 | The rider is not tied to the road axis. A change of D changes the effective radius, the path length, the banking felt, the surface under the tyres and the margin left. | RPP L111-123; PRD L170 | DECIDED | Same corner at two D values gives two lateral limits. |
| SOL-23 | The system chooses the line automatically inside the road width. | PRD L170 | OWNER DECISION 2026-12-24 as an aim; the method is OPEN (not built); also REC-003 | Line stays inside the margins on every corner of the route. |
| SOL-24 | Effective radius = centreline radius − D (signed). Moving to the inside tightens the radius. | RPP L187; code `CornerContext.h` | DECIDED | Existing corner context tests. |
| SOL-25 | Banking helps or hurts by: support angle = −sign(curvature) × local cross-slope. No hidden safety margin in the physical limit. | RPP L101-107 | DECIDED | Existing lateral limit tests (flat, banked, off-camber). |
| SOL-26 | Braking and cornering share one grip budget: combined use = √(longitudinal use² + lateral use²); above 1 is over the limit. Air drag, gravity and rolling resistance are not tyre grip use. | PRD L183; RPP L125-147, L250 | DECIDED | Existing grip budget tests. |
| SOL-27 | Brake force is limited by tyre grip: effective friction × static normal load, cut to what the grip budget leaves. No fixed "maximum brake" constant. | RPP L163-172 | DECIDED | Existing braking tests. |
| SOL-28 | A corner error has only these results: a wider line; if the road is not wide enough, controlled slip with speed loss; time loss; a lower technique score. No crash in the MVP. | PRD L172-181; RPP L180-195; `docs/ai/policies/CODE_PHYSICS_UNREAL.md` L29-30 | DECIDED | Existing consequence tests. |
| SOL-29 | The line moves continuously to its target over the rest of the corner, never in one jump; zero forward progress gives zero side progress. | RPP L224-232 | DECIDED | Existing consequence application tests. |
| SOL-30 | Each corner is scored with eight components, and the time loss is shown beside the score. The eight components written today are those of RPP L211. | owner, K4; RPP L197-211; PRD L198-205 | OWNER DECISION 2026-12-24; retiring the older scorer is PROPOSED (advisor) | Existing technique score tests; time loss appears next to the score. |
| SOL-31 | A recommended corner speed comes from the physical lateral limit, with no hidden coefficient. | PRD L268-273; issue "M4: corner guidance, recommended speed and adjustable assists" | OWNER DECISION 2026-12-24 as an aim (not built) | Riding at the recommended speed uses 100 % or less of lateral grip. |
| SOL-32 | Riding help has two settings, set separately: how much the game corrects and how much it shows. Basic braking always works. Assists may change physics only through explicit, tested policy inputs (PRD). The number and names of levels are not settled. | owner, K10; PRD L185-196, L649-667 | OWNER DECISION 2026-12-24 for the two settings and basic braking; levels OPEN; a full OFF as a test mode is PROPOSED (advisor) | With assists at the lowest level, results equal the unassisted run. |
| SOL-33 | Corner guidance on the road (line, entry, apex, exit, grip warning) is display only. Switching it off changes nothing in the ride. | PRD L578-590, L679-687 | OWNER DECISION 2026-12-24 | Overlay on and off give equal states. |

### 4.4 Surface and weather

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| SOL-40 | Grip is not one global number. Surface type and wetness give a grip multiplier through an explicit table; wetness between 0 and 1 interpolates linearly; an unknown surface is an error. | RPP L254-268 | DECIDED | Existing grip policy tests. |
| SOL-41 | Asphalt grip multiplier: dry 1.00, fully wet 0.75. | owner, K9; RPP L268 | OWNER DECISION 2026-12-24: the numbers are provisional until there is a source | n/a until a source exists. |
| SOL-42 | The base tyre friction coefficient is a separate input owned by the caller. Its value is not written anywhere. | RPP L266 | OPEN (K9) | n/a |
| SOL-43 | Weather changes these physics inputs: wind, air density, wetness, rolling resistance multiplier, grip multiplier. Rain particles, clouds and similar are display only. | PRD L238-248; PMA L675-701 | DECIDED | Change only visual weather; physics states stay equal. |
| SOL-44 | Planned weather is a list of key points along the route, interpolated by distance. Random weather uses a seed that can be saved. | PRD L233-250; reference `weather.py` | OWNER DECISION 2026-12-24 (random mode not built) | Same seed gives the same weather. |
| SOL-45 | Wind has a direction. Today the model takes one number along the road (positive = headwind). The projection of a wind direction onto the road heading is not defined. | PRD L127, L244; code `Environment.h` L21-24 | PROPOSED: head component = wind speed × cos(angle between wind and road heading) | Ride a loop in steady wind; drag follows the heading. |
| SOL-46 | Side wind force, steering moments, crests, roughness losses, detailed tyre models, wobble and crashes are after the MVP. The road and weather data must still carry the inputs they need. | RPP L339-363; PRD L183 | DECIDED | Profile keeps vertical curvature and roughness fields. |
| SOL-47 | Gravel uses the same engine with explicit rolling resistance and grip per surface. No percentage speed cut and no second physics. Gravel values are not calibrated. | PRD L59-69 (L61: owner-approved direction of 2026-10-01) | DECIDED (owner-approved direction; values OPEN) | Existing synthetic mixed-surface test. |

## 5. Riding in a group

All rules in this section are for after the MVP (PRD L386, L562). None is built. PRD sections 20 and 24 are a frozen v0.1 specification (PRD L1233-1239); **OWNER DECISION 2026-12-24, K6:** for the description of group riding the current draft version 0.1 is in force, and new ideas go to a list for later. So the PROPOSED rules below are a backlog. The rules of this section that stood only in the draft PRD were accepted one by one by the owner on the same day and are marked so. This follows REC-010: future mechanics are written down without widening the MVP.

### 5.1 Drafting

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GRP-01 | Drafting changes the effective air drag. It is never a speed bonus and never adds power. | PRD L476; GEN-09 | OWNER DECISION 2026-12-24 | Two riders at equal power: the follower's drag force is lower, and the energy check still closes. |
| GRP-02 | Drafting needs a topology check: same or connected road segment, a sensible difference in S, matching direction (heading, PMA L666), and the same lap where laps exist. Distance in 3D alone is never enough. | PRD L486-494; heading from PMA L666 | OWNER DECISION 2026-12-24 | Two riders a few metres apart in 3D (PMA L730; for example 5 m, ESTIMATE) on two arms of a hairpin: draft factor is exactly 0. |
| GRP-03 | Distance along the road alone is not enough either: check heading, vertical separation and bridge or tunnel topology. | PMA L663-671, L728-742 | DECIDED | Rider on a bridge deck and rider on the road below, same map position: no draft, no collision. |
| GRP-04 | The draft is computed in route coordinates from the gap along S and the side offset in D between two riders that pass GRP-02 and GRP-03. | PMA L644-653 (road-space model) | PROPOSED | Unit tests on a table of gaps and offsets. |
| GRP-05 | Draft model for one rider behind another: effective CdA = CdA × (1 − r). r is largest at wheel-to-wheel gaps under 0.5 m, falls smoothly with the gap and reaches 0 at about 15 m. r is full within ±0.2 m side offset and 0 beyond about 0.8 m. Largest r about 0.30 to 0.40. | none | PROPOSED; every number is an ESTIMATE to be set from published wind-tunnel or flow-simulation data; the advisor's narrower model is in section 12.1 | Curve is continuous, never negative, never above the cap; steady-speed test matches the curve. |
| GRP-06 | With side wind the sheltered zone moves downwind: the offset is measured against the apparent wind direction, not the road direction. | PRD L482, L404 (crosswind position named) | PROPOSED (belongs to the later crosswind iteration) | In pure headwind the result equals GRP-05. |
| GRP-07 | Deep inside a bunch the reduction is larger than behind one rider. The size is not defined. | none | OPEN | n/a |
| GRP-08 | Whether the rider in front gains a small benefit from a rider close behind. | none | OPEN | n/a |
| GRP-09 | The draft factor of each rider is a debug value and is decided by the server in multiplayer. | PRD L1130, L1189-1196 | OWNER DECISION 2026-12-24 | Telemetry contains the value every step. |

### 5.2 Position, line and right of way

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GRP-10 | The player does not choose the passing side, the draft position or side corrections. The system chooses a safe path; power and cadence signal the wish to go faster or slower. | PRD L390-392 | OWNER DECISION 2026-12-24; also REC-001, REC-003 | No such input exists. |
| GRP-11 | Every side move has a named reason. The source list is open (PRD L396 "np."); for example: follow wheel, overtake left, overtake right, avoid collision, return to line, corner position, crosswind position. | PRD L396-404 | OWNER DECISION 2026-12-24 | Every side move in a log carries a reason. |
| GRP-12 | With no reason the rider holds a steady line. | PRD L406 | OWNER DECISION 2026-12-24 | Free rider on a straight: side speed stays under a threshold. |
| GRP-13 | The rider in front keeps the line by default. The overtaking rider is responsible for a safe path. | PRD L423 | OWNER DECISION 2026-12-24 | Two-rider pass: the front rider's D does not change because of the pass. |
| GRP-14 | A side move is a continuous path with limits on side speed, side acceleration, jerk and path curvature. It is never a sideways shift of the model. | PRD L461-468 | OWNER DECISION 2026-12-24 (limit values OPEN); also REC-005, REC-007 | No step exceeds the limits. |
| GRP-15 | Every planned path is checked against bicycle kinematics: no sideways motion without a matching path, no change faster than speed, curvature and grip allow. | PRD L1221-1231 | OWNER DECISION 2026-12-24 | Planner output passes the kinematic check in all harness scenarios. |
| GRP-16 | Limits for GRP-14 at normal group speed: side speed up to 1.0 m/s, side acceleration up to 2.0 m/s². | none | PROPOSED; ESTIMATE | Harness invariant "no impossible lateral acceleration". |
| GRP-17 | Riders are not placed in perfect static rows across the road unless the road, the conditions or a later tactic require it. A slightly staggered layout is preferred. | PRD L432 | OWNER DECISION 2026-12-24 | Statistics over a long straight show no fixed rows. |

### 5.3 Hold wheel and anti-churn

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GRP-20 | A rider follows a wheel automatically. | PRD L477 | OWNER DECISION 2026-12-24 | Follower at matching power keeps a steady gap. |
| GRP-21 | If the rider wants to go faster but no safe gap exists on either side, the rider stays on the wheel and real speed is limited to the space available. No teleport, no pushing others, no passing through. | PRD L421 | OWNER DECISION 2026-12-24; also REC-004 | Narrow road, faster rider behind: states "hold wheel" or "boxed in", no overlap. |
| GRP-22 | Power produced while held back is booked as wasted energy. When the gap opens the rider accelerates only on current power. | PRD L513-517 | OWNER DECISION 2026-12-24 | Energy check; no speed jump when the gap opens. |
| GRP-23 | Target gap when holding a wheel: 0.3 to 0.6 m wheel to wheel, growing with speed and on descents. | none | PROPOSED; ESTIMATE | Gap stays in the band in steady riding. |
| GRP-24 | A started manoeuvre is kept for a commitment time. The side is not changed because the other side scores slightly better for a moment. The plan changes only for a real danger or when the gap is gone. | PRD L408 | OWNER DECISION 2026-12-24 (the time value is OPEN) | Harness invariant "no oscillation above threshold". |
| GRP-25 | Positions are stabilised to limit needless churn. | PRD L478 | OWNER DECISION 2026-12-24 | Count position swaps per minute in a steady bunch. |

### 5.4 Overtaking, collision and space

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GRP-30 | Overtaking starts automatically from a difference in target speed. | PRD L479 | OWNER DECISION 2026-12-24 | Faster rider behind a slower one on a wide road passes without input. |
| GRP-31 | Collisions are prevented by prediction (relative speed, predicted position, time to conflict), not by pushing models apart after contact. | PRD L412 | OWNER DECISION 2026-12-24; also REC-004 | Harness invariant "no hard overlap". |
| GRP-32 | Each rider has a small hard area that never overlaps another and a larger soft zone for planning that may overlap in a tight group. | PRD L414-419 | OWNER DECISION 2026-12-24 (sizes OPEN); also REC-004 | Overlap test every step. |
| GRP-33 | Hard area: 0.45 m wide and 1.75 m long. Soft zone: 0.3 m more on each side and 0.5 s of travel ahead. | none | PROPOSED; ESTIMATE | n/a until confirmed. |
| GRP-34 | The solver never keeps a full wall of riders across the usable road only as a side effect of automatic positioning. | PRD L436 | OWNER DECISION 2026-12-24 | Wide road scenario: a wall does not persist. |
| GRP-35 | The system never makes a guaranteed free lane for the player and never forces several riders to give way unnaturally. | PRD L437 | OWNER DECISION 2026-12-24 | Harness invariant "no forced VIP lane". |
| GRP-36 | Being boxed in is correct when road geometry and real occupancy leave no way through. A pass is never guaranteed. | PRD L439, L455 | OWNER DECISION 2026-12-24 | Real narrowing scenario ends in "boxed in", not in a pass. |
| GRP-37 | A faster rider may use passing negotiation: detect the conflict, find a natural or predicted gap, reserve it for a short time, allow only small corrections of others that are justified on their own, hold the decision, release the reservation at the end. | PRD L443-453 | OWNER DECISION 2026-12-24 | Two riders want one gap: exactly one gets it. |
| GRP-38 | A gap reservation has an owner, a stable gap id, a creation time, a timeout, a manoeuvre type, a cancel reason, a minimum clearance and a committed flag. One gap is never granted to two riders. Ties are broken by a fixed rule, not by loop order. | PRD L1084-1101 | OWNER DECISION 2026-12-24 | Symmetric scenario gives the same winner every run. |
| GRP-39 | Planner priorities, highest first: 1 no hard collision; 2 stay on the allowed road; 3 grip and bicycle kinematics; 4 finish or safely abort a committed manoeuvre; 5 safety and stability of the local group; 6 the player's power intent; 7 draft position; 8 comfort and preferred line. A lower priority never breaks a higher one. | PRD L496-509 | OWNER DECISION 2026-12-24 | Wet corner with a tempting gap: the pass is refused. |
| GRP-40 | Prediction horizon and safety margin grow with speed and situation. A solution that works at 8 km/h is not assumed to work at 80 km/h. | PRD L560 | OWNER DECISION 2026-12-24 (values OPEN) | Same scenario at 8 and 80 km/h (PRD L560) and at one speed between, for example 40 km/h (ESTIMATE). |
| GRP-41 | Tactical blocking, if ever added, is separate logic and never a side effect of collision avoidance. | PRD L457 | OWNER DECISION 2026-12-24 | n/a (not planned). |

### 5.5 States, dropping, bridging, corners

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GRP-50 | Each rider is in exactly one state. The source gives a minimum set of candidates (PRD L1036 "Minimalny zestaw kandydatów"), so the list is open: free ride, hold wheel, search gap, reserve gap, commit pass, abort pass, return to line, bridging, dropped, emergency avoidance. Changes of state are deterministic and logged. | PRD L1032-1051 | OWNER DECISION 2026-12-24 | State log has one state per step and replays equally. |
| GRP-51 | A group is described as compact, convective, stretched, fragmenting or breakaway. The label follows from physics and position; it never steers group speed. | PRD L1053-1063 | OWNER DECISION 2026-12-24 | Removing the label changes no rider state. |
| GRP-52 | Losing the wheel, coming back and closing a gap are part of group riding. | PRD L480 | OWNER DECISION 2026-12-24 as an aim; no rules written | n/a |
| GRP-53 | A rider is "dropped" when the gap to the last wheel of the group stays above the draft range of GRP-05 for more than 5 s. A rider is "bridging" while dropped and closing the gap. | none | PROPOSED; ESTIMATE | Scripted power drop and recovery shows both states once. |
| GRP-54 | If holding the group needs more power than the player gives, the rider loses the wheel. No skill or assist prevents it. | PRD L862 | OWNER DECISION 2026-12-24 | Scripted low power on a climb: state becomes "dropped". |
| GRP-55 | Group behaviour in corners is part of group riding. | PRD L481 | OWNER DECISION 2026-12-24 as an aim; no rules written | n/a |
| GRP-56 | In a corner each rider keeps the solo corner rules of section 4.3 at their own D. The group stretches before a corner because inside riders have a smaller radius and less usable width. No passing is started in the Entry and Apex phases unless the gap was reserved before Entry. | priority order GRP-39 | PROPOSED | Hairpin scenario: no rider exceeds the grip budget, no overlap, group regroups after Exit. |
| GRP-57 | Crosswind effects and echelons, and advanced breakaway dynamics, come in a later iteration than the rules above. | PRD L482; ARCH L907 (archived) | OWNER DECISION 2026-12-24 | n/a |

### 5.6 Road space for a group

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| GRP-60 | The planner asks a road occupancy model for space and never guesses from a rendered mesh. The model gives: route progress, usable width, left and right riding edge, barriers and no-go zones, narrowings, bridges, tunnels, multi-level data, a segment or corridor id, and later a lap index. | PRD L1065-1082 | OWNER DECISION 2026-12-24 (only width and side margins exist today) | Planner never requests a D outside the edges. |
| GRP-61 | The segment and level data needed for GRP-02 and GRP-03 are stored with the route, next to the Road Physics Profile, and come from the same source data as the road levels of the world. | RPP L426-430 (extend the profile, do not replace it) | PROPOSED | Profile validation fails when two overlapping road pieces share one segment id. |
| GRP-62 | The place where the first product route passes under itself on a viaduct is a required test site for GRP-02 and GRP-03. | none | PROPOSED | Riders on the upper and lower level at the same map point: draft 0, no collision, both visible. |

### 5.7 Proof before the feature is called ready

| ID | Rule | Source | State |
|---|---|---|---|
| GRP-70 | A deterministic harness without rendering tries to break the solver. Scenario classes: two riders choosing the same escape side; two riders for one gap; a gap closing after the move began; a perfectly symmetric case; an artificial full wall on a wide road; a real narrowing; crosswind echelon across most of the road; a fast wind change; a pass attempt in a hairpin; a wet corner with a gap that is open in space but unsafe; a crest with sudden stretching; a fast descent; a very slow climb; a stopped rider; group merge and split; hairpins, bridges, tunnels and levels; different laps; a finish where "return to line" must not cost the result; power dropout and spike; rider spawn and removal; recovery from an existing overlap without an explosion. | PRD L519-545 | OWNER DECISION 2026-12-24 |
| GRP-71 | Every scenario checks: no hard overlap; no teleport; no road exit; no impossible lateral acceleration; no oscillation above threshold; no lasting artificial deadlock; no energy banking; no false cross-route interaction; no forced free lane; same inputs and state give the same result. | PRD L547-558 | OWNER DECISION 2026-12-24 |
| GRP-72 | Each rider exposes for debugging: state, lateral intent, target wheel, active reservation, time to collision, draft factor, reason for speed limiting, wasted energy, technical demand, active planner priority, route segment and progress, and the reason for start, cancel and end of each manoeuvre. | PRD L1121-1138 | OWNER DECISION 2026-12-24 |
| GRP-73 | Every important incident can be replayed offline from start states, physical parameters, input history, route and weather state, segment ids, seed and state changes. | PRD L1140-1156 | OWNER DECISION 2026-12-24 |

### 5.8 Who the other riders are

| ID | Rule | Source | State |
|---|---|---|---|
| GRP-80 | Group riding comes first with riders controlled by the computer, after the MVP. The network comes after that. | owner, K7; PRD L386, L544 | OWNER DECISION 2026-12-24 |
| GRP-81 | If computer riders exist, they use the same physics, the same road rules and the same planner as the player, and their power comes from a power plan, never from a speed target. | GEN-09; PRD L811-835; advisor proposal, section 12.2 | PROPOSED |

## 6. Group scale and network

All rules are for after the MVP. None is built. The MVP is single-player (PRD L342; PMA L7, L1805).

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| NET-01 | A group of 50 to 100 riders does not use a full rigid-body bike per rider. Ordinary group movement uses a cycling-specific road-space model (envelope, segment, S, side offset, relative speed, local neighbours). | PMA L640-655, L1422 | DECIDED | Simulation time per step is measured for 100 riders. |
| NET-02 | Riders are indexed by road segment and ordered by S, so each rider checks only local neighbours. No all-pairs comparison. An optimisation never changes results with the frame rate. | PMA L657-661; PRD L1158-1171 | DECIDED | Cost grows about linearly over the measured rider counts, for example 10 to 300 (ESTIMATE for the range and for "linearly"); results equal a brute-force reference. |
| NET-03 | Rider counts of 1, 10, 50, 100 and 300 are measured: game thread, render thread, GPU, spikes, simulation time, animation cost, draw calls, memory, network cost. 300 is a stress test, not a product promise. | PMA L1275-1298 | DECIDED | The measurement itself. |
| NET-04 | A rider's position is lane or segment + S + side offset. World coordinates are derived for display. | PMA L97-124 | DECIDED | Snapshot format carries no world position as truth. |
| NET-05 | In multiplayer the server owns: road position, speed, valid inputs, collision and contact rules, drafting and other gameplay effects, timing and results. The client is never the only source of truth for gap availability, draft factor, group position, avoidance result, boxed-in status or the final path of a manoeuvre. | PMA L461-474; PRD L1187-1200 | DECIDED | A modified client cannot change a result. |
| NET-06 | Only meaning is sent, not looks: rider id, segment, S, side offset, speed, power, cadence, state flags, server tick, last processed input. No wheel angles, pedal bones or particles. | PMA L476-504 | DECIDED (format and packing deferred) | Display is rebuilt from the snapshot alone. |
| NET-07 | Input sampling, local prediction, physics step, server step, snapshot rate, remote interpolation and rendering are separate clocks. No rule may assume two of them are equal. | PMA L506-520 | DECIDED | Change the snapshot rate; physics results stay equal. |
| NET-08 | A server correction changes the authoritative state at once; the visible rider may be smoothed towards it. The source says this "may need road-constrained visual reconciliation" (PMA L972), because a straight line could cut through terrain or across a hairpin. Smoothing never feeds back. | PMA L530-539, L957-972 | DECIDED | Correction inside a hairpin: the visible path stays on the road. |
| NET-09 | Inputs carry a rising sequence or tick number. The server rejects stale, impossible or malicious input. Old data never overwrites new data. | PMA L522-528, L897-912, L992-999 | DECIDED | Replay reordered and duplicated packets. |
| NET-10 | Relevance has three separate kinds: gameplay (drafting, interaction, contact; by connected road, S and heading), visual (who is drawn; by distance, visibility, screen size) and session (results, map, timing). A rider across a valley can be visible and not gameplay-relevant. | PMA L583-634 | DECIDED | Hairpin scenario: opposite arm visible, draft 0. |
| NET-11 | Tests should cover bad networks. The source lists "Suggested future profiles" (PMA L1302): about 30 ms with no loss; 80 ms with up to 1 %; 150 ms with 5 %; 300 ms with about 10 % (PMA L1309 "~10%"); 500 ms with 10 % or more. | PMA L1300-1314 | PROPOSED in the source (suggested profiles, not a decision) | Run the group harness under each profile. |
| NET-12 | When performance is short, graphics are reduced before simulation correctness. | PMA L1395, L1818 | DECIDED | Quality drop leaves states unchanged. |
| NET-13 | Two riders that end at the same road position after a correction are separated by a fixed rule. | PMA L1039-1046 | DECIDED (the rule itself is OPEN) | Forced overlap resolves the same way every run. |
| NET-14 | Before ranked play it must be decided whether autopilot quality is the same for everyone, limited to a common range, or active only outside ranked modes. | PRD L1173-1185 | OPEN | n/a |
| NET-15 | The choice of replication technology is deferred; riding rules must not depend on it. | PMA L543-579 | DECIDED | Review. |

## 7. What the rider display and the camera need from the simulation

The display reads, it never writes (GEN-02).

| ID | Rule | Source | State | How it would be tested |
|---|---|---|---|---|
| VIS-01 | The MVP shows one rider and one bike with: pedalling driven by cadence, lean of rider and bike in corners, posture that changes with the situation, and a coasting animation. | PRD L216-225 | OWNER DECISION 2026-12-24 | Visual check plus VIS-03 signals logged next to the clip. |
| VIS-02 | A line change is shown as yaw, a visible turn of the handlebar and lean, so automatic guidance looks like real bike handling. | PRD L470 | OWNER DECISION 2026-12-24; also REC-005 | Side move in the state appears in the pose within one display frame. |
| VIS-03 | The simulation offers one read-only set of values for the display: speed, S, D, cadence, power, brake command, grade, signed curvature at the rider and ahead, corner phase, surface and wetness, and the unused part of the current fixed step. | ARCH L619, L660-664 (archived); local animation notes | PROPOSED | The display builds with no other access to the simulation. |
| VIS-04 | Lean shown = atan(speed² × curvature ÷ g), smoothed, with a cap of 40 degrees. Steering shown = atan(wheelbase × curvature). Both are display values and are never read by physics. | none (local animation notes) | PROPOSED; both formulas, the cap and the smoothing time are ESTIMATES | Hairpin at several speeds: lean stays under the cap and has no jump. |
| VIS-05 | The display may place the rider between two fixed steps (20 per second) but never beyond the known authoritative distance, unless a prediction design is approved later. Reset and large jumps may snap. | S2 L307-325 | DECIDED | Display position never leads the authoritative S. |
| VIS-06 | Seated or standing: who decides (a player input or a display rule from power and grade). | none | OPEN | n/a |
| VIS-07 | Two switchable views: behind the rider, and from the rider or the handlebar. Both stay readable on climbs, descents, corners and in rain. | PRD L207-214 | OWNER DECISION 2026-12-24 (camera height and angle OPEN) | Frames from both views in the listed conditions. |
| VIS-08 | The camera takes its position from the displayed rider, with its own smoothing. In the rider view the horizon does not roll with the full lean: the camera rolls by at most 30 % of the lean. | none (local bike plan) | PROPOSED; ESTIMATE | Recorded corner: horizon roll stays under the bound. |
| VIS-09 | Far riders may share coarse animation states (seated low, medium, high cadence; standing; coasting); near riders keep their own cadence and state. Animation cost per rider follows a significance value and may be reduced without any change to physics. | PMA L391-441 | DECIDED (after MVP) | Lower animation rate; physics states stay equal. |
| VIS-10 | Every state that the player cannot feel on a trainer and that matters for a decision is shown: boxed in, searching for a gap, pass corridor, draft pocket, hold wheel, losing the wheel, group compression, crosswind, low grip. Order of means: world and animation first, then a mark on the road, then a small HUD element, text last. | PRD L929-1004 | OWNER DECISION 2026-12-24 (after MVP for group states) | User test: the player can say what happened and why. |
| VIS-11 | A missing or late cosmetic asset never removes a rider from the simulation; a default rider and bike are shown. | PMA L1721-1734 | DECIDED (after MVP) | Remove an asset; the rider still races. |

## 8. Stages

The active roadmap has M0 to M10 (RM L49-61). It names no stage for group riding or multiplayer and gives no order after the MVP (RM L663-669).

| Stage | Riding content | Rules | State of the stage |
|---|---|---|---|
| M1 Physics Core | Speed model, fixed step, reference ride | GEN-03, GEN-04, SOL-10 to SOL-12 | Done (RM L548-550) |
| M2 Playable Runtime | Keyboard input, pawn moves along the route | SOL-01, SOL-02 | Done (RM L552-554) |
| M3 Route and World Foundation | Road Physics Profile for the real route | GEN-05, SOL-20, SOL-21 | In progress |
| M4 Cornering Technique | Grip budget, braking, line, consequences, score, recommended speed, assists, guidance | SOL-22 to SOL-33, SOL-40 | OWNER DECISION 2026-12-24, K3: partly done. The library is ready and has tests; the rest does not exist. (The library is not used by the game; the rest stays blocked by M3.) |
| M5 HUD and Session | Ride data on screen | not in this document | Not started |
| M6 Rider, Bike and Cameras | Rider display and cameras | VIS-01 to VIS-08 | Roadmap: after M5. OWNER DECISION 2026-12-24, K8: the rider work is an approved additional track; the order of the stages does not change |
| M8 Weather and Audio | Weather inputs to physics | SOL-43 to SOL-45 | Not started |
| After MVP, no stage name | Trainer input; group riding; scale; network; crosswind and echelons later still | SOL-03, SOL-04, section 5, section 6 | Not started; order OPEN (K7) |

## 9. Open questions

| # | Question | Rules | See |
|---|---|---|---|
| 1 | ~~Who brakes: system, player or both?~~ Answered: OWNER DECISION 2026-12-24. | SOL-05, SOL-06 | K1 |
| 2 | ~~What does cadence do physically, and are there gears?~~ Answered: OWNER DECISION 2026-12-24. | SOL-14, SOL-15, SOL-16 | K2 |
| 3 | ~~What is the true state of M4?~~ Answered: OWNER DECISION 2026-12-24. | section 8 | K3 |
| 4 | ~~Which corner score definition is the rule?~~ Answered: OWNER DECISION 2026-12-24. | SOL-30 | K4 |
| 5 | ~~Is catch-up after a long frame limited?~~ Answered: OWNER DECISION 2026-12-24. | GEN-08 | K5 |
| 6 | ~~Does this document replace PRD sections 20 to 24, and may it add rules to the frozen v0.1?~~ Answered: OWNER DECISION 2026-12-24. | section 5 | K6 |
| 7 | ~~Group riding with computer riders, or only with other players? In which order?~~ Answered: OWNER DECISION 2026-12-24. | GRP-80, GRP-81 | K7 |
| 8 | ~~How is the current rider work recorded against the roadmap?~~ Answered: OWNER DECISION 2026-12-24. | section 8 | K8 |
| 9 | ~~Are the grip numbers accepted, and what is the base friction value?~~ Answered: OWNER DECISION 2026-12-24. | SOL-41, SOL-42 | K9 |
| 10 | ~~One assist scale or two; is there an OFF level?~~ Answered: OWNER DECISION 2026-12-24. | SOL-32 | K10 |
| 11 | Draft numbers: which published data is the reference? Is there a larger benefit inside a bunch and a small one for the rider in front? | GRP-05 to GRP-08 | none |
| 12 | Sizes: hard area, soft zone, side limits, commitment time, hold-wheel gap. | GRP-16, GRP-23, GRP-24, GRP-33 | none |
| 13 | May the bike roll backwards at zero speed? | SOL-13 | none |
| 14 | Seated or standing: who decides? Camera height and angle of the rider view? | VIS-06, VIS-07 | none |
| 15 | ~~One document described the first route as "a single 20–30 minute Alpine route" (PMA L27) while the product route is the real Sa Calobra road (PRD L24). Which text is corrected?~~ Answered: OWNER DECISION 2026-12-24: the real Sa Calobra road; PMA L27 is corrected by the change that added this document. | SOL-41 | K11 |
| 16 | ~~Natural navigation instead of LEFT/RIGHT messages (REC-009) has no rule in any repo document. Where is it written?~~ Answered: in the PRD, by the change that added this document. | none | REC-009 |
| 17 | The commitment time "1–2 s", automatic braking when boxed in, and the other recovered proposals: accept, change or drop? | GRP-24, SOL-05 | section 12.4 |

Questions 1 to 10, 15 and 16 were answered by the owner on 2026-12-24. Each answer is only as wide as the rule text it has in this document. Questions 11 to 14 and 17 are open.

## 10. What exists in code today

Short form of the audit. "Tested" means test files exist on the default branch. The 391 Python reference tests passed on 2026-12-24; the output of that run is kept outside the repository. **They ran on Python 3.12.10, while the package asks for Python 3.14 or newer**, so the run was outside the supported version; it is a local run with no CI run id. The C++ tests were not run, because they need the engine: their result today is UNKNOWN. A status from the September talks ("Stage 4C finished") is history, not proof.

- **Runs in the game:** power and cadence input from the keyboard; the speed model (gravity, rolling resistance, air drag, along-road wind, coasting); the fixed 0.05 s step; movement along the route.
- **Built and tested as a library, not used by the game:** Road Physics Profile, corner phases, lateral limit with banking, surface and wetness grip table, shared grip budget, brake command and tyre-limited brake force, corner consequences (wider line, controlled slip), side position D in the state, the corner technique score.
- **Two parts of that library are "IMPLEMENTED, PARTLY TESTED":** the check that rejects a jump in curvature has no test that reaches the rejection (grade and cross-slope are tested); no test shows the look-ahead itself producing the Apex or Exit phase (tests cover Outside, Approach and Entry; later tests set Apex and Exit by hand).
- **Not confirmed by direct reading:** that no brake key exists. The key mapping is a binary asset that was not opened; the statement rests on the code, where no input action sets the brake.
- **Partly there:** planned weather by distance (reference model only); mixed surface (synthetic, not calibrated); HUD (diagnostic overlay only).
- **Not built:** automatic line choice, recommended speed, assists, corner guidance, gears, posture, wind direction, random weather, every group rule, every network rule, cameras, rider display in the repo, the value set of VIS-03.

## 11. Change log

| Date | Change |
|---|---|
| 2026-12-24 | Versions 1 to 3, outside the repository: first draft from the audit; corrections of two independent audits; the decisions REC-001 to REC-010 added; the ten answers K1 to K10 marked as owner decisions, only as wide as the accepted text. |
| 2026-12-24 | Version 4, outside the repository: accepted by the owner as the main document for riding mechanics. REC-001 to REC-010 confirmed by the owner. 50 rules changed from "DECIDED in draft PRD v0.1" to "OWNER DECISION 2026-12-24"; no rule text changed. Order of documents added. |
| 2026-12-24 | Version 5, the first version in the repository. K11 decided by the owner (the real Sa Calobra road). References to working files outside the repository removed or reworded. No rule text, source or test text changed. Not accepted: every ESTIMATE, every OPEN value, the proposals of section 12, code status. |

## 12. Backlog: proposals, not decisions

Everything in this section is a **PROPOSAL**, except row BKL-A1, which the owner decided on 2026-12-24. The owner's acceptance of 2026-12-24 did not cover the rest of this section. Source: proposals of the project advisor of 2026-12-24 (kept outside the repository), unless another source is named. Nothing here is decided, nothing here orders work, and stages M4 to M10 are not started by it. The owner accepts, changes or drops each item.

### 12.1 Drafting model (PROPOSAL)

| ID | Proposal | Numbers |
|---|---|---|
| BKL-D1 | One table gives the factor on CdA from the wheel gap along the road and the side offset, with a smooth fall to no effect. | Shape only. |
| BKL-D2 | The topology check comes first (GRP-02, GRP-03). No table lookup for riders that fail it. | none |
| BKL-D3 | Drafting is never a speed bonus and never adds power (same as GRP-01). | none |
| BKL-D4 | With several riders ahead, take the largest single shelter. Do not add shelters together. | none |
| BKL-D5 | Start value for the largest shelter: 0.30. | ESTIMATE |
| BKL-D6 | Range 15 m along the road; side limits 0.2 m (full) and 0.8 m (none). | ESTIMATE |
| BKL-D7 | Benefit for the rider in front: 0 at first. | ESTIMATE |

Published figures named by the advisor. **Paper not read** for every row: the advisor knows them from search results only, and all four links refused access on 2026-12-24 (three answered 403, one 404; no login or block was gone around). No number below may be called a fact until someone reads it in the paper and quotes the page or table.

| Paper | Figure as reported | State |
|---|---|---|
| Blocken and others, 2013 | Drag reduction for the rear rider of 27.1 %, 23.1 % and 13.8 % at a 0.01 m gap; gaps studied 0.01 to 1 m | paper not read |
| Barry and others, 2014 | Up to 49 % for the rear rider and 5 % for the front rider | paper not read |
| Work on gap and side offset (TU Delft repository) | Effect of gap and side offset | paper not read |
| van Druenen and Blocken, 2021 | 7.5 % saving on a climb steeper than 7 % at 6 m/s | paper not read |

### 12.2 Computer riders (PROPOSAL)

| ID | Proposal |
|---|---|
| BKL-A1 | Computer riders come first, after the MVP; the network comes after them. **OWNER DECISION 2026-12-24, K7; no longer a proposal (rule GRP-80).** |
| BKL-A2 | They use the same physics and the same planner as the player (same as GRP-81). |
| BKL-A3 | Their power comes from a plan: watts per kilogram times mass, corrected for climb and descent, with a recorded random seed. Never from a target speed. Never silently matched to the player. |
| BKL-A4 | First step with two riders: follow a wheel, lose the wheel, one pass. |

### 12.3 First solo steps on one dry corner (PROPOSAL)

These steps need an accepted physics profile of that road section and the owner's decision, because the roadmap says M4 is blocked by M3 (RM L54).

| Step | Content |
|---|---|
| 1 | Read-only values for the rider animation (see VIS-03). |
| 2 | The road profile of the section. |
| 3 | Recommended speed (does not exist today) and braking by the system. |
| 4 | Line choice, the results of a mistake, the score. |

### 12.4 Proposals recovered from the September talks (PROPOSAL unless a repo document decides them)

Source: section 3 of the recovery report (see section 1.1), which calls them proposals. Where a repo document also states the rule, both sources are named; the state is the one of the matching rule in this document.

| Recovered item | Repo document | State | Rule here |
|---|---|---|---|
| Lateral intent: every side move has a named reason | PRD L396-406 | OWNER DECISION 2026-12-24 | GRP-11, GRP-12 |
| Commitment to a started manoeuvre | PRD L408 | OWNER DECISION 2026-12-24 | GRP-24 |
| Commitment time of 1 to 2 s | none (recovery report only) | PROPOSAL | GRP-24 (value OPEN) |
| Yaw and lean shown with a line change | PRD L470 | OWNER DECISION 2026-12-24 | VIS-02 |
| Automatic braking when the rider is boxed in in a group | PRD L515 and L1131 name it in passing; no rule | PROPOSAL for this group case (the owner decided on 2026-12-24 only that the game brakes by itself, SOL-05) | SOL-05 (K1) |
| Gap reservation | PRD L1084-1101 | OWNER DECISION 2026-12-24 | GRP-37, GRP-38 |
| No static wall | PRD L436 | OWNER DECISION 2026-12-24 | GRP-34 |
| No VIP lane | PRD L437 | OWNER DECISION 2026-12-24 | GRP-35 |
| No energy banking | PRD L511-517 | OWNER DECISION 2026-12-24 | GEN-09, GRP-22 |
