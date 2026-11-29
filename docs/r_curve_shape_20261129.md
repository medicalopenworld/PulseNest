# Is the shipped R curve wrong for being a straight line at the top of the range? (2026-11-29)

Script: `experiments/r_curve_shape_20261129.py`. Data: the windows of `experiments/r_harmonic_ab_20261128.py`
(nothing recomputed from the raw captures) and the `reference_spo2.csv` of every neonatal session.

## Summary

- **No bend in the neonatal data.** Between 88 and 99 % of the monitor's SpO2, R changes by −0.0303 per point in
  88–94 % and by −0.0286 in 95–99 %: ratio top/low 0.95. The MS100 tables predict 1.2–1.5. By the criterion fixed
  beforehand the bend is **not shown** and the line stays.
- **The test could have seen it.** The simulator's Nellcor table sampled exactly like the data gives a ratio of
  1.28; that bend added to the real windows gives 1.23. Resampling whole episodes puts the observed ratio between
  0.78 and 1.08 (95 %), never at 1.15.
- **The shipped line does not read high at the top on babies.** With one offset per baby removed, its error is
  flat within ±0.4 point from 92 to 100 %. The table predicted +0.6 at 95 % growing to +2.3 at 99 %.
- **What the data do show is a slope a little too steep.** One slope for the six babies, one offset each:
  36.0 points per unit of R, against the shipped 39.13. Cost: the line reads about 1 point low at 88–91 %
  relative to 92–99 % (one to three babies at those levels).
- **The adult's excess is an offset, not a shape.** SUBJ01 has the babies' slope in 95–99 % (−0.0280 against
  −0.0286 R per point) and reads 3.8 to 4.1 points above them at every level from 95 to 99 %.
- **OCR readings of confidence 0.5 are not biased, only slightly noisier.** By the criterion the confidence
  filter stays.

Nothing changes in the library.

**Status after discussing it with Alex (2026-11-29): not closed as "a line".** What this report supports is
narrower: a line is sufficient between 88 and 99 % on these babies. The form outside that range is open: theory
and every maker's table give a curve, the simulator's tables steepen below 85 % (about 51 points of SpO2 per unit
of R between 72 and 84 %, against the line's 39), and there the line would read high during hypoxia. Next steps,
not done: fit a curve of the simulator's (or the theory's) form to the babies with only position and scale free,
and compare it with the line; a third adult breath-hold session designed for it (the October ones have two usable
levels below 95 %: not evaluable).

## Why it was asked

The MS100 "R Value" tables read on 2026-11-28 (`docs/spo2_r_curves.md`, last section) all bend: R falls faster per
point of SpO2 near 100 % than near 85 %. The shipped curve `R-CURVE-STS0163-HOSPNAV-20261004` is a line,
SpO2 = 123.98 − 39.13·R, and reaches 100 % where those tables say 96.5–97.7 %. If real tissue bent like the
tables, the line would read high at the top. The same curve was fitted on SUBJ08 + SUBJ09 with every OCR reading;
refitted with confidence ≥ 0.9 its slope is 34.9, so the quality of the confidence-0.5 readings had to be looked
at first.

## Criteria, fixed and shown to Alex on 2026-11-28, before any number

- **A, OCR confidence.** Each reading of confidence 0.5 against the nearest reading of confidence ≥ 0.9 within
  3 s. All readings usable if ≥ 98 % agree within ±1 point and ≤ 1 % differ by more than 2; otherwise the filter
  stays.
- **B, the bend.** Six still babies (SUBJ08, 09, 11, 12, 13, 14), R-METHOD-2, pulse gate, stationary published
  windows, reference level 100 % left out (the monitor saturates). "It bends" if (1) R changes at least 15 % more
  per point in 95–99 % than in 88–94 %, (2) that holds leaving each baby out (6 of 6), and (3) at least 4 of the 5
  babies with levels on both sides show it on their own (SUBJ14 has only 95 % upward).

Method of B: per baby and integer reference level with at least 10 windows, the median R; per band, one slope
common to the babies and one offset per baby (weighted least squares, weight = windows of the level).

Added to the proposal, outside the criterion: the interval by resampling episodes, the error of the line per
level, and the sensitivity check. One deviation: the positive control on the simulator sweep cannot use the two
bands (plateaus 4 points apart), so it compares 92–96 with 84–92.

## A. OCR readings of confidence 0.5

What the value is (VideoNest `OximeterStabilizer`): the frame could not be read, and the app repeats the median of
up to four valid readings no older than 2 s. It is a held value, not a doubtful one.

