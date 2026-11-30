# Adult breath-hold sessions of 2026-11-30 at low perfusion: not evaluable for the bend; R falls with the perfusion

Script: `experiments/apnea_low_perfusion_20261130.py`. Pairs: `tools/spo2_bias_analysis.py SUBJ01`. Outputs in
`captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261130/` (not versioned): `pairs.csv`,
`clip_oximeters_eye.csv`, `combined_reference.csv`. Previous night: `docs/apnea_r_slope_20261129.md`.

Slopes follow `docs/nomenclature.md` §3.1: the b of SpO2 = a − b·R, positive, in points of SpO2 per unit of R.

## Summary

- **Not evaluable for the bend**, by the rule fixed before the session: the combined reference has one level
  below 95 % at 13:16 and none at 13:50 (four were needed). The saturation hardly went down: the Elera showed
  93–94 % in 20 readings out of 33 minutes.
- **At low perfusion the home oximeters stop agreeing.** Spread of the kept devices: 2.7 points (median) at 13:16,
  against 1.7 the night before; they agree within 2 points in 34 % of the instants (73 % the night before). The
  combined reference is weaker than on 2026-11-29.
- **The slope of the 95–99 % band reproduces**: 28.5 / 29.4 / 33.4 (82:5C / 87:A4 / 74:4C) at 13:16, against
  28.6 / 30.8 / 32.5 the night before.
- **Alex's suspicion holds: R depends on the perfusion.** At the same combined reference, R is lower with PI
  0.5–1.5 % than with PI 4–7 %, so the shipped line reads higher: by 0.4 to 1.9 points at 94–98 % on 82:5C and
  87:A4, by 1.5 to 3.5 points on 74:4C.
- **The difference follows the correlation r of the R-METHOD-2 regression**, which falls with the PI (0.94–0.98
  against 0.999). Dividing R by r removes it at 96–98 % on two boards (−0.4 to +0.6 point left) and about half of
  it elsewhere. This is what the attenuation of a regression slope by noise in its regressor predicts; the
  library's rationale §18 lists it as a candidate and it had not been measured.
- **Not proven:** the reference oximeters were at low perfusion too, and disagreed. The clean test needs no
  reference: the MS100 at a fixed SpO2 with its Pulse Amp swept down; R must not move.

Nothing changes in the library. If the simulator confirms it, the R estimator has a bias that grows as the
perfusion falls, and it reads high: the unsafe direction, in the patients (low perfusion) where it matters most.

## The sessions

SUBJ01, sitting at home, perfusion lowered on purpose (Raynaud). Same boards, probes, fingers and oximeters as
on 2026-11-29; fw 0.34 / lib 0.124b; HGAC reported ON by the six recorders.

| Session | Length | Board | Usable pairs | PI, median | r, median |
|---|---|---|---|---|---|
| 13:16 | 21 min | 82:5C | 1099 | 1.05 % | 0.970 |
| | | 87:A4 | 1099 | 1.40 % | 0.980 |
| | | 74:4C | 1026 | 0.95 % | 0.963 |
| 13:50 | 12 min | 82:5C | 556 | 0.76 % | 0.945 |
| | | 87:A4 | 578 | 0.92 % | 0.959 |
| | | 74:4C | 89 | 0.51 % | 0.820 |
| 2026-11-29, 23:31 | 8.5 min | three boards | 475–489 | 4.3–5.6 % | 0.998–0.999 |

At 13:50 the 74:4C published SpO2 in 89 pairs of 605: r under the validity gate (0.8) most of the time.

Elera readings per level: 13:16 — 93: 7, 94: 13, 95: 56, 96: 69, 97: 248, 98: 187, 99: 519; 13:50 — 95: 18,
96: 23, 97: 93, 98: 104, 99: 318. Five readings of 81 % at 13:26 left out (OCR; R at its baseline). No series
notes were typed.

Snapshots: 1331 copied from the phone, 932 inside the two sessions. Read by eye: every one within 10 s of an
Elera reading of 96 % or less and one in five elsewhere, 383 in all (five readers; 20 tiles re-read
independently: 60 of 60 values equal).

## Combined reference

Rules of 2026-11-29, unchanged.

| | 13:16 | 13:50 | 2026-11-29 23:31 |
|---|---|---|---|
| Correlation Elera–HYLOGY | 0.85 | 0.77 | 0.87 |
| Correlation Elera–Wellue | 0.47 | 0.40 | 0.82 |
| Correlation HYLOGY–Wellue | 0.57 | 0.49 | 0.93 |
| Healthtree: frames without number / distance at 94–96 % | 7 % / −2.0 | 20 % / −4.7 | 28 % / −1.7 |
| Devices kept | four | three (Healthtree out) | three (Healthtree out) |
| Spread of the kept devices, median | 2.7 points | 1.0 point | 1.7 points |
| Instants within 2 points | 34 % | 86 % | 73 % |
| Levels below 95 % with 5 instants | 1 (94 %) | 0 | 5 |
| Correlation of our R with it (82:5C / 87:A4 / 74:4C) | 0.87 / 0.86 / 0.69 | 0.83 / 0.78 / 0.54 | 0.96 / 0.96 / 0.91 |

- At 13:16 the Healthtree passes the exclusion rule and enters the median, with a delay estimated at the edge
  of the search (12 s): the pairwise delays are not reliable on a grid read one snapshot in five, with these
  correlations.
