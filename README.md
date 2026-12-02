# Traction Load Flow & Voltage Drop Study (25 kV AC Railway)

A load flow study of a 25 kV, 50 Hz AC railway feeding section: how low does the
voltage at the train's pantograph get when several trains share the line, and what
helps?

The model is written in Python from scratch (no power-system package), run over a
3-hour simulated timetable at five traffic levels, and the results are exported as
CSV, SQLite and Excel so they can be queried or put into a BI tool.

![Single train voltage profile](results/figures/fig01_single_train_voltage_profile.png)

## Why I did this

My background is electrical engineering and I am moving towards data analysis. I had
already done a load flow and voltage profile project on a 33/11 kV distribution
network and wanted to try the same idea on something with a moving load. A railway
is a nice example: the "load" is a train that changes position and power every few
seconds, so a single snapshot is not enough, and you end up with a proper time series
to analyse.

## What the study looks at

* One feeding section, 50 km long, fed from a traction substation (TSS) at each end,
  with a sectioning post (SP) in the middle.
* Three train types (suburban EMU, express, freight) running both ways.
* Two feeding arrangements: **bridged** (SP closed, both substations feed the whole
  section) and **isolated** (SP open, each substation feeds its own half).
* Five traffic levels from Light to Congested.
* Limits from IEC 60850 / EN 50163: lowest permanent voltage 19.0 kV, lowest
  non-permanent 17.5 kV, highest permanent 27.5 kV.

Questions I wanted answered:

1. How much does a single train drop the voltage, and where on the section is the worst place?
2. At what traffic level do we start to break the voltage limit, and is it different with the SP open or closed?
3. Is the voltage the first problem, or is it the substation transformer?
4. What happens if the substations are placed further apart?
5. Does a shunt capacitor at the SP, or a higher substation voltage setting, help?

## Results

All numbers below come from `results/tables/` and are for the assumed inputs described
in [docs/assumptions.md](docs/assumptions.md). They show how the system behaves, not
how any particular real line performs.

### Single train

The worst place for a train is the middle of the section, about 25 km from either
substation. With the substation at 27.0 kV, a 6 MW freight train at mid-section sits at
about 25.8 kV with the SP closed and 24.3 kV with it open. One train on its own is never
a problem; trouble comes from several trains at once.

### Traffic levels

![Compliance by scenario](results/figures/fig04_compliance_by_scenario.png)

| Scenario | Avg load (MW) | Feeding | Lowest voltage (kV) | Time below 19 kV | Peak TSS loading | Steps with no solution |
|---|---|---|---|---|---|---|
| Light | 9.7 | Bridged | 24.7 | 0 % | 63 % | 0 |
| Light | 9.7 | Isolated | 23.4 | 0 % | 80 % | 0 |
| Base | 19.4 | Bridged | 23.4 | 0 % | 80 % | 0 |
| Base | 19.4 | Isolated | 18.6 | 0.8 % | 114 % | 0 |
| Peak | 29.1 | Bridged | 22.0 | 0 % | 110 % | 0 |
| Peak | 29.1 | Isolated | 19.7 * | 1.4 % | 115 % | 5 of 361 |
| Heavy | 38.8 | Bridged | 18.9 | 5.0 % | 135 % | 0 |
| Heavy | 38.8 | Isolated | 14.6 * | 38.2 % | 170 % | 72 of 361 |
| Congested | 48.6 | Bridged | 14.2 * | 100 % | 181 % | 22 of 361 |
| Congested | 48.6 | Isolated | n/a * | 100 % | 168 % | 314 of 361 |

