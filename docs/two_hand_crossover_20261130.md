# Two-hand crossover perfusion test, 2026-11-30 (22:41): each hand through cold and warm

Script: `experiments/two_hand_crossover_20261130.py`. Sessions `SUBJ01_ERRENIEGA_20261130_2241{29,30,33,35}`
(not versioned). Previous steps: `docs/apnea_low_perfusion_20261130.md`, `docs/two_hand_perfusion_20261130.md`.

> **Status: investigation in progress.** One subject, one session, no reference oximeter. What is written here
> is what this session shows; the interpretation is provisional and later tests (the simulator, other subjects,
> neonates) may change it. Nothing in the library has been changed on the strength of it.

## Summary

- **Measured:** with the probe left on the same finger, each of the four probes reads 1.3 to 4.3 points of
  SpO2 higher when its own PI is 0.5–1 % than when it is 2.5–4 % (three of the four, 2 points or more). The first two-hand test could not tell the probe
  from the cold; this one can: it follows the PI of the finger, on both hands.
- **Measured:** at similar PI the two probes of the right hand read 2–3 points higher than the two of the left.
  This test does not say whether that is the probe, the finger or the hand.
- **Measured:** dividing R by the regression's correlation r does not remove the effect in general (part of it
  on two probes, too much on one, almost nothing on the fourth).
- **Measured:** with no pulse (PI below 0.3 %, r 0.0 ± 0.1) the library withheld SpO2 the whole time. With a weak
  pulse (PI 0.4–1.2 %, r 0.83–0.97) it published 100 % with SpO2_SQI between 0 and 0.5: the stretch where the
  reading is high.
- **Not known yet:** whether the excess comes from the R estimator or from the cold finger itself (its blood
  really being different, or the optics of a constricted finger). Whether it applies to a neonate with a low PI
  that is not cold. Whether the size is the same below 95 %.

## The session

27.5 minutes, sitting at home. fw 0.34 / lib 0.124b on the four boards, HGAC on. Probes as in the first test:
left middle PPG-001 / 82:5C, left ring PPG-002 / 87:A4, right ring PPG-003 / 74:4C, right middle PPG-004 / 88:50.
Alex cooled the left hand with ice bags and warmed the right with a heated seed bag, and made short breath-holds
throughout; he stopped when the left hand was too cold to type. No notes typed, no reference oximeter.

| | Start | Middle (min 6–18) | End |
|---|---|---|---|
| Right hand, PI | 0.2 % (no pulse, r < 0.6) | 1.5–3.5 % | 2–3.5 % |
| Left hand, PI | 2.5–3 % | 3 % falling to 1–2 % | 0.1 % (no pulse, r ≈ 0) |

Between minutes 6 and 18 both hands had a good pulse at once: the base the first test lacked.

## Criterion and verdict

Fixed before the session: per probe, D = SpO2 of the probe − mean SpO2 of the two probes of the other hand
(library curve SpO2 = 123.98 − 39.13 R, not clamped at 100), against the probe's own PI; "cold" if on the two
probes of one hand D changes by more than 1 point between PI < 1 % and PI > 2.5 %, with at least 60 s in each
state; "probe" if D does not change.

**Verdict: "cold" on both hands.** Changes of +18.9 and +18.5 points (left) and +7.5 and +22.1 (right); these
figures include the minutes without a pulse, where R is meaningless, so their size means nothing: only the
verdict does.

Added on seeing the data, to get a size that means something: the other hand counts as a reference only where
both its probes have r ≥ 0.99. D, median per bin of the probe's own PI, in points:

| Own PI | 82:5C (left) | 87:A4 (left) | 74:4C (right) | 88:50 (right) |
|---|---|---|---|---|
| 0.3–0.5 % | +3.5 | +2.1 | +7.7 | +2.9 |
| 0.5–0.7 % | +2.8 | +1.2 | +5.0 | +5.4 |
| 0.7–1 % | +3.0 | −0.9 | +4.4 | +4.0 |
| 1–1.5 % | +0.8 | −1.1 | +2.9 | +2.5 |
| 1.5–2.5 % | −0.3 | −1.9 | +1.5 | +2.1 |
| 2.5–4 % | −1.3 | −2.2 | +0.9 | — |

