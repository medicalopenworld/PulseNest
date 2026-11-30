# Adult breath-hold sessions of 2026-11-29: does the slope of SpO2 against R change below 95 %?

Script: `experiments/apnea_r_slope_20261129.py`. Pairs: `tools/spo2_bias_analysis.py SUBJ01`. Outputs in
`captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261129/` (not versioned): `pairs.csv`,
`apnea_level_medians.csv`, `clip_oximeters_eye.csv`, `combined_reference.csv`.

Slopes follow `docs/nomenclature.md` §3.1: the b of SpO2 = a − b·R, positive, in points of SpO2 per unit of R;
two bands are compared by how much less slope the 95–99 % band has, in % of the slope of the 90–94 % band.

## Summary

- **The 23:31 session is evaluable**, which the October ones were not: five reference levels on each side of
  95 % (90–94 and 95–99), on three boards.
- **No single home oximeter is a reference.** With each of them in turn the 95–99 % band has less slope
  than the 90–94 % band: by 5–7 % (Elera H100), 8–24 % (HYLOGY) or 21–27 % (Wellue). The fourth (Healthtree) reads 4 points
  under the others in the dips and its number blinks: left out by a rule fixed beforehand.
- **Combined reference (Alex's proposal, 2026-11-30): the median of Elera, HYLOGY and Wellue, each shifted by
  its own delay.** Our R follows it better than any single device (correlation 0.91–0.96, against 0.86–0.91 for
  the filmed Elera alone).
- **On the combined reference the criterion is met: the curve bends in the adult finger.** Slope of SpO2 against
  R: 35–43 points per unit of R in 90–94 %, 29–33 in 95–99 %; 18–24 % less slope in 95–99 % (criterion:
  15 %), on three boards of three, with the delay the data prefer and with none. The simulator's Nellcor table
  gives about 25 %.
- **The caveat that matters: the bend rests on the dips, where the three devices disagree.** Keeping only the
  instants where they agree within 2 points (73 % of them), the 90–94 % band is left with three levels and the
  difference goes from 11 % less slope in 95–99 % to 6 % more, i.e. no bend. Three levels is what was called "not evaluable" for October, so this does
  not refute the bend; it says the evidence for it sits where the reference is least certain.
- **One slope over 90–99 %: 33–38 points per unit of R** (babies 36.0; shipped line 39.13).
- **Offset of the shipped line (not clamped) over the combined reference: +1.3 to +3.4 points**, growing by
  about 1 point from 90 to 98 %.
- Nothing below 89 %: the form of the curve under 85 % stays open. One subject, one session.

Nothing changes in the library.

## The sessions

SUBJ01, sitting at home, 2026-11-29. Two sessions of about 8.5 min (23:18 and 23:31), three recorder windows
each:

| Board | Probe unit (Medle ST-S0163-26, lot 260521002) | Finger (right hand) |
|---|---|---|
| 82:5C (V18) | PPG-001 | thumb |
| 87:A4 (V18) | PPG-002 | middle |
| 74:4C (V19) | PPG-003 | little |

fw 0.34 / lib 0.124b on the three, curve `R-CURVE-STS0163-HOSPNAV-20261004`, **HGAC reported ON** by the three
recorders (first adult session with the fw 0.34 fix of the false `hgac_enable=0`). Probe applied 100 %, r median
0.997–0.999, PI 3.8–7.1 %. One gap of 5 samples on 82:5C.

Home oximeters: the Elera H100 on the right index (same hand as our probes), read by VideoNest on the
Pixel8aACM, about one reading per second; Wellue (left index), Healthtree (left middle) and HYLOGY (left
ring), upside down in the frame, in the snapshots (one every 2 s, second session only).

Protocol, as recorded: no single deep holds; the saturation was kept oscillating between 89 and 95 % for about
five minutes. No hold notes were typed.

**Left out:** 57 consecutive Elera readings of 81–82 % in the first session (23:26:01–23:26:55), while R sat at
its baseline (0.56–0.59) and the readings before and after were 98–99 %: the OCR reading something else (the
moment the snapshots were switched on).

The 23:18 session has three levels below 95 % (92–94) and no snapshots: its band below 95 % is not evaluable. Every
verdict below rests on 23:31.

## Criterion

The one of the October re-analysis, written before any slope of these sessions was computed (the time series
and the counts per level had been looked at): "it bends like the simulator" if the slope of SpO2 against R in
95–99 % is at least 15 % smaller than in 89–94 %, on at least two of the three boards. Method: median R per
capture and integer reference level; per band, weighted least squares; the reference at t is paired with the R
of the 8 s that end at t − delay, the delay being the one at which reference and R correlate best, and 0 s.

## First pass: the filmed Elera alone (2026-11-29)

Pairs per level, 23:31: 89: 8, 90: 12, 91: 20, 92: 24, 93: 50, 94: 106, 95: 97, 96: 53–57, 97: 44–45,
98: 44–53, 99: 17 (a level needs 10).

| Delay | Board | 90–94 % | 95–99 % | 89–99 % | Less slope in 95–99 % |
|---|---|---|---|---|---|
| best (0 s) | 82:5C | 32.7 | 30.3 | 31.8 | 7 % |
| best (−1 s) | 87:A4 | 34.1 | 31.9 | 32.6 | 6 % |
| best (−2 s) | 74:4C | 37.6 | 35.6 | 37.3 | 5 % |
| +2 to +6 s | three boards | 36–48 | 28–36 | 34–42 | 18–32 % |

Not met at the best delay (5–7 %) nor at 0 s (7–13 %); met at +2 to +6 s, delays the correlation does not support
(|correlation| 0.86–0.91 at 0 to −2 s, falling steadily to 0.82–0.86 at +6 s).

## The three clip oximeters, read off the snapshots (2026-11-30)

The 412 snapshots of the night were copied from the phone (`captures/sessions/SUBJ01/VideoNest/Snapshots/`).
The 257 of the 23:31 session were cropped, turned upright and read by eye by four readers; 20 tiles re-read
independently gave 60 of 60 equal values.

| Device | Readings | Range | Device − Elera, median | where the Elera shows ≤ 93 | Correlation with our R |
|---|---|---|---|---|---|
| HYLOGY | 252 | 88–98 | −1.0 | −1.0 | 0.93–0.97 |
| Wellue | 254 | 89–99 | 0.0 | +1.0 | 0.88–0.91 |
| Healthtree | 184 | 83–98 | −1.0 | −4.0 | 0.88–0.92 |
| Elera H100 (OCR) | 476–490 | 89–99 | | | 0.86–0.91 |

Slope with each as the reference, each board at its best delay (82:5C / 87:A4 / 74:4C):

| Reference | below 95 % | 95–99 % | Less slope in 95–99 % |
|---|---|---|---|
| Elera | 32.7 / 34.1 / 37.6 | 30.3 / 31.9 / 35.6 | 7 / 6 / 5 % |
| HYLOGY | 41.4 / 40.0 / 44.0 | 31.4 / 35.1 / 40.4 | 24 / 12 / 8 % |
| Wellue | 36.1 / 36.2 / 41.4 | 26.8 / 28.5 / 30.3 | 26 / 21 / 27 % |

Same sign in nine pairs of nine; the size depends on the device.

## Combined reference (2026-11-30)

Alex: none of the four is a reference on its own; combine them and analyse against the combination. Rules
written before any slope was computed with it (the devices' mutual delays had been looked at, never against
our R):

1. Grid: the 257 snapshots of 23:31. The Elera from its OCR reading nearest in phone time (median 0.34 s).
2. Delays between devices from their pairwise cross-correlation in 1 s steps, least squares. Our R takes no part.
3. A device is left out if its number is missing in more than 20 % of the frames, or if its median distance to
   the median of the other three exceeds 3 points in some band of the reference.
4. Reference = median of the remaining devices, each shifted to the fastest one's clock. Offsets between
   devices are not removed.
5. The spread of the devices is kept per instant; the analysis runs on every instant and on those where they
   agree within 2 points.
6. A level needs 5 instants (10 s, as 10 pairs at one reading per second).

Pairwise delays (positive = the first is later) and correlation:

| Pair | Delay | Correlation at it | at 0 s |
|---|---|---|---|
| Elera − HYLOGY | +1 s | 0.874 | 0.871 |
| Elera − Wellue | +1 s | 0.819 | 0.810 |
| HYLOGY − Wellue | +2 s | 0.927 | 0.891 |
| HYLOGY − Healthtree | −5 s | 0.925 | 0.845 |
| Wellue − Healthtree | −7 s | 0.886 | 0.704 |
| Elera − Healthtree | −1 s | 0.869 | 0.867 |

The Wellue is the fastest; HYLOGY and Wellue agree best with each other; the Elera's curve is flat (its delay
is the least certain, +1 to +3 s).

