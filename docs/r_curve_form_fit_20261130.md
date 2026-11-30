# Does a curve fit the six still neonates as well as a line, and how far apart are they below 85 %? (2026-11-30)

Script: `experiments/r_curve_form_fit_20261130.py`. Data: the windows of `experiments/r_harmonic_ab_20261128.py`
(nothing measured, nothing recomputed from the raw captures). Outputs in
`captures/sessions/R_CURVE_FORM_FIT_20261130/` (not versioned): `form_fit_cells.csv`,
`form_fit_extrapolation.csv`, `form_fit.png`.

Slopes follow `docs/nomenclature.md` §3.1: the b of SpO2 = a − b·R, positive, in points of SpO2 per unit of R.

## Summary

- **Between 88 and 99 % the babies cannot tell a line from a curve.** A line, the theoretical Beer-Lambert curve
  and the simulator's curve all fit the level medians within 0.40–0.44 point of SpO2 (RMS). The monitor reads in
  steps of 1 point.
- **By the criterion fixed beforehand:** Beer-Lambert fits like the line; the simulator's form fits worse than
  the line, by 0.03 point; the Maxim quadratic fits worse, by 0.18 point. Only the last difference has a
  practical size. The criterion had no minimum size, and it should have had one.
- **The test has no power between the line and the simulator's form in this range:** if the simulator's form
  were the truth, it would beat the line by 0.013 point. It has power against a strong bend: Maxim's would win by
  0.14 if it were true, and it loses by 0.18.
- **What the babies allow of the simulator's form is a mild bend:** fitted to them (scale 0.84), its slope is 40
  at 90 %, 37 at 94 % and 31 at 98 %. The adult finger of 2026-11-29 gave 35–43 in 90–94 % and 29–33 in
  95–99 %: compatible.
- **Below 85 % the forms that fit alike go opposite ways, and the distance is relevant** (mark: 2 points at
  80 %). Where the simulator's form says 80 %, the shipped line reads 82.3; where Beer-Lambert says 80 %, it
  reads 77.9. At 75 %: 78.9 and 71.7.
- So the answer to "a line or a curve" cannot come from these six babies: they have no level with 10 windows
  below 88 %. It needs data below 88 %.

Nothing changes in the library.

## Why it was asked

`docs/r_curve_shape_20261129.md` found no bend in the babies between 88 and 99 %, and Alex did not close it as
"a line": theory and every maker's table give a curve, and below 85 % a line would read high in hypoxia. The
pending step was to fit a curve of fixed form, with only position and scale free, and compare it with the line.

## Levels with data, counted before fixing the criterion

Six still babies (SUBJ08, 09, 11, 12, 13, 14); a level counts for a baby with at least 10 windows.

| Band of the monitor's SpO2 | Babies per level | |
|---|---|---|
| below 88 % | 0 | 37 loose windows between 80 and 87 %, no level reaches 10 |
| 88–91 % | 1 to 3 | 90 % is SUBJ09 alone |
| 92–99 % | 3 to 6 | |

Hence one criterion on 88–99 % as a whole, not by bands, and below 85 % only the distance between
extrapolations.

## Method and criterion (shown to Alex on 2026-11-29, accepted on 2026-11-30)

Model, with the same number of free parameters for a curve and for the free line (one offset per baby and one
scale):

    R = c_baby + k · g(SpO2)

| Model | g | |
|---|---|---|
| Free line | SpO2 | slope free |
| Shipped line | SpO2 | slope fixed at 39.13, offsets free |
| Simulator | the library's R on the MS100 sweep of 2026-10-19 (Nellcor table, our probe), eight levels 72–100 %, monotone cubic | bends: more slope at lower SpO2 |
| Beer-Lambert | theory without scattering, Prahl coefficients at 660/900 nm | bends the other way: less slope at lower SpO2 |
| Maxim | 94.845 + 30.354·R − 45.06·R² (MAXREFDES117), inverted | bends strongly, as the tables |

Data: the median R per baby and reference level (46 cells, 3313 windows), weight = windows; level 100 % left out.
Residuals in points of SpO2 (R residual × 36.0).

- Fit: D = RMS(model) − RMS(free line). "They fit alike" if the 2.5–97.5 % interval of D, resampling whole
  episodes within each baby (2000 times), contains 0; otherwise the smaller RMS wins if the sign of D holds
  leaving each baby out in at least 5 of 6.
- Sensitivity: D on synthetic medians that follow each form exactly plus the real residuals of the free line.
- Below 85 %: for the average baby, what each line reads where the fitted curve says 85, 80, 75 and 70 %;
  "relevant" from 2 points at 80 %.

