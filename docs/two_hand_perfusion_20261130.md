# Two-hand perfusion test, 2026-11-30: one hand cold, one warm, four probes

Script: `experiments/two_hand_perfusion_20261130.py`. Sessions `SUBJ01_ERRENIEGA_20261130_17150[3-6]`
(not versioned). Previous step: `docs/apnea_low_perfusion_20261130.md`.

## Summary

- **Not evaluable by the criterion fixed beforehand.** The right hand stayed cold the whole session (PI 0.5–1.7 %)
  and the left warm (2–7 %): there was never a moment with both hands alike, so the offset of each probe and
  finger cannot be separated from the effect of the cold.
- **What it shows anyway, to be confirmed:** on the warm hand's plateaus the two cold probes read 1.7 and 2.5
  points higher than the warm ones (R 0.508 / 0.529 against 0.573 / 0.571). That is more than the spread between
  probes measured on 2026-10-23 and 2026-11-29 (up to 1.3 points), but here the probes and fingers are not the
  same as then (PPG-004 is new). The base has only 19 seconds.
- **The attenuation of the regression explains a small part of it here:** dividing R by r moves the cold probes by
  0.02 (74:4C, r 0.961) and 0.01 (88:50, r 0.987). On 88:50, with r almost 0.99, the cold probe still reads 2
  points higher. If the difference is real and not a probe offset, there is something else besides the estimator.
- **New, and clear: desaturations reach the cold hand 31 s later and shallower.** Alex also made four
  breath-holds. Lowest SpO2 on the shipped line: 91 % on the two warm probes, 94–95 % on the two cold ones; the
  dips in R are damped to 73 % (cross-correlation 0.89 at a lag of 31 s). It is the site (slow blood transit and
  mixing in a cold finger), not the algorithm: the same firmware and library run on the four boards.

Nothing changes in the library.

## The session

10 minutes (17:15–17:25), sitting at home, no reference oximeter, no notes typed. fw 0.34 / lib 0.124b on the four
boards (88:50 with `elfsha=5b69942b`, see `docs/boards.md`), HGAC on, no RF change during the session, probe applied
100 % on the four.

| Finger | Probe | Board | PI, median | r, median |
|---|---|---|---|---|
| Left middle (warm) | PPG-001 | 82:5C | 4.55 % | 0.998 |
| Left ring (warm) | PPG-002 | 87:A4 | 5.22 % | 0.999 |
| Right ring (cold) | PPG-003 | 74:4C | 1.06 % | 0.962 |
| Right middle (cold) | PPG-004 | 88:50 | 1.13 % | 0.988 |

## Criterion and verdict

Fixed before the session: base = instants with both hands at a similar PI; comparison = right PI ≤ 1 % and left
≥ 2.5 %; "effect" if each right probe, against the mean of the left two, moves more than 0.5 point from base to
comparison; "estimator" if correcting R by r removes more than half; not evaluable without a minute of each.

Seconds with the cold hand at PI ≥ 2.5 %: **0**. Seconds of comparison: 148. **Not evaluable.**

## The dips

The two hands are aligned by cross-correlation of the mean R of each hand (1 s medians).

| | Warm hand | Cold hand |
|---|---|---|
| Delay of the dips | — | 31 s later |
| Depth of the dips in R | 100 % | 73 % |
| Lowest SpO2 on the shipped line (10 s mean) | 91.1 / 91.2 % | 95.3 / 94.2 % |

A pulse oximeter on a cold extremity shows a desaturation later and milder than it is. For IncuNest this bears on
where the probe goes and on alarm delays when the baby is cold; it is not something the R estimator can correct.

## Base R

Instants where the warm hand had been on its plateau (span below 0.04 in R) for at least 91 s (the 60 s of the
plateau plus the 31 s of lag): 19.

| Probe | R | r | R / r | SpO2 on the shipped line (not clamped) |
|---|---|---|---|---|
| L-middle 82:5C | 0.573 | 0.998 | 0.574 | 101.6 |
| L-ring 87:A4 | 0.571 | 0.998 | 0.572 | 101.6 |
| R-ring 74:4C | 0.508 | 0.961 | 0.529 | 104.1 |
| R-middle 88:50 | 0.529 | 0.987 | 0.537 | 103.3 |

## Limits

- No base with both hands alike; 19 s of plateau; one session of 10 minutes.
- Twice during the session both cold probes jumped in R together (by up to 0.13 within 10 s, e.g. 17:18:52 →
  17:19:02) with no gain change: a movement of the right hand (Alex uses the mouse with it) or a change in its
  circulation. Not explained.
- The cold hand carries the only V19 (74:4C) and the newly flashed 88:50.

## What to do next

The same test **with the hands swapped** (left cold, right warm) settles the probe offset: if the cold probes read
higher again, now on the other boards, it is the cold; if the same boards read higher, it is the probes. A first
minute with both hands warm, if it can be had, gives the base the criterion asks for. The simulator test (fixed
SpO2, Pulse Amp swept down, backlog) remains the way to tell the estimator apart from the physiology.