- At 13:50 the three kept devices agree (1.0 point), over a range of 95–99 % only.

Slope of the 95–99 % band against the combined reference (each board at its best delay):

| | 82:5C | 87:A4 | 74:4C |
|---|---|---|---|
| 2026-11-29, 23:31 | 28.6 | 30.8 | 32.5 |
| 13:16 | 28.5 | 29.4 | 33.4 |
| 13:50 (five levels, 8 and 9 instants at 95 and 96 %) | 21.9 | 24.4 | 54.2 |

## R at the same reference, two perfusions

Median R per level of each day's combined reference, each board at its best delay. The difference is given in
points of SpO2 on the shipped line (positive = reads higher at low perfusion).

| Level | 82:5C: R high PI → low PI | reads higher by | after R / r | 87:A4 | reads higher by | after R / r | 74:4C | reads higher by | after R / r | Instants 29 / 30 |
|---|---|---|---|---|---|---|---|---|---|---|
| 94 | 0.717 → 0.669 | +1.9 | +1.5 | 0.705 → 0.662 | +1.7 | +1.4 | 0.718 → 0.650 | +2.7 | +1.9 | 45 / 14 |
| 95 | 0.698 → 0.655 | +1.7 | +1.0 | 0.680 → 0.646 | +1.3 | +0.9 | 0.699 → 0.609 | +3.5 | +1.4 | 52 / 19 |
| 96 | 0.668 → 0.626 | +1.6 | +0.4 | 0.647 → 0.621 | +1.0 | +0.6 | 0.672 → 0.613 | +2.3 | +1.2 | 40 / 66 |
| 97 | 0.621 → 0.607 | +0.6 | −0.3 | 0.609 → 0.599 | +0.4 | −0.2 | 0.631 → 0.582 | +1.9 | +0.7 | 25 / 107 |
| 98 | 0.589 → 0.576 | +0.5 | −0.4 | 0.578 → 0.566 | +0.5 | −0.2 | 0.599 → 0.561 | +1.5 | +0.8 | 21 / 109 |
| 99 | 0.580 → 0.504 | +3.0 | +0.6 | 0.569 → 0.497 | +2.8 | +1.3 | 0.603 → 0.522 | +3.1 | +2.3 | 6 / 60 |

(Level 99 has 6 instants on 2026-11-29, and the oximeters stop at 99 or 100: the row is indicative.)

Within 2026-11-30, at a fixed Elera level (97, 98, 99 %; 204 to 859 pairs per board and level), Spearman
correlations:

| | 82:5C | 87:A4 | 74:4C |
|---|---|---|---|
| r with PI | 0.89–0.95 | 0.94–0.95 | 0.87–0.92 |
| R with r | +0.34 to +0.53 | +0.43 to +0.49 | +0.29 to +0.45 |
| R with PI | +0.22 to +0.46 | +0.36 to +0.45 | +0.12 to +0.39 |
| R / r with PI | −0.39 to −0.44 | −0.22 to +0.12 | −0.39 to −0.45 |

## Reading

R-METHOD-2 is a least-squares slope: R = Σ(dx·dy) / Σ(dx²), with dx the infrared derivative and dy the red one.
Noise in dx inflates the denominator and not the numerator, so the slope comes out low by the factor
var(true dx) / var(measured dx). The correlation r measures the same noise. With equal relative noise in the
two channels the factor is r itself, and R / r (which is the ratio of the RMS of the two derivatives) undoes it.

- Expected size: r = 0.97 lowers R by 3 %, i.e. 0.7 point at R = 0.60; r = 0.945, 1.3 points; r = 0.82, 4 points.
- Observed: 0.4 to 1.9 points at r 0.96–0.98 on two boards, more on 74:4C.
- R / r over-corrects on two boards (its correlation with the PI turns negative): the red channel, weaker,
  carries more relative noise, which inflates the RMS ratio. The unbiased estimator lies between R and R / r.
- The babies measured so far are hardly affected: their r is 0.99 or more (0.3 point at most).

## Limits

- Two days, one subject. The reference at low perfusion is the weak part: the devices disagree by 2.7 points,
  and each may have its own dependence on the perfusion.
- Between the two days the finger temperature, the vasoconstriction and possibly the venous component changed
  with the PI; a physiological change of R at the same SaO2 cannot be told from an estimator bias with these
  data.
- Levels 94 and 95 % on 2026-11-30 have 14 and 19 instants.
- Snapshots were read one in five outside the dips.

## What it changes

- Nothing in the library or the firmware yet.
- The repetition asked for on 2026-11-29 is still owed: a session with the saturation between 89 and 95 % for
  minutes, at normal perfusion.
- A new question, with a clean test on the bench: MS100 at one SpO2 (e.g. 90 and 97 %), Pulse Amp from 20 %
  down to 0.1 %, R and r recorded; R must stay constant. To be added to the simulator session already proposed
  (backlog, R curve / MS100, point 2).
- If confirmed: alternatives to an attenuated slope (errors-in-variables regression with a noise ratio, the
  geometric mean of the two regression slopes, a correction by r) go to the library's rationale §17 when a
  decision is taken; the three sums they need are already computed.
- It bears on the "library reads 100 % on adults" concern: a cold finger adds 0.5 to 3 points to the excess.