Two deviations from the proposal, both decided before running: the Beer-Lambert coefficients are those of
660/900 nm, as in the register of `docs/spo2_r_curves.md` (the proposal said 663/905; with position and scale
free the difference is second order); the simulator's R at 100 % is the table's value × 1.045 (0.481), because
the two plateaus at 100 % gave 0.477 and 0.528 (with 0.528: RMS 0.428).

## Result

| Model | RMS, points | D against the free line | Interval of D | Leaving babies out | Slope at 90 / 94 / 98 % | Verdict |
|---|---|---|---|---|---|---|
| Free line | 0.405 | | | | 36.0 / 36.0 / 36.0 | |
| Beer-Lambert | 0.402 | −0.003 | −0.009 to +0.003 | | 34.9 / 36.0 / 37.1 | fits alike |
| Shipped line | 0.435 | +0.030 | 0.000 to +0.066 | 6 of 6 | 39.1 / 39.1 / 39.1 | the free line fits better |
| Simulator | 0.439 | +0.033 | +0.001 to +0.057 | 5 of 6 | 40.4 / 37.4 / 30.7 | the line fits better |
| Maxim | 0.581 | +0.176 | +0.083 to +0.223 | 6 of 6 | 52.9 / 40.9 / 23.2 | the line fits better |

Where the misfit is: every model leaves R above itself at 88–91 % (free line +0.3 point, shipped slope +0.6,
simulator +0.5, Maxim +1.0) and is centred at 92–99 % (within 0.1). The 88–91 % cells are 281 windows of
3313, 151 of them SUBJ09.

Sensitivity, D if a form were the truth:

| Truth | Simulator's D | Beer-Lambert's D | Maxim's D |
|---|---|---|---|
| Simulator | −0.013 | +0.006 | +0.072 |
| Beer-Lambert | +0.042 | −0.005 | +0.192 |
| Maxim | −0.075 | +0.016 | −0.142 |

With a true simulator form the test would give −0.013; it gives +0.033. The two are 0.05 point apart: the data
lean to the line, by an amount without practical meaning.

Below 85 %, the average baby; what the lines read where the fitted curve says S (points above or below S):

| Fitted curve says | Simulator: shipped line / free line | Beer-Lambert: shipped / free | Maxim: shipped / free |
|---|---|---|---|
| 95 % | −0.2 / −0.1 | 0.0 / 0.0 | −0.4 / −0.3 |
| 90 % | −0.3 / +0.2 | −0.5 / 0.0 | +0.3 / +0.7 |
| 85 % | +0.8 / +1.5 | −1.2 / −0.3 | +2.0 / +2.6 |
| 80 % | **+2.3** / +3.3 | **−2.1** / −0.7 | +4.2 / +5.0 |
| 75 % | +3.9 / +5.2 | −3.3 / −1.4 | +6.7 / +7.8 |
| 70 % | outside the sweep | −4.7 / −2.3 | +9.5 / +10.7 |

Slope of each fitted curve at 95 / 90 / 85 / 80 / 75 %: simulator 36 / 40 / 58 / 55 / 68; Beer-Lambert
36 / 35 / 34 / 32 / 31; Maxim 37 / 53 / 65 / 75 / 84.

- If the truth below 88 % is the simulator's form, the shipped line reads 2.3 points high at 80 % and 3.9 at
  75 %: the unsafe direction (hypoxia shown milder than it is).
- If it is Beer-Lambert's, the shipped line reads 2.1 points low at 80 %: the safe direction.
- The shipped slope (39.13) sits between the free line (36.0) and the simulator's form below 88 %: being
  steeper than the babies' own slope costs 0.3 point at 88–91 % and halves the exposure at 80 % if the curve
  bends (2.3 against 3.3).

![forms](../captures/sessions/R_CURVE_FORM_FIT_20261130/form_fit.png) (not versioned)

## Limits

- Everything below 88 % is extrapolation of forms; no data.
- The reference is a bedside monitor in steps of 1 point with its own averaging; six babies, one probe model.
- The simulator's form is Contec's table seen through our probe on the simulator's optical finger; its shape
  on tissue is not known. Beer-Lambert ignores scattering, which is what bends real curves the other way.
- The criterion's interval excludes zero for a difference of 0.03 point: statistically it says "the line", in
  practice it says "no difference".
- Levels 88–91 % lean on SUBJ09.

## What it changes

- Nothing in the library or the firmware.
- "A line is sufficient between 88 and 99 %" stays, and gains its reason: in that range no reasonable form can
  be told from a line with a 1-point reference.
- The size of what is unknown below 85 % is now a number: ±2 points at 80 %, ±3.5 at 75 %, for forms that the
  data cannot separate.
- Arguments for the pending decisions: keeping the shipped slope instead of moving it to 36 is the cautious
  choice while the form below 88 % is unknown; the measurements that can decide are the simulator sweep with
  "R-Value Set" (backlog points 2 and 3) and hospital data below 88 %.