| Subject | conf 0.5 (paired) | within ±1 | beyond 2 | mean difference | control: within ±1 | control: beyond 2 |
|---|---|---|---|---|---|---|
| SUBJ08 | 2656 (2626) | 94.1 % | 1.7 % | −0.01 | 95.7 % | 1.2 % |
| SUBJ09 | 647 (645) | 96.6 % | 0.6 % | −0.04 | 98.0 % | 0.4 % |
| SUBJ11 | 423 (423) | 97.4 % | 0.5 % | −0.02 | 97.6 % | 0.2 % |
| SUBJ12 | 596 (560) | 88.8 % | 3.6 % | +0.14 | 94.2 % | 1.6 % |
| SUBJ13 | 226 (225) | 93.8 % | 0.9 % | −0.04 | 97.4 % | 0.8 % |
| SUBJ14 | 333 (329) | 92.1 % | 0.0 % | −0.01 | 99.2 % | 0.3 % |
| SUBJ10 | 340 (313) | 96.5 % | 0.3 % | +0.04 | 93.6 % | 1.0 % |
| **All** | 5121 paired | **94.1 %** | **1.45 %** | **+0.005** | 96.5 % | 0.88 % |

Control = each high-confidence reading against its nearest other high-confidence reading, same 3 s; the lags are
alike (medians 0.6–1.2 s in both).

- **Criterion A: not met (94.1 % < 98 %; 1.45 % > 1 %). The confidence filter stays.**
- The threshold was set without knowing the baseline: high-confidence readings agree with each other in 96.5 %,
  so 98 % was out of reach even for perfect readings. The measured difference is small: 2.4 points fewer within
  ±1, 0.6 point more beyond 2, and no bias (+0.005 point).
- So the readings of confidence 0.5 do not explain the change of slope from 39.1 to 34.9. What does is below
  ("The slope").

## B. Does R bend above 95 %?

Median R per reference level (windows in brackets):

| Level | SUBJ08 | SUBJ09 | SUBJ11 | SUBJ12 | SUBJ13 | SUBJ14 |
|---|---|---|---|---|---|---|
| 88 | 0.884 (10) | 0.949 (32) | | | | |
| 89 | 0.874 (30) | 0.930 (52) | | | | |
| 90 | | 0.897 (67) | | | | |
| 91 | 0.851 (10) | 0.853 (56) | | 0.928 (24) | | |
| 92 | 0.798 (62) | 0.834 (38) | 0.823 (12) | 0.883 (32) | 0.807 (36) | |
| 93 | 0.769 (91) | 0.801 (159) | 0.796 (33) | 0.855 (16) | 0.782 (62) | |
| 94 | 0.743 (94) | 0.761 (189) | 0.770 (23) | 0.850 (23) | | |
| 95 | 0.708 (87) | 0.740 (134) | 0.751 (227) | 0.835 (54) | 0.757 (180) | 0.719 (33) |
| 96 | 0.700 (13) | 0.712 (106) | 0.741 (61) | 0.812 (19) | | |
| 97 | 0.709 (11) | 0.671 (56) | 0.688 (158) | 0.776 (124) | 0.715 (96) | 0.657 (132) |
| 98 | | 0.639 (50) | 0.665 (201) | 0.750 (45) | 0.695 (13) | 0.633 (184) |
| 99 | | | 0.638 (60) | 0.744 (37) | | 0.577 (81) |
| 100 (apart) | 0.644 (63) | | 0.622 (45) | 0.663 (528) | | 0.560 (37) |

Change of R per point of SpO2:

| | 88–94 % | 95–99 % | ratio top/low |
|---|---|---|---|
| **Six babies** | −0.0303 (5 babies) | −0.0286 (6 babies) | **0.95** |
| without SUBJ08 | −0.0318 | −0.0291 | 0.91 |
| without SUBJ09 | −0.0259 | −0.0279 | 1.08 |
| without SUBJ11 | −0.0303 | −0.0282 | 0.93 |
| without SUBJ12 | −0.0304 | −0.0293 | 0.96 |
| without SUBJ13 | −0.0303 | −0.0296 | 0.98 |
| without SUBJ14 | −0.0303 | −0.0276 | 0.91 |
| SUBJ08 alone | −0.0259 | −0.0008 | 0.03 (levels 96 and 97: 13 and 11 windows) |
| SUBJ09 alone | −0.0323 | −0.0339 | 1.05 |
| SUBJ11 alone | −0.0263 | −0.0292 | 1.11 |
| SUBJ12 alone | −0.0256 | −0.0247 | 0.96 |
| SUBJ13 alone | −0.0246 | −0.0208 | 0.84 |

**Criterion B: (1) ratio ≥ 1.15: no (0.95). (2) Leave-one-out: 0 of 6. (3) Steeper at the top on their own: 2 of 5.
Not shown. The line stays.**

- Interval (2000 resamples of whole episodes within each baby; 88 to 137 episodes per baby): median 0.92, 95 %
  between 0.78 and 1.08; no resample reaches 1.15.
- Sensitivity: the MS100 Nellcor table (cubic through its four points, × 1.045) at the same levels and weights
  gives 1.28; its bend added to the real level medians gives 1.23. A bend of the simulator's size would have
  passed the criterion.
- Positive control, simulator sweep of 2026-10-19 (library R on the Nellcor table): −0.0252 per point in 84–92 %,
  −0.0321 in 92–96 %, ratio 1.27 (the table itself: 1.22). The library's R follows a bend when there is one.