\* Some time steps had no load flow solution (voltage collapse). Those steps count as
violations in the "time below 19 kV" column but are left out of the voltage and loading
columns, so for these rows the lowest voltage is optimistic. See
[docs/methodology.md](docs/methodology.md#when-there-is-no-solution).

What stood out:

* **Closing the SP is worth a lot.** At Base traffic the lowest voltage with the SP open
  is 18.6 kV, with it closed it never goes below 23.4 kV. At Peak traffic the isolated
  arrangement has time steps where the load flow has no solution at all.
* **The transformer limit comes before the voltage limit.** At Peak traffic with the SP
  closed the voltage is fine (22.0 kV minimum) but a substation is already at 110 % of its
  21.6 MVA rating. Looking only at voltage would have hidden this.
* **Collapse is sudden.** Going from Peak to Heavy to Congested the lowest voltage does
  not fall smoothly; once the line cannot deliver the demanded power, there is no
  operating point.

![Lowest-voltage snapshot, Peak traffic](results/figures/fig02_worst_snapshot_peak.png)

![Voltage over time](results/figures/fig03_voltage_timeseries.png)

### Substation spacing (Peak timetable; longer sections hold more trains)

![Spacing sensitivity](results/figures/fig06_spacing_sensitivity.png)

With the SP closed the section is fine at 30, 40 and 50 km, marginal at 60 km (lowest
voltage 18.97 kV) and fails at 70 km, where most time steps have no solution. Energy
lost in the feeder and transformers goes from about 2.3 % at 30 km to 6.1 % at 50 km
and 10 % at 60 km, because longer sections carry more trains each and the same current
flows through a longer line.

### Shunt capacitor at the sectioning post

![Capacitor study](results/figures/fig07_capacitor_study.png)

For Heavy traffic with the SP closed, a 2 MVAr capacitor at the SP lifts the lowest
voltage from 18.9 kV to 19.6 kV, which removes the violation, and 4 MVAr lifts it to
20.2 kV. The catch is Light traffic: the same capacitor pushes the line voltage up to
27.1 kV at 2 MVAr, 27.8 kV at 4 MVAr (over the 27.5 kV limit) and 29.3 kV at 8 MVAr (over
the 29 kV non-permanent limit). So in this model a fixed capacitor has a narrow useful
range, and anything bigger would need switching or a controllable compensator.

### Substation voltage setting

For Heavy traffic with the SP closed, the share of time below 19 kV is 41.6 % at a 26.0 kV
no-load voltage, 5.0 % at 27.0 kV and 0 % at 27.5 kV. A higher setting helps, but at Light
traffic the highest line voltage with 27.5 kV is already 27.43 kV (bridged) and 27.50 kV
(isolated), right at the permanent limit, so there is not much room to go higher.

## How it works (short version)

Trains are constant-power loads. The network (two substations, the sectioning post and
one node per train) is solved at every 30 s time step with a fixed-point iteration on
the nodal admittance matrix. If the iteration cannot converge, that time step is
recorded as voltage collapse instead of being forced to a number. The full description,
with equations, is in [docs/methodology.md](docs/methodology.md).

## Drawings

Three A3 drawings of the system that was studied are in [drawings/](drawings/). The
DXF files open in AutoCAD (or any CAD viewer); the combined PDF is for quick viewing.

| Sheet | Drawing | Content |
|---|---|---|
| TLF-001 | Single line diagram, 25 kV feeding section | TSS A, sectioning post, TSS B, catenary, example trains, chainage and dimensions |
| TLF-002 | Single line diagram, traction substation | 132 kV incoming bus, 132/27 kV traction transformer, 27 kV bus, two catenary feeders, arresters, CTs, PT |
| TLF-003 | Feeding arrangements | Bridged (SP closed) against isolated (SP open), with the main results from this study |

![Sheet 1](drawings/preview/TLF-001_feeding_section_sld.png)

These are study drawings (not to scale, not for construction). The incoming 132 kV level
and the equipment layout are assumed, only the 27 kV side impedances and ratings are
the ones used in the load flow. To regenerate them: `python drawings/build_drawings.py`.

## Project structure

```
traction-load-flow-study/
├── config/parameters.json        all inputs (line, substation, trains, scenarios)
├── src/traction/
│   ├── model.py                  network model and load flow solver
│   └── scenarios.py              train movement, power profile, time-stepped simulation
├── run_study.py                  runs every study, writes tables, figures and Excel file
├── tests/test_model.py           unit tests for the solver and the train model
├── data/processed/               simulation output (time series + scenario table)
├── results/
│   ├── figures/                  charts used in this README
│   ├── tables/                   CSV result tables
│   └── traction_study_summary.xlsx
├── sql/                          schema, loader and example queries (SQLite)
├── drawings/                     A3 drawings (DXF + PDF + PNG previews) and the script that makes them
└── docs/                         methodology and assumptions
```

## Running it

```bash
pip install -r requirements.txt
python run_study.py          # takes under a minute, regenerates everything in results/ and data/processed/
pytest -q                    # run the tests
python sql/load_to_sqlite.py # optional, builds sql/traction.db for the example queries
python drawings/build_drawings.py   # optional, regenerates the DXF/PDF drawings (needs ezdxf)
```

Change `config/parameters.json` to try other line lengths, train mixes, headways or
substation settings, then run `run_study.py` again.

### SQL

`sql/queries.sql` has six example queries on the time series: compliance by scenario,
worst time step per case, where along the line the lowest voltage occurs, how often a
transformer is over its rating, the voltage gain from closing the SP, and a moving
average. The two CSV files in `data/processed/` (`dim_scenario.csv` and
`timeseries_all_scenarios.csv`) are laid out as a small dimension/fact pair, so they
can be loaded straight into a BI tool such as Power BI for a dashboard.

## Limitations

This is a simplified steady-state model, good for comparing options and seeing trends,
not for designing a real section.

* Input data are assumed, typical-order values, not measurements from a real railway.
* The two tracks are represented by one equivalent line.
* Train power depends on position only: no gradients, speed limits or regenerative braking.
* The load flow is single-phase and ignores harmonics and three-phase unbalance on the grid side.
* The solver is checked against hand calculations and an independent scalar solution in
  the tests, but not against commercial software or field data.

## Possible next steps

* Model both tracks with cross-bridging at the sectioning post.
* Replace the position-based power profile with a speed-time (traction) simulation.
* Add 2 x 25 kV auto-transformer feeding for comparison.
* Compare the solver output with a commercial power-system tool on the same network.
* Build a dashboard on the CSV files.

## Author

Suvadeep Mallik