Exclusion rule:

| Device | Missing | Distance to the others' median: ≤ 93 / 94–96 / ≥ 97 | |
|---|---|---|---|
| Elera | 0 % | +2.0 / 0.0 / 0.0 | kept |
| HYLOGY | 1.9 % | −0.7 / −0.7 / 0.0 | kept |
| Wellue | 1.2 % | +1.7 / +1.0 / 0.0 | kept |
| Healthtree | 28.4 % | −4.2 / −1.7 / 0.0 | **left out (both conditions)** |

Reference = median of Elera (shifted 1.7 s), HYLOGY (1.3 s) and Wellue (0). Spread of the three per instant:
median 1.7 points; within 2 points in 73 % of the instants, beyond 3 in 6 %. Each device against the
combination: mean absolute difference 0.5–0.7 point.

Instants per level: 90: 13, 91: 18, 92: 13, 93: 24, 94: 45, 95: 52, 96: 40, 97: 25, 98: 21, 99: 6.

Slope of SpO2 against R, points per unit of R:

| Board (correlation, best delay) | Delay | 90–94 % | 95–99 % | 90–99 % | Less slope in 95–99 % |
|---|---|---|---|---|---|
| 82:5C (0.96, −2 s) | best | 34.9 | 28.6 | 33.5 | 18 % |
| | 0 s | 37.2 | 28.3 | 34.6 | 24 % |
| 87:A4 (0.96, −3 s) | best | 37.4 | 30.8 | 34.4 | 18 % |
| | 0 s | 38.0 | 29.4 | 36.1 | 23 % |
| 74:4C (0.91, −3 s) | best | 42.5 | 32.5 | 38.3 | 24 % |
| | 0 s | 44.1 | 31.4 | 40.5 | 29 % |

