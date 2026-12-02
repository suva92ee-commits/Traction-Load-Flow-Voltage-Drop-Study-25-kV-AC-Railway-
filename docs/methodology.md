# Methodology

This note explains how the study is set up and how the load flow is solved, so the
numbers in the README can be traced back to equations and inputs.

## 1. What is being modelled

One feeding section of a single-phase 25 kV, 50 Hz AC railway. The section runs
between two traction substations (TSS A at chainage 0 and TSS B at the far end) with a
sectioning post (SP) at the midpoint. Trains run in both directions.

Two feeding arrangements are compared:

| Arrangement | SP | What it means |
|---|---|---|
| Bridged | closed | Both substations feed the whole section (double-end feed). |
| Isolated | open | Each substation feeds only its own half. |

The up and down tracks are represented by one equivalent line. That is a
simplification, see the limitations section.

## 2. Network model

Nodes are the two TSS buses, the SP, and one node per train, ordered by chainage.
Neighbouring nodes are joined by a series impedance

    Z = (r + jx) * distance

Each substation is an ideal source E behind a source impedance
Z_src = Z_grid + Z_transformer. The values used are derived in `docs/assumptions.md`.

A train is a constant-power load, S = P + jQ, with Q = P * tan(acos(pf)) (lagging).
An optional shunt capacitor at the SP is a constant-admittance element
Y = j * Q_c / 25^2 (rated at 25 kV, so its output falls with the square of voltage).

## 3. Solving the load flow

With node voltages V, the network equation is

    Y_bus * V = I_source - I_load(V),      I_load = conj(S / V)

and it is solved by fixed-point iteration: start from V = E at every node, compute the
load currents, solve the linear system, repeat until the largest voltage change is
below 1e-8 kV (`src/traction/model.py`).

Units: kV, MVA, ohm, km. kV / ohm gives kA and kV * kA gives MVA, so no scaling is needed.

### When there is no solution

A constant-power load can draw more power than the network can deliver. Past that
point there is no voltage that satisfies the equations and the iteration does not
converge. That is real voltage collapse, not only a numerical issue. A quick check
confirmed it: scaling one failed snapshot's train powers down in steps, the iteration
converged easily up to 95 % of the load and failed from 100 % (the iteration count rises
steeply as the limit is approached).

These time steps are counted as limit violations in the summaries and are reported
separately as `no_solution_steps`. They are left out of the min / percentile voltage
statistics because the numbers from a diverged iteration mean nothing. This is why the
voltage columns in the result tables should always be read together with
`no_solution_steps`.

## 4. Train movement and power draw

Each train class has a constant average speed through the section. Position is
`speed * time` from the entry TSS. Power depends on position:

* stopping trains (EMU): full power for 1.5 km after each station, zero power for 1.0 km
  before each station (coasting / braking), a fraction of full power elsewhere;
* trains that run through: a constant fraction of full power.

Regenerative braking is not modelled, which is conservative for voltage and
pessimistic for energy.

Services leave at a regular headway with a fixed stagger between classes and
directions. The timetable is deterministic, so the voltage pattern repeats with it
(you can see this in the time series figure).

## 5. Time-stepped study

Each scenario is simulated for 180 minutes in 30 second steps. Each step is an
independent steady-state load flow with the trains at their positions at that moment.
Recorded per step: number of trains, total load, lowest pantograph voltage and where it
occurs, highest line voltage, TSS apparent power, TSS loading against the 21.6 MVA
rating, and total losses (feeder + source impedance).

## 6. Voltage limits

Voltage limits for 25 kV AC systems follow IEC 60850 / EN 50163:

| Symbol | Voltage (kV) | Meaning |
|---|---|---|
| Umin2 | 17.5 | lowest non-permanent voltage |
| Umin1 | 19.0 | lowest permanent voltage |
| Un | 25.0 | nominal |
| Umax1 | 27.5 | highest permanent voltage |
| Umax2 | 29.0 | highest non-permanent voltage |

## 7. Studies

1. **Single train sweep** - one train at full power moved along the section.
2. **Traffic scenarios** - five traffic levels, each run with the SP closed and open.
3. **TSS spacing** - 30 to 70 km, with the same traffic per km of route.
4. **Shunt capacitor at the SP** - 0 to 8 MVAr, with Heavy traffic (benefit) and Light
   traffic (check for overvoltage).
5. **TSS no-load voltage** - 26.0, 27.0 and 27.5 kV.

## 8. Validation

`tests/test_model.py` checks the solver against an independent scalar solution of a
radial feeder, the power balance (input = load + losses), symmetry for a train at the
midpoint, the direction of effect for bridging and the capacitor, and that voltage
collapse is reported instead of hidden. The solver has not been compared against
commercial software or field measurements.

## 9. Limitations

* Up and down tracks are lumped into one line; real sections have two catenaries that
  are cross-connected at the SP and sometimes at intermediate posts.
* Train power profiles are simplified (no gradients, speed restrictions or regeneration).
* Catenary and transformer values are representative, not taken from a specific section.
* Harmonics, phase imbalance on the three-phase grid, neutral sections and
  protection are outside the scope.
* No auto-transformer (2 x 25 kV) feeding, booster transformers or on-load tap changers.