Error of the shipped line per level, not clamped at 100, one offset per baby removed (what the average baby
reads); the last column is what the Nellcor table would predict, relative to the low band:

| Level | Error | Babies, windows | Relative to 88–94 | Table predicts |
|---|---|---|---|---|
| 88 | −1.21 | 2, 42 | −0.61 | −0.15 |
| 89 | −1.32 | 2, 82 | −0.72 | −0.15 |
| 90 | −1.64 | 1, 67 | −1.05 | −0.13 |
| 91 | −0.98 | 3, 90 | −0.38 | −0.08 |
| 92 | −0.36 | 5, 180 | +0.23 | +0.01 |
| 93 | −0.43 | 5, 361 | +0.17 | +0.15 |
| 94 | −0.33 | 4, 329 | +0.27 | +0.34 |
| 95 | −0.60 | 6, 715 | −0.01 | +0.59 |
| 96 | −0.78 | 4, 199 | −0.19 | +0.91 |
| 97 | −0.61 | 6, 577 | −0.02 | +1.29 |
| 98 | −0.47 | 5, 493 | +0.12 | +1.76 |
| 99 | −0.23 | 3, 178 | +0.36 | +2.31 |
| 100 (apart) | +0.07 | 4, 673 | +0.67 | +2.95 |

From 92 to 100 % the error stays within −0.8 to +0.1; the growth the table predicts is not there. At 88–91 % the
line reads about 1 point lower than at 92–99 %, on one to three babies.

## The slope

- One slope over 88–99 % with one offset per baby: −0.0278 R per point, i.e. **36.0 points per unit of R**
  (shipped: 39.13).
- Fits of SpO2 on R on these windows (reference confidence ≥ 0.9), level 100 % in or out:

| Subjects | With level 100 | Without level 100 |
|---|---|---|
| SUBJ08 | 129.13 − 47.04·R | 120.06 − 35.20·R |
| SUBJ09 | 118.44 − 31.86·R | (no level 100) |
| SUBJ08 + SUBJ09 | 120.56 − 34.85·R | 119.28 − 33.23·R |
| Six still babies | 128.38 − 44.69·R | 122.60 − 37.10·R |

- A pooled fit moves between 33 and 47 with one decision (level 100 in or out) and with the mix of babies:
  SUBJ12 puts 528 windows at level 100 and reads 2.6 points low on its own (rationale §18). That, and not the quality of the OCR
  readings, is what moved the slope from 39.1 to 34.9: the confidence filter removes half of SUBJ08's readings
  and a quarter of SUBJ09's.
- The slope with one offset per baby does not depend on the mix. It says the shipped line is about 9 % too steep
  for these six babies. Over 88–99 % that is the 1 point at the bottom seen above.

## The adult, apart (SUBJ01, finger, windows of 2026-10-27)

| Level | Median R | Error of the shipped line (not clamped) | Six babies at that level |
|---|---|---|---|
| 93 | 0.729 | +2.43 | −0.43 |
| 94 | 0.712 | +2.12 | −0.33 |
| 95 | 0.655 | +3.33 | −0.60 |
| 96 | 0.636 | +3.09 | −0.78 |
| 97 | 0.604 | +3.34 | −0.61 |
| 98 | 0.578 | +3.35 | −0.47 |
| 99 | 0.539 | +3.90 | −0.23 |

In 95–99 % the adult's R changes by −0.0280 per point, the babies' by −0.0286: the same slope. The adult sits
about 3.9 points above the babies from 95 to 99 % (3.8–4.1) and 2.5–2.9 above at 93–94 %. A different shape
would show as a different slope; this is a shift. The "library reads 100 % on adults" concern is therefore not a
consequence of the curve being a line.

## Limits

- The reference is a bedside monitor: 1-point steps, its own averaging, a ceiling at 100 %. It is not arterial
  blood. A bend hidden inside the monitor's own processing near the ceiling cannot be excluded; between 88 and
  99 % nothing points to it.
- At 88–90 % there are 191 windows, 151 of them SUBJ09. The low-band slope leans on SUBJ09 (without it the
  ratio is 1.08, still below the criterion).
- Windows overlap (8 s window, a reading every 0.5–1 s); the interval resamples episodes for that reason, and
  there are 88–137 per baby.
- Six babies, all preterm or late preterm, one probe model, one hospital monitor.
- The simulator's tables are Contec's, of unknown origin, in the simulator's own R scale; that the babies do not
  follow them says the tables are not a model of this probe on a neonatal foot, not that every oximeter curve is
  straight.

## What it changes

- Nothing in the library or the firmware.
- The sentence of `docs/spo2_r_curves.md` "a straight line fitted lower down reads high at the top of the range"
  holds on the simulator and is not confirmed on babies.
- Open for Alex: whether the slope should move from 39.13 towards 36 at the next refit (worth about 1 point at
  88–91 %), and whether curves should be fitted with one offset per subject instead of pooled.