**Criterion: met on three boards of three, at the best delay and at 0 s. It bends like the simulator.** At +2
and +4 s the difference grows to 31–36 % and 43–49 %.

Checks:

| Variant | Levels below 95 % | Less slope in 95–99 % (best delay; 82:5C / 87:A4 / 74:4C) |
|---|---|---|
| Only the instants where the three agree within 2 points (187 of 257) | three (91, 93, 94) | 11 % less / 6 % more / 1 % less |
| Median of the four devices (Healthtree included) | five | 26 / 17 / 23 % less |

The first check is the weak point: the dips are where the devices spread, so asking for agreement removes most
of levels 90–92 (13, 18, 13 instants become 4, 8, 4) and the band below 95 % is no longer evaluable.

Median R and error of the shipped line (not clamped) per level of the combined reference, best delay:

| Level | 82:5C | 87:A4 | 74:4C |
|---|---|---|---|
| 90 | 0.831 (+1.5) | 0.809 (+2.3) | 0.803 (+2.6) |
| 91 | 0.809 (+1.3) | 0.790 (+2.1) | 0.800 (+1.7) |
| 92 | 0.772 (+1.8) | 0.758 (+2.3) | 0.773 (+1.7) |
| 93 | 0.758 (+1.3) | 0.736 (+2.2) | 0.752 (+1.5) |
| 94 | 0.717 (+1.9) | 0.705 (+2.4) | 0.718 (+1.9) |
| 95 | 0.698 (+1.7) | 0.680 (+2.4) | 0.699 (+1.6) |
| 96 | 0.668 (+1.8) | 0.647 (+2.7) | 0.672 (+1.7) |
| 97 | 0.621 (+2.7) | 0.609 (+3.2) | 0.631 (+2.3) |
| 98 | 0.589 (+3.0) | 0.578 (+3.4) | 0.599 (+2.5) |
| 99 | 0.580 (+2.3) | 0.569 (+2.7) | 0.603 (+1.4) |

## Limits

- The combination is more repeatable than any one device, not more accurate: four consumer oximeters, none
  traceable (ISO 80601-2-61 Annex JJ). A bias they share is inherited; where they disagree on the slope, the
  median is a value in between, not the truth.
- The saturation was oscillating with a period of 20–40 s, not on plateaus. The delays between devices are
  estimated to 1 s at best, the Elera's to 2 s; 2 s of delay moves the difference between the bands by about
  8 percentage points.
- The evidence for the bend sits in the dips, where the devices spread most (see the first check).
- One subject, one session of 8.5 min, 257 instants. Level 89 and everything below are missing.
- The three boards share the same blood and the same reference: three probes, not three independent
  measurements of the curve.
- The Elera is on the hand of our probes; the other two kept devices are on the other hand.

## What it changes

- Nothing in the library or the firmware.
- For the open question "line or curve" (`docs/r_curve_shape_20261129.md`): on an adult finger, against the
  best reference available at home, the slope of SpO2 against R is 35–43 in the 90–94 % band and 29–33 in the
  95–99 % band (18–24 % less slope in 95–99 %), the simulator's sign and size. The babies showed no bend between 88 and 99 % against a hospital
  monitor. Neither says anything under 88 %.
- The Healthtree is not to be used as a reference below 94 %.
- To make it firmer: a second session of the same kind with the four devices read from the first minute, and
  plateaus on the simulator for the part below 88 %.