Each column falls as PI rises; the fall from the two bins of 0.5–1 % to the highest bin is 4.1–4.3 points on
82:5C, 1.3–3.4 on 87:A4, 3.5–4.1 on 74:4C and 1.9–3.3 on 88:50. 88:50 did not reach
2.5 % while the left hand was a valid reference. Bins below 0.5 % have r between 0.57 and 0.88 and few seconds.

The columns do not end at the same value: at PI 1.5–4 % the right probes sit 2–3 points above the left ones.

## R divided by r

The hypothesis of `docs/apnea_low_perfusion_20261130.md` was the attenuation of a least-squares slope by noise in
the regressor, which R / r would correct. Here, D with R / r at PI 0.7–1 %: 82:5C +1.6 (from +3.0), 87:A4 −2.4
(from −0.9; its value at high PI is −2.2), 74:4C +2.2 (from +4.4), 88:50 +3.4 (from +4.0).
At 0.5–0.7 % it brings 82:5C and 74:4C to about zero and overcorrects 87:A4 to −4.8. It is not a correction
that can be applied as it stands; the attenuation may be one part of the effect, not all of it.

## What the library published

Per minute, on 82:5C, 87:A4 and 74:4C (`SPO2_HOLD_REASON`, spec §5.1):

- **No pulse** (PI ≤ 0.25 %, r below 0.8 and then 0.0 ± 0.1): SpO2 withheld, hold reason 4 (reg_corr), for the
  last 6 minutes on 82:5C, the last 8 on 87:A4 and the first minute on 74:4C. No value was published without a
  pulse. ProbeState stayed APPLIED, correctly: the probe was on.
- **Weak pulse** (PI 0.4–1.2 %, r 0.83–0.97): published, 100 %, with SpO2_SQI 0 to 0.5 (82:5C minutes 20–21,
  87:A4 minutes 16–18, 74:4C minute 3).
- The spec calls the r threshold of 0.8 provisional "until r has been measured on pulse-less input". This session
  is one such measurement: r 0.0 ± 0.1 without a pulse, 0.6–0.95 with a weak one.

## Limits

- One adult, one session, perfusion lowered by cold in a subject with Raynaud's: not a neonate, and a cold
  finger is not the same as a low PI for another reason.
- No reference oximeter: the reference is the other hand, which is itself moving. The first test measured that a
  cold hand follows a desaturation 31 s late and damped to 73 %; with breath-holds throughout, part of the
  scatter of D is that lag. The medians per PI bin average over it; they do not remove it. Redone with the lag
  removed on 2026-12-01 (`docs/low_perfusion_estimator_and_delay_20261201.md` §2b): the fall stays at 1.7–3.8
  points, and the warming hand and the cooling hand do not follow the same curve against PI.
- Everything is at 95–100 % (most of it clamped at 100 on the display). Nothing is known below.
- The valid-reference filter and the PI bins were chosen after seeing the data.
- PI and time are confounded: each hand moved one way only. A drift of anything else over the 27 minutes would
  look the same; that the two hands moved in opposite directions and both follow their own PI argues against it.

## What would change this reading

- **Simulator MS100, fixed SpO2, Pulse Amp swept from 20 % down to 0.1 %** (backlog): if R moves, the estimator
  is involved; if it does not, the effect measured here is the finger, not the library.
- The same crossover with a reference oximeter on a warm finger, and with quiet minutes instead of breath-holds.
- Neonatal sessions with PI below 1 % and a reference. Corrected 2026-12-01: it was written here that the
  babies measured have r ≥ 0.99; that holds for the still reference windows of five of them. Over every second
  with the probe applied (`experiments/neonates_r_vs_pi_20261201.py`), SUBJ14 spends 64 % of its time at PI
  below 1 % with a median r of 0.90 there, and SUBJ13 41 % with r 0.98.

## Open decisions (Alex)

- What to do with SpO2 at a weak pulse: raise the r threshold, withhold at SpO2_SQI 0, or leave the value and let
  the display use the SQI. Not to be decided on this session alone.
