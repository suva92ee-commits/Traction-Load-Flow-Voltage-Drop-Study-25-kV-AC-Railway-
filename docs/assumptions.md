# Input data and assumptions

All inputs live in `config/parameters.json`. Nothing here comes from measured railway
data; the values are typical orders of magnitude chosen to make the study realistic.
For a real section they should be replaced with the actual data.

## Catenary

| Item | Value | Note |
|---|---|---|
| Section length | 50 km | TSS to TSS; varied from 30 to 70 km in the spacing study |
| Impedance | 0.20 + j0.45 ohm/km | single equivalent line (overhead equipment + return circuit) |

## Traction substation

| Item | Value | Note |
|---|---|---|
| No-load voltage | 27.0 kV | varied in the source voltage study |
| Transformer | 21.6 MVA, 10 % impedance, X/R = 10 | used as the loading reference |
| Grid short-circuit level | 2500 MVA | at the 27 kV side equivalent |
| Source impedance | 0.34 + j3.65 ohm | see derivation below |

Derivation of the source impedance:

* Transformer: Z = 0.10 * 27^2 / 21.6 = 3.375 ohm. With X/R = 10 this is R = 0.34 ohm
  and X = 3.36 ohm.
* Grid: X = 27^2 / 2500 = 0.29 ohm.
* Total: R = 0.34 ohm, X = 3.36 + 0.29 = 3.65 ohm.

## Train classes

| Class | Peak power | Share at cruise | Avg speed | Power factor | Stops in section |
|---|---|---|---|---|---|
| EMU (suburban) | 3.0 MW | 45 % | 55 km/h | 0.90 | yes (3 stations) |
| Express | 4.5 MW | 70 % | 90 km/h | 0.95 | no |
| Freight | 6.0 MW | 80 % | 45 km/h | 0.95 | no |

Stations are at 22 %, 48 % and 74 % of the section length.

## Traffic scenarios (headway per direction, minutes)

| Scenario | EMU | Express | Freight | Avg load |
|---|---|---|---|---|
| Light | 60 | 120 | 120 | 9.7 MW |
| Base | 30 | 60 | 60 | 19.4 MW |
| Peak | 20 | 40 | 40 | 29.1 MW |
| Heavy | 15 | 30 | 30 | 38.8 MW |
| Congested | 12 | 24 | 24 | 48.6 MW |

The Heavy and Congested cases are stress cases. They run the substation transformers
well beyond their continuous rating and are there to show where the system breaks, not
to describe a normal day.
