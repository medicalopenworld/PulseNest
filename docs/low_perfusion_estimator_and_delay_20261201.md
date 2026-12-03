# Low perfusion: how much is the R estimator, and the delay between sites (2026-12-01)

Scripts: `experiments/pulse_noise_mix_20261201.py`, `experiments/two_hand_crossover_20261130.py`. Data: the
crossover session of 2026-11-30 22:41 (`docs/two_hand_crossover_20261130.md`). Not versioned: the figures.

> **Status: open.** This is a working note of an investigation in progress, not a closed result. One adult,
> one session, perfusion lowered with ice. Both findings below are first measurements; section 3 says how one of
> them may be distorting the other. Nothing in the library has been changed.

## 1. A real pulse made small over real noise, through the library

**Question.** The crossover test found that each probe reads 1.3 to 4.3 points of SpO2 higher when its finger's
PI is 0.5–1 % than at 2.5–4 %. Is that the R estimator (a least-squares slope loses slope when the regressor is
noisy) or the cold finger? The simulator test planned for this was shelved (Alex, 2026-12-01: its signals are
synthetic and its logic unknown; the Amplitude menu reverts to Pulse Amp 3 % on exit).

**Method.** Clean pulse: board 74:4C on the warm right hand (8.5 min, PI 2.9 %, r 0.996). Noise without a pulse:
the last 4 minutes of the iced left hand, two probes (82:5C and 87:A4; PI 0.08–0.09 %, r 0.0). Per channel,
OT = L·(1 + k·H/L + g·noise), with L the signal below 0.3 Hz and H the rest: the pulse of both channels is
scaled by the same k, so the true R does not change. The mix goes through the library (`tools/offline_runner`,
`--input ot`) and its R is compared, sample by sample, with the replay of the unscaled signal.

**Checks.** The replay of the unmodified signal gives the board's R within 0.00002 (median). Without noise, R
moves by 0.0012 at most over the whole range of k.

**Result.** The excess depends on the regression's correlation r, and the runs with the noise as recorded and
doubled fall on the same curve:

| r of the regression | Excess in the mix (two noise sources) | Excess on the cold finger (four probes) |
|---|---|---|
| 0.98–0.99 | +0.1 to +0.2 | +0.3 to +2.1 |
| 0.94–0.95 | +0.4 to +0.5 | +1.3 to +4.3 |
| 0.84–0.91 | +0.7 to +1.8 | +3.3 to +4.1 |
| 0.74 | +2.4 to +3.2 | (the library withholds below r 0.8) |

- The estimator does read high with noise: about half a point at r 0.95, one at 0.90, two at 0.83.
- The cold finger read 1 to 3 points more than that at the same r. Additive noise through the estimator explains
  a part of what the finger showed, not the whole.
- The noise is correlated between red and infrared (+0.50 and +0.64), which pulls R towards the noise's own
  slope; R falls by about a third of R·(1 − r). This is why dividing R by r overcorrects.

**A flaw in the criterion as written.** It was fixed on the PI the library publishes, and in the mix that PI does
not follow the pulse (0.57 % with the pulse at 0.25 %): the slow baseline below 0.3 Hz was not scaled and enters
the PI band. By the letter the verdict was "the estimator explains it"; against r, which both the mix and the
finger report, it is "a part". The second reading is the one kept.

**Limits.** The noise of a finger with no pulse may not be the noise of a finger with a weak one. The "excess on
the finger" comes from comparing one hand with the other during breath-holds, and section 2 shows the hands are
out of step by up to half a minute at low PI: part of that excess may be delay, not level (section 3).

## 2. The delay between the two hands grows as perfusion falls

Hypothesis of Alex (2026-12-01). Checked on the crossover session: cross-correlation of the two hands' R (mean of
the two probes of each hand, 1 s medians) in windows of 4 minutes.

| PI of the colder hand | Delay against the other hand |
|---|---|
| 2 % or more | 0 ± 3 s |
| 1.3–1.9 % | 9 to 15 s |
| 1.0 % | 17 s |
| 0.5–1.1 % | 31 to 39 s |

It goes both ways: the right hand loses its delay as it warms, the left gains one as it cools. Between the two
probes of one hand the delay is 0 to 7 s. The last row is the weakest: the 31 s is from the first two-hand test,
and the 33–39 s of this session have a correlation of 0.24–0.39.

This is a delay **between two sites of one adult**, with one of them iced. It is not the delay between the
lungs and the probe, and it says nothing yet about a neonate (section 3).

## 2b. The crossover comparison with the delay removed (added 2026-12-01)

`experiments/two_hand_crossover_aligned_20261201.py`. Method and criterion fixed before running. (A) Per probe, the
lag against the other hand is estimated by cross-correlation in windows of 4 min and the reference is read at
t − lag. (B) Means over 2 min of the probe and of the other hand: a mean over whole breath-hold cycles depends
neither on a shift nor on a damping. Criterion: "delay" if the aligned fall of D from PI 0.5–1 % to the highest
bin is below 1 point on a probe, "level" if it stays above.

**Verdict: "level" on the four probes.** The delay is not what makes the cold finger read high.

| Fall of D from PI 0.5–1 % to the highest bin (points) | 82:5C | 87:A4 | 74:4C | 88:50 |
|---|---|---|---|---|
| At the same instant (the original) | 4.2–4.4 | 1.3–3.4 | 3.5–4.1 | 1.9–3.3 |
| Aligned by the lag (A) | 2.0–3.6 | 1.9–3.8 | 3.1 | 1.7–2.1 |
| 2 min means, lowest-PI window minus highest (B), unshifted / shifted | 4.3 / 4.2 | 1.6 / 1.7 | 4.3 / 3.7 | 4.0 / 3.4 |

- The lags found are −17 to +25 s, and the two probes of a hand agree. Removing them moves a bin by less than
  1 point, with one exception (82:5C at 0.7–1 %, +3.0 to +0.6, on 22 s of data). In (B) the shift changes D by
  0.6 points at most.
- (B) only uses windows where the probe's r is 0.8 or more; 87:A4's lowest such window has PI 1.1 %.

**What the windows show that the PI bins hid.** D is a difference of two hands, and both were changing. The
stretches where the reference hand was steady:

| Probe (reference steady at PI 2.5–3.4 %) | D per 2 min window, with own PI and r |
|---|---|
| 74:4C, right hand warming, min 2–12 | +4.4 (PI 0.8, r 0.92) → +3.4 (1.5, 0.982) → +1.8 (2.2, 0.993) → +1.2 (2.3, 0.994) → +0.6 (2.7, 0.995) |
| 88:50, right hand warming, min 2–12 | +4.8 (0.4, 0.87) → +3.9 (1.0, 0.988) → +2.7 (1.6, 0.995) → +2.1 (1.7, 0.996) → +1.4 (2.1, 0.997) |
| 82:5C, left hand cooling, min 12–22 | −0.4 (2.3, 0.995) → −0.2 (1.9, 0.993) → −0.3 (2.1, 0.993) → +0.4 (1.4, 0.979) → +2.6 (0.5, 0.865) |
| 87:A4, left hand cooling, min 12–18 | −1.4 (2.0, 0.993) → −0.9 (1.4, 0.983) → −1.2 (1.1, 0.966) |

- The two hands do not behave alike. The cooling hand is flat within half a point down to PI 1.1–1.4 % and rises
  only below. The warming hand falls 2 to 3 points between PI 1.5 % and 2.7 % with r at 0.98 or more, where the
  mix of section 1 gives 0.2 points at most: that part is not the estimator, and it is not the delay.
- So the excess is not one function of PI. Candidates, none measured: the probe's own temperature (the seed bag
  and the ice were on the probes too, and a LED's wavelength moves with temperature); the state of a finger that
  is re-perfusing against one that is closing; a drift with time, which this session cannot tell from PI.
- On the cooling hand, the one stretch with a weak pulse (82:5C, +2.6 to +3.0 points at r 0.865 against PI 2 %)
  is still above what the mix gives at that r (+1.4 to +1.8), by about a point.

## 2c. Six fingers, two blocks in opposite directions (added 2026-12-02)

`experiments/six_finger_two_hand_20261202.py`. Three probes per hand (left: 82:5C index, 87:A4 middle, 74:4C ring;
right: 88:50 ring, 74:84 middle, 73:FC index), two blocks of 34 and 35 min, seed bags and ice, breath-holds, no
notes, no reference oximeter. Criterion fixed before the session: 2 min windows with own PI 1.5-2.7 % and own
r >= 0.98, D on a hand while it warms against D on the same hand while it cools.

**Sequence, read from the PI.** Block 1 as on 2026-11-30: right hand from PI 0.4-0.5 % up to 2-4 %, left from
4-7 % down to no pulse. Block 2 the other way: left from 0.1-0.7 % up to 2-6 %, right from 1.3-2.1 % down to 0.2 %.
The breath-holds were deep: 2 min means of SpO2 down to 85 %.

**Verdict: the criterion is not evaluable.** Each hand is the other's reference, and in block 2 the right hand
never was one (r below 0.99 on its three probes from the first minute; it started at PI 1.3-2.1 %, not warm). The
left hand warming has no valid window; the left hand cooling in block 1 has one. The reference rule had to be
relaxed on seeing the data (two of the three probes with r >= 0.99) to have any window on the left hand at all.

What the session does show:

| | Windows | D, points (reference shifted by the lag) |
|---|---|---|
| Block 1, right hand, PI about 1 % (r 0.92-0.97) | 6 | +3.6 to +6.7 |
| Block 1, right hand, criterion zone, PI rising | 5 | +0.5 to +3.2, median +2.0 |
| Block 1, right hand, criterion zone, PI falling | 3 | +1.9 to +5.0, median +3.9 |
| Block 1, right hand, PI 2.5-4 % | 5 | +0.5 to +3.0 |
| Block 1, left hand cooling, criterion zone | 1 | +0.8 (-1.7 unshifted) |
| Block 2, right hand cooling, PI 0.8-1.4 % (r 0.93-0.96) | 6 | +0.3 to +3.3 |

- **The excess at low PI is reproduced a third time, and it is not the probe.** 74:4C read high on the right
  hand on 2026-11-30; today it is on the left hand and agrees with its two neighbours within 1 point at PI 2-7 %.
  The three probes now on the right hand read high while that hand is at PI 1-2 %.
- **No support for "the direction of the change".** Inside the criterion zone, on the same hand and block, the
  windows with PI falling read no lower than those with PI rising. Few windows, and the falling ones hold a deep
  breath-hold: it does not refute it either.
- **The cooling hand rises too when r drops.** Right hand in block 2: up to +3.3 at r 0.93-0.96, where the mix of
  section 1 gives about half a point. On 2026-11-30 the cooling hand was flat, but there its r stayed at 0.98.
- **Fingers of one hand differ.** The three of the left hand agree within 1 point. On the right, 74:84 (middle)
  reads 1 to 4 points above 88:50 (ring) through both blocks, at similar PI and r. A finger-to-finger (or
  probe-to-probe) offset as large as the effect being measured; not separated here.
- **The lag between hands is confirmed:** 18 to 23 s with the colder hand at PI 1-2 %, 38 to 43 s at PI about 1 %
  with r 0.94, a few seconds above PI 2.5 %.

**Why the design fails.** A hand can only be measured while the other is warm and steady. A block that starts
with one hand cold and the other half-warm has no reference for most of its length. A reference that does not
take part (a site kept warm throughout) is what the two-hand design lacks.

## 2d. One hand kept warm as the reference (block 3, added 2026-12-02)

Proposed by Alex after 2c: both hands warm at the start, then cool one. Same script, same six probes, 55 min
(22:51-23:46). Right hand untouched: PI 2.5-13 %, r 0.99 or more, a valid reference in all windows but four. Left
hand from PI 4-8 % down in steps to 0.4-0.6 % (min 26-36), then back up to 1.2-2.2 % only. Deep breath-holds again.

Criterion, written before opening the data: per left-hand probe, baseline = median D of its initial windows with
own PI above 2.7 %; D' = D - baseline (2 min means, reference shifted by the lag). (a) "reads high at low PI" if
the median D' in the zone (PI 1.5-2.7 %, r >= 0.98) is above +1 point on two of the three probes. (b) "direction"
if in the zone the median with PI rising and with PI falling differ by more than 1 point on two probes.

| | 82:5C | 87:A4 | 74:4C |
|---|---|---|---|
| Baseline D (both hands warm) | +0.87 | +1.25 | +1.00 |
| (a) Median D' in the zone (windows) | +0.50 (9) | -0.16 (5) | +0.17 (5) |
| (b) Zone, PI falling / rising | +0.56 / +0.34 | -0.16 / one window | +0.09 / +0.17 |

**Verdict by the criterion: (a) does not read high in the zone; (b) not the local direction of PI** (87:A4 not
evaluable in b).

**What the criterion did not ask, and the windows show.** The zone mixes two stretches that do not agree:

| D', windows with own PI 1.0-2.7 % and r >= 0.98 | 82:5C | 87:A4 | 74:4C |
|---|---|---|---|
| Before the deep cold (min 6-26) | -0.8 to +1.0, median +0.3 | -0.8 to +0.2, median -0.3 | -0.3 to +0.5, median +0.1 |
| After it (min 38-54) | +1.1 to +2.8, median +2.3 | +1.4 to +3.4, median +2.5 | +1.5 to +3.6, median +2.4 |

- Same PI, same r, the same finger and probe, the reference steady: the reading is 2 to 2.5 points higher after
  the finger has been at PI 0.5 % for ten minutes than before, on the three probes, and it stays so for the 16
  minutes that remain. Post hoc: this split was not in the criterion.
- It is what 2026-11-30 and block 1 showed as "the warming hand reads high and the cooling hand does not". It is
  not the warming as such (the local slope of PI makes no difference); it is the state after the cold.
- On the way down, before the deep cold, D' stays within 1 point of zero down to PI 1 % with r 0.984-0.992. PI by
  itself, between 1 and 2.7 %, does not make the probe read high.
- With the pulse weak (PI 0.4-0.7 %, r 0.83-0.97) D' is -0.7 to +2.8, scattered.
- Candidates, not separated: the probe's own temperature (the fingers were at room temperature or colder for 20
  min; a LED's wavelength moves with temperature), the tissue after the cold (venous pooling, blood volume), or
  a drift with time. The session ends before the hand is back to its first state, so "it goes away when the hand
  is warm again" has not been seen.
- With both hands warm the left hand reads 0.9 to 1.25 points above the right, and inside the right hand 74:84
  reads 0.7 to 1.15 above the mean of the three in every window: steady offsets between fingers or probes.
- Lag of the left hand against the right: 4-10 s with both warm, 15-25 s at PI 1-2.5 %, 33-54 s below 1 %.

## 2e. Why the peak of R comes two minutes after breathing stops (added 2026-12-03)

Observation of Alex on the fleet viewer, six probes, warm hands (PI 1-2 %): a breath-hold of about 100 s, and the
peak of R about 120 s after he stopped breathing. `experiments/apnea_to_r_peak_20261203.py`: the shape of the
breath-hold cycles recorded in block 3 (first 26 min, both hands warm), and a textbook oxygen-store model whose
parameters are assumed (adult at rest), not measured on the subject.

**The peak is not a latency.** R does not wait 120 s and then jump: it climbs during the hold and turns when
blood oxygenated by the first breath reaches the finger. The 120 s are the hold itself plus the way to the finger:

| Stage | What happens | Time |
|---|---|---|
| 1. Oxygen store | The lungs keep giving oxygen to the blood; alveolar PO2 falls from the first second, but on the flat top of the dissociation curve the saturation barely moves | saturation leaving the lungs is 1 point down after 8 to 23 s (model, by lung volume) |
| 2. Lungs to finger | The blood itself travels (not the pulse wave): pulmonary veins, left heart, arteries, the finger's own bed | 15 to 20 s in an adult (literature; assumed 15 s + 5 s of mixing) |
| 3. The library | 6 s sliding window of the R regression | 3 s |
| → R leaves its baseline | 1 point of SpO2, 0.03 of R | about 45 s after the last breath |
| 4. The rest of the hold | Now on the steep part of the curve: each second without breathing lowers the saturation more than the one before | until the first breath: 100 s |
| 5. The first breath, delayed | Alveolar gas is restored in one or two breaths; that blood needs stages 2 and 3 to show | + 16 to 20 s |
| → **Peak of R** | | **about 120 s** |

**What the recording gives** (no breathing marks in it, so durations and shapes only):

| Five full holds, right hand (PI 3-7 %) | |
|---|---|
| R rises before its peak for | 66 to 78 s, median 73 |
| R falls by half after the peak in | 4 to 13 s |
| Peak of R | 0.88 to 1.18 (89 to 78 % on the library curve, extrapolated below 85 %) |
| Left hand later than the right | 3 to 16 s |

- Rise of 73 s and peak at 120 s put the start of the rise about 45 s after the last breath. The model with a
  deep breath in gives 46 s, and 70 s of rise. They agree.
- The model's lowest reading comes 16-17 s after the first breath whatever the length of the hold (40 to 120 s):
  the position of the peak says when the hold ENDED, not how fast the instrument answers.
- Depth: after 100 s the model gives 88 % on full lungs (6 L) and 62 % on a normal breath (3.6 L). The recorded
  78-89 % say these were full-lungs holds, or shorter than 100 s.
- The asymmetry (a minute up, seconds down) is the physiology: desaturating is emptying a store, re-oxygenating
  is one breath.

**Tried and dropped: dating the holds from the signal.** The respiratory modulation of the PPG baseline
(0.16-0.5 Hz, common to the six probes) does quieten during the holds, but not cleanly enough here: the quiet
runs come out at 45 to 95 s depending on the threshold, and the end of a run falls 4 to 23 s before the right
hand's peak. Slow vasomotor waves (about 0.1 Hz) and movement share the band.

**What follows.**
- "How long until an apnoea shows" is the 45 s (first visible change, adult, full lungs), not the 120 s. With
  lungs not full the model gives about 31-34 s. A neonate's store is far smaller and its circulation faster
  (10-20 s and 5-8 s in the literature); not measured here.
- A hold with its recovery lasts 2 to 2.5 min. The 2 min windows of sections 2b-2d do not hold a whole cycle;
  the analysis of block 3 with 4 min windows is in section 2f.
- After several holds R shows smaller peaks every 26 to 36 s (min 7-9, 15-17, 20-24). They are single breaths
  between holds (Alex, 2026-12-03: taken on purpose, to keep SpO2 low for a while). Each one is a small copy of
  the cycle above: one breath, a fall of R in seconds, and the climb again.
- To measure stages 1 to 5 instead of inferring them: a note (or a key) at the last breath and at the first one.
  Done by the clock the same day: section 2f.

## 2f. Breathing by the clock: the stages measured, and the two hands by level (block 4, added 2026-12-03)

Session of Alex, 13:33 to 14:00, six probes as in 2c. Cycles of 5 min by the clock, starting at 13:40, 13:45 and
13:55: 2 min without breathing, 2 min with one single breath every 30 s, 1 min breathing normally; 13:50-13:55
without breath-holds. Both hands cold at the start; the right one warms first, the left one stays cold through
the first two cycles and is warm in the third. No reference oximeter. The times of the breaths are the clock's as
Alex followed it (no key pressed): good to a few seconds. `experiments/apnea_to_r_peak_20261203.py`, parts 3
and 4; figure `block4_timed_breath_holds.png` (not versioned).

**The stages of 2e, measured** (median of the three probes of a hand; seconds from the last breath unless said):

| | 13:40 | 13:45 | 13:55 |
|---|---|---|---|
| Right hand: PI of its three fingers | 1.3-4.2 % | 1.5-4.9 % | 2.7-6.9 % |
| R leaves its lowest value by 0.03 | 59 | 58 | 47 |
| R half way up | 97 | 106 | 96 |
| R turns after the first breath (taken at 120 s) | 149 | 148 | 141 |
| Peak of R (SpO2 on the library curve) | 0.90 (88.8 %) | 0.93 (87.6 %) | 1.03 (83.7 %) |
| From each of the four later breaths to the turn of R | 25 to 31 | 22 to 25 | 16 to 19 |
| R half way down after breathing normally again | 37 | 32 | 21 |
| Left hand: PI of its three fingers | 0.5-0.7 % (r below 0.8 in the hold) | 0.7-1.1 % | 2.7-2.9 % |
| Left hand behind the right (cross-correlation) | 18 | 38 | 20 |
| Left hand: from a breath to the turn of R | 45 to 57 | 57 to 69 | 31 to 44 |
| Left hand: R half way down after breathing normally | 54 | 53 | 36 |

- Section 2e inferred 45 s for the first visible change and 16-20 s from the first breath to the peak. Measured
  on a warm hand: 47 to 59 s and 21 to 29 s. The picture of 2e holds; the way from the lungs to the finger is 5
  to 10 s longer than assumed, except in the third cycle (warmest hand), which matches it.
- Every single breath is seen: R turns, falls for about 10 s and climbs again until the next one arrives.
- The delay belongs to the hand far more than to the finger's PI. Within the right hand the finger with the
  lowest PI (1.2-1.5 %) turns 2 to 4 s after the other two (2.3 and 4.8 %). The whole hand gains 5 to 9 s between
  the second cycle and the third.
- The left hand at PI 2.7-2.9 % and r 0.997 is still 20 s behind the right. The table of section 2 (0 ± 3 s at
  PI 2 % or more) does not hold for a hand that was cold a quarter of an hour before: the finger's PI does not
  give the delay.
- Breathing normally with no breath-holds (13:52:30-13:55:00) the right hand's R is 0.59 (101.0 % on the curve,
  not clamped); after each recovery with full breaths it goes down to 0.42-0.48 (105 to 107 %). Both are shown as
  100 %. Not investigated; it belongs to the shape of the curve at the top.

**Left hand minus right hand, by saturation level** (pairs of 1 s; each left probe read later by its own delay,
found by cross-correlation in windows of 4 min; r ≥ 0.98 in both hands; points of SpO2 on the library curve).
The two levels were chosen on seeing the data.

| | Right R below 0.62 (above 99.7 %) | Right R above 0.80 (below 92.7 %) | Left hand: PI, r, delay |
|---|---|---|---|
| Block 3, before the ice (26 min) | +0.8 to +1.1 (left R = 0.95-0.96 of right) | +0.7 to +1.4 (0.96-0.98) | 2.6-3.9 %, 0.997, 16 s |
| Block 3, after the ice (17 min) | +2.2 to +2.9 (0.87-0.90) | +5.0 to +5.7 (0.85-0.86) | 1.2-1.6 %, 0.985-0.992, 23-27 s |
| Block 4, 13:55 cycle (left hand cold until about 13:51) | +1.1 to +2.1 (0.90-0.95; under 40 s of data) | +2.6 to +3.4 (0.90-0.93) | 2.5-2.8 %, 0.997, 12 s |

- This is block 3 redone with windows of 4 min (pending from 2d and 2e). The excess after the ice holds: +2.7 to
  +3.1 points over the base on average (2d gave +2.3 to +2.5 with 2 min means).
- It is not a constant: about +1.5 over the base near normal saturation and about +4 when desaturated. As a
  ratio it is nearly the same at both levels: the left hand's R is 0.95-0.98 of the right's before the ice and
  0.85-0.90 after it. Read at first as "the cold leaves R scaled down, not shifted"; section 2g shows that a
  shift of about 1.4 points with flattened peaks fits as well, and better at the median.
- A slower and more spread arrival of the blood (the delay goes from 16 to 25 s) flattens the peaks and fills
  the troughs: it could add to the excess when desaturated, and it would take from it near normal saturation.
  The +2.2 to +2.9 near normal saturation is therefore not that.
- Block 4 points the same way with less weight: one cycle, and both hands came from cold that day (the right
  one earlier). With the left hand cold (first two cycles) its r is below 0.98 almost throughout, so this
  comparison cannot be made there.
- Still not separated: probe temperature, tissue after the cold, or time. The candidates are gone through in
  section 2g.

## 2g. Why would the cooled hand read higher: candidate causes (added 2026-12-03)

Asked by Alex. Two sources: checks on the recording of block 3 (`experiments/after_cold_causes_20261203.py`), and
a literature search made by a subagent, mostly from abstracts and **not verified against the full texts** (the
references are in the conversation log's session of this date; the ones named here are the load-bearing ones).

**What the recording says**

- **The cooled hand moved, not the reference.** The 5th percentile of R (right after a recovery with full
  breaths: arterial saturation 99-100 % in both hands) is 0.559 / 0.516 / 0.548 in the right hand before the ice
  and 0.559 / 0.522 / 0.550 after; in the left hand it goes from 0.509 / 0.526 / 0.525 to 0.491 / 0.474 / 0.489.
- **Shift or scale: not separated.** By percentiles of R (no alignment in time needed; mean of the three probes
  of each hand; left minus right, after against before): 5th percentile +1.5 points of SpO2, median +1.3,
  95th percentile +3.6. Equal at the floor and at the median, larger only at the peaks, which is where a slower
  and more spread arrival (delay 16 s before, 23-27 s after) flattens the left hand's curve. A shift of about
  1.4 points plus flattened peaks fits this better than a scaling of R; the pairs of 2f cannot tell them apart.
- **The finger did not come back after the ice.** Infrared light on the photodiode is still 10-15 % above its
  level before (19-39 % during the ice; red within 7 %), PI 1.1-1.3 % against 2.1-3.2 %.
- **The instantaneous state does not give the excess.** On the way down (min 18-20, PI 0.9-2.1 %, infrared
  +6 to +27 %, delay 29-38 s) left R / right R is 0.94-0.99. On the way back (min 40-50, PI 1.0-2.0 %, infrared
  +0 to +19 %, delay 22-34 s) it is 0.80-0.92, and it does not fade in the 12 min recorded. The dip of min 18-20
  lasted two minutes; the ice, ten.

**The candidates**

| Candidate | For | Against | Standing |
|---|---|---|---|
| Vasoconstriction closes the arteriovenous shunts of the finger; less pulsating venous blood in the reading | The textbook explanation, and the direction and size published at normal saturation: a hand in water at 15 °C reads higher than the other at 45 °C (Schramm 1997); +2 % with thermoregulatory vasoconstriction at the same PaO2 (Hynson 1992); cold digits 99-100 % against 96-97 % warm, "as much as 3 %" (Masimo white paper) | Nobody measured it in desaturation or during re-warming; Talke 2006 calls the mechanism speculative; three studies point the other way | **First candidate.** It also means the question may be which hand is right: under this explanation the warm hand reads low |
| Positive bias at low perfusion in general | PI below 1.5 % reads high in Nellcor and Masimo against arterial blood (Gudelunas 2024); our fingers are at PI 1.1-1.3 % after the ice | It names the fact, not the mechanism; the same PI on the way down gave nothing here | Consistent; probably the same thing as the row above |
| Smaller vessel calibre changes the ratio (pulsatile attenuation is not proportional to absorption in large vessels) | McEwen 2009: the ratios depend on finger temperature and vessel calibre | One study, read as abstract; expected to shrink in desaturation | Possible |
| Slower, more spread arrival of the blood | Measured: delay 16 s to 23-27 s; hypothermia lengthens the finger's response (MacLeod 2005) | It cannot raise the reading at the floor or at the median | Explains the extra at the peaks, not the shift |
| Contact pressure of the probe, posture and height of the hand | Not controlled and not recorded; ice and bags were handled on that hand; published effects of pressure reach 2 points below diastolic pressure, and a dependent finger reads 1.5 to 7.8 % lower (Kim 1986) | Three probes moved alike | **Live candidate.** Pressure by hand moves the reading 1 to 3 points, either way (section 2i); repeated with a free finger: pulse closed at medium and high, under 1 point at low (section 2j); height: under 1 point (section 2h) |
| Tissue blood volume changes the red / infrared path lengths | Infrared DC shows less blood after the ice | Models give under a few % above 70 % (Schmitt 1991, Mannheimer 1997) and the opposite direction | Unlikely |
| LED wavelength with temperature | Multiplicative on R | 0.11 nm/°C on the red LED (Reynolds 1991): a LED 15 °C colder reads 0.5 to 1 point LOWER. Wrong direction for a cold probe; it would only add if the probe were warmer than at the start | Ruled out as the cause (it may hide part of it) |
| Haemoglobin spectra with temperature | — | Under 1 % of R, wrong direction (Sfareni 1997) | Ruled out |
| Light reaching the photodiode around the finger (optical shunt, probe displaced) | A colder finger is thinner | It lowers the reading at high saturation and raises it at low (Barker 1993): wrong shape; three probes at once | Ruled out |
| Noise through the estimator | — | r 0.985-0.992 after the ice: +0.1 to +0.2 points (section 1) | Ruled out |
| Gains, LED current, ambient light | — | LED current 49.8 mA throughout; same gains before and after in two of the three probes; ambient 1.5 % at most, subtracted | Ruled out |
| Drift of the reference hand, or drift in time | — | Right hand's floor unchanged; left / right flat for 24 min before the ice | Ruled out |

- Our +1.5 points near the top is inside the 2 to 3 points published for a cold hand. The larger excess in
  desaturation has no published counterpart; here part of it is the flattened peaks.
- Not measured in any of these sessions and needed to go further: skin temperature of the finger, an arterial or
  independent reference, and the pressure of the probe on the finger.

## 2h. Height of the hand: one hand up and the other down, by the clock (added 2026-12-03)

Alex saw that raising a hand raises its PI. Cold lowers PI and raises the reading; if what raises the reading is
less venous blood, raising the hand (which empties it) should raise the reading too, with PI going the other way.
Session of 21:20, six probes, both hands warm, sitting, calm steady breathing, no breath-holds; five steps of
2 min by the clock: armrests / left up, right down / armrests / left down, right up / armrests. Heights not
recorded. `experiments/hand_height_20261203.py`.

**Criterion, fixed before measuring:** per finger, the median of the last 90 s of each posture minus the mean of
the two rests around it, only with r >= 0.98; an effect is 1 point or more, of opposite sign up and down, in both
hands. SpO2 is read from R with the library's curve, not from the SpO2 column, which stops at 100.

| Finger | Up: SpO2 | PI | IR light | red light | Down: SpO2 | PI | IR light | red light | Null |
|---|---|---|---|---|---|---|---|---|---|
| 825C left index | +0.11 | x2.21 | x1.63 | x1.23 | -0.10 | x0.67 | x0.82 | x0.86 | +0.03 |
| 87A4 left middle | -1.17 | x1.35 | x1.59 | x1.24 | -0.67 | x0.52 | x0.61 | x0.71 | -0.06 |
| 744C left ring | -0.29 | x0.92 | x1.79 | x1.28 | -0.40 | x0.51 | x0.69 | x0.71 | -0.11 |
| 8850 right ring | +0.22 | x1.48 | x1.60 | x1.24 | -0.98 | x0.55 | x0.57 | x0.67 | +0.14 |
| 7484 right middle | +0.02 | x1.47 | x1.42 | x1.19 | -1.76 (*) | x0.45 | x0.59 | x0.65 | -0.27 |
| 73FC right index | +0.45 | x1.75 | x1.52 | x1.20 | -0.33 | x0.71 | x0.85 | x0.89 | -0.17 |

SpO2 in points; the rest relative to the mean of the two rests. Null = the middle rest against the mean of the
first and the last, the same arithmetic with no posture in it. (*) only 13 % of its 90 s has r >= 0.98.

- **The criterion is not met.** No finger moves 1 point with opposite signs up and down. Hand means: left
  -0.45 up and -0.39 down; right +0.23 up and -1.02 down.
- **Height moves the pulse and the light a great deal, and the reading hardly.** Up: PI x0.9 to x2.2, infrared
  light x1.4 to x1.8, red x1.2 to x1.3. Down: PI x0.45 to x0.71, infrared x0.57 to x0.85. The reading stays within
  half a point in four fingers up, and within one point in five fingers down.
- **Down reads lower in all six fingers** (-0.1 to -1.0, and -1.8 in the finger with little valid data), beyond
  the null (within 0.3) in five. Same direction as the dependent finger of Kim 1986, and smaller. **Up does not
  read higher:** +0.0 to +0.45 in four fingers, -0.3 and -1.2 in two.
- **The baseline is steady:** the three rests of each finger are within 0.4 points. Inside a step the reading
  still wanders by half a point to a point in slow waves, which is the size of what is being looked for.
- **What changes in the light is not the same up and down.** Of the light that changed, the red relative to the
  infrared (ln of one ratio over ln of the other) is 0.42 to 0.49 with the hand up and 0.67 to 0.94 with it down;
  the pulse's own R is 0.59 to 0.65. The blood that pools with the hand down absorbs relatively more red than
  the blood that leaves on raising it, as venous blood would. Descriptive only: a change of level does not follow
  the calibration of the pulse.
- **PI does not answer alike in every finger:** x2.2 in the left index, x0.92 in the left ring (it fell to 3 % in
  the first 20 s and came back). The collapse Alex saw live on the right index before the session did not repeat
  in it (x1.75, amplifier output 0.65 V at most).

What it means for section 2g. A warm hand whose PI doubles or halves with posture reads within a point of
itself: the excess after the cold (+1.4 points at the median, more at the peaks) is not PI as such, and it is
not the height of the hand at the scale of this test. Emptying a warm hand by raising it does not raise its
reading, which is no support for "the warm hand reads low because of its venous blood"; it does not rule it out
either, since gravity empties the veins without closing the arteriovenous shunts. One adult, one repetition.

## 2i. Pressing the probe on the finger: three fingers pressed together, by the clock (added 2026-12-03)

The open candidate of section 2g. Session of 22:00, left hand only, its three probes one on top of the other so
that one push presses the three; warm hand, calm breathing, no breath-holds; seven steps of 1 min by the clock:
none / medium / none (a few coughs) / high / none / low / none. Pressed by hand: no force was measured, the
levels are the operator's, and nothing says the three fingers got the same. `experiments/probe_pressure_20261203.py`.

**How it is measured.** No criterion was fixed for this protocol beforehand; the arithmetic is that of section 2h
with the window shortened to the step: per finger, the median of the last 40 s of each pressed minute minus the
mean of the two unpressed minutes around it, with r >= 0.98; an effect is 1 point or more. Null = an unpressed
minute against the unpressed minutes before and after it.

| Finger | Low: SpO2 | PI | IR light | Medium: SpO2 | PI | IR light | High: SpO2 | PI | IR light | Null |
|---|---|---|---|---|---|---|---|---|---|---|
| 825C left index | -2.75 | x1.09 | x1.84 | +1.70 | x0.78 | x2.72 | no valid R (r 0.90) | x0.14 | x2.89 | +0.71, -0.53 |
| 87A4 left middle | +0.38 | x1.76 | x1.40 | -2.26 | x0.47 | x1.73 | -2.60 | x0.75 | x1.99 | +0.37, +0.05 |
| 744C left ring | +1.14 | x2.59 | x2.49 | +1.21 | x3.58 | x2.89 | +0.43 (64 % valid) | x0.33 | x4.58 | +0.38, -0.55 |

SpO2 in points; PI and light relative to the mean of the two unpressed minutes.

- **Pressure moves the reading by 1 to 3 points, at once and for as long as it lasts.** Six of the eight valid
  cases are beyond 1 point and beyond the null (within 0.7): +1.7, +1.2, +1.1 and -2.3, -2.6, -2.8. In the
  figure each is a clean step at the minute and back at the next, not noise. This is three times what the height
  of the hand did (section 2h) and the size of the excess after the cold.
- **The direction is not one.** Up in the ring finger at low and medium; down in the middle finger at medium and
  high; in the index, up at medium and down at low. Nor does it grow with the level. "Pressure squeezes out
  venous blood, so the reading rises" does not hold as a rule here.
- **The light answers in order, the pulse does not.** Infrared light: low x1.4 to x2.5, medium x1.7 to x2.9, high
  x2.0 to x4.6, graded in each finger. PI goes either way: x3.6 in the ring at medium, x0.47 in the middle at
  medium; at high it collapses in the index (0.4 %) and the ring (1.1 %), as under a cuff, and r falls to
  0.75-0.90.
- **Not light from one probe into another.** The ambient phase stays under 1 % of the level, pressed or not, and
  its spread does not grow when pressed.
- **A change of light this size is also a change of geometry.** A finger pressed flat is thinner and the emitter
  and the photodiode are closer; blood is not all that moved. Of the light that changed, red relative to
  infrared is 0.60 to 0.82 (0.42-0.49 with the hand up, 0.67-0.94 with it down, section 2h).

What it means for section 2g. The pressure of the probe can move the reading by as much as the cooled hand's
excess, so it is a live candidate and it has to be controlled in any further test with ice (nothing handled on
the measured hand, or the probes fixed). Against it being the cause of that excess: after the ice the infrared
light was 10 to 15 % above its level before, while every pressure here that moved the reading moved the light
by 40 % or more. For use on a neonate, how tight the probe is wrapped is a source of error of this size (Bucher
1994). One adult, one repetition, pressure not measured.

## 2j. Pressing again with one finger left alone: the pressure was too much, and the free finger is no reference (added 2026-12-03)

Alex's proposal after section 2i: press two fingers and leave the third alone, to subtract what the hand does by
itself. Session of 22:33, left hand, the probes of the middle and ring fingers one on top of the other and
pressed together by hand, the index free and still; the seven steps of 22:00 (none / medium / none / high / none
/ low / none, 1 min each by the clock), read from the light since no note was typed. It is not the nine-minute
programme with each level twice that was proposed, so the test of "same sign twice" cannot be applied. No force
measured; order of the stack not recorded. `experiments/probe_pressure_ref_finger_20261203.py`.

**Criterion, fixed before measuring:** D = SpO2 of the pressed finger minus SpO2 of the index, sample by sample,
only with r >= 0.98 in both; the median of D over the last 40 s of each pressed minute minus the mean of that
median in the two unpressed minutes around it; an effect is 1 point or more; the index is a reference only if
its own reading changes by less than 0.7 points between pressed and unpressed minutes.

| Finger | Level | Own reading | Minus the index | PI | IR light | r | Library |
|---|---|---|---|---|---|---|---|
| 87A4 left middle | low | -0.91 | -0.25 | x1.28 | x1.70 | 0.998 | published |
| 87A4 left middle | medium | no valid R | no valid R | x0.09 (0.31 %) | x3.55 | 0.76 | held 91 % |
| 87A4 left middle | high | no valid R | no valid R | x0.06 (0.26 %) | x3.60 | 0.57 | held |
| 744C left ring | low | +0.09 | +0.65 | x1.75 | x1.63 | 0.999 | published |
| 744C left ring | medium | no valid R | no valid R | x0.05 (0.27 %) | x4.82 | 0.71 | held |
| 744C left ring | high | no valid R | no valid R | x0.04 (0.25 %) | x6.65 | 0.70 | held |

SpO2 in points; PI and light relative to the mean of the two unpressed minutes around. Null (an unpressed minute
against the unpressed ones before and after it): middle +0.00, +0.37; ring +0.23, +0.10; index -0.50, +0.33.

- **Medium and high closed the pulse in both fingers, so they say nothing about the reading.** PI 0.25 to 0.31 %,
  r 0.57 to 0.76, and the library held the reading, as it should. The pressure was well above that of 22:00 at
  the same word: infrared light x3.6 and x4.8 at "medium" here, x1.7 to x2.9 then (section 2i), where the pulse
  survived. A level named by the hand does not repeat from one session to the next.
- **At low, under 1 point either way.** Middle -0.91 by itself and -0.25 against the index; ring +0.09 and +0.65.
  The +1.1 of the ring at low of 22:00 does not repeat. The minute was not steady either: the light starts at
  x1.5 to x1.8, sits at x1.4 to x1.7 and ends at x1.85, and the readings drift through it instead of stepping.
- **The free finger does not carry the waves of the other two.** In the unpressed minutes the reading of the
  index correlates with that of the middle and the ring at +0.05 to +0.80 (four of the eight under +0.3); the
  spread of the difference (0.27 to 0.55 points) is larger than that of the pressed finger by itself (0.04 to
  0.49) in seven of eight. The slow waves are each finger's own, and the index has the largest (0.33 to 0.55).
  Subtracting it adds noise. By the letter of the criterion the index passes (its own change: -0.62 at low,
  +0.21, +0.25), but only just, and its null is as large (-0.50, +0.33).
- **On release the estimator dips for a few seconds, and the library holds almost all of it.** In the 2 to 10 s
  after letting go, with the light falling back and PI jumping to 12-29 %, R with r >= 0.98 reads 4 to
  21 points low (down to 87.5 and 79.5 in the ring). The library published 2 points or more below the level
  before for 1.0 s at most (ring, first release, down to 87.5). Not separated here: a real dip of the blood that
  re-enters, or the 6 s window holding the ramp of the light, which is common to the two channels and so passes
  the r gate.
- **After hard pressure the finger comes back fuller:** light 9 to 14 % below the first minute and PI x1.1 to
  x1.4 (reactive hyperaemia); the reading 0.3 to 0.9 points above the first minute in both.
- Of the light that changed, red relative to infrared: 0.62 to 0.70, as in section 2i.

What it means. This session adds nothing for or against section 2i: where the pulse survived the effect was
under 1 point, and the two levels that moved the reading at 22:00 were not reached with a pulse. Two things for
the next attempt: the force has to be measured or bounded (a kitchen scale under the stack, or the infrared light
kept under about x2.5 of its level at rest, where the pulse survived at 22:00), and a finger left alone is not a
reference, so each level has to be repeated on the same finger instead. One adult, each level once.

## 3. What the two findings do to each other, and what they mean

- **The delay distorts the comparisons** (Alex): comparing instantaneous values of two fingers at different
  perfusion mixes a difference of level with a difference of time. With breath-holds throughout the session, the
  1.3–4.3 points of the crossover test, and therefore the "1 to 3 points the noise does not explain", may be
  partly this. The medians per PI bin average over the breath-holds; they do not remove a delay that itself
  changes with PI. Redone in section 2b: the delay is not it (the aligned fall stays at 1.7 to 3.8 points).
- **For a neonate with one probe** (Alex): there is no comparison between sites, so nothing is distorted; what
  remains is the absolute delay of the site, and circulation times in a neonate are much shorter than in an
  adult. It is expected to be much smaller; it has not been measured here.
- **What does not depend on the delay:** section 1. The mix has no second site and no timing; the excess it shows
  is the estimator's own, about half a point at r 0.95.

## 3b. The same on a neonate against its monitor (SUBJ14, added 2026-12-01)

`experiments/neonate_error_vs_r_20261201.py`, on the pairs of the 2026-11-25 campaign (8 s windows ending at each
reading of the ward monitor; our SpO2 from the window's R on the library curve, not clamped). Criterion fixed
before looking: at the same monitor reading, our SpO2 at r < 0.90 minus our SpO2 at r ≥ 0.95.

| Monitor reads | r 0.80–0.85 | r 0.85–0.90 | r 0.90–0.95 | r 0.95–0.98 |
|---|---|---|---|---|
| 95 % | +1.8 | +1.6 | +0.5 | 0.0 |
| 97 % | +1.9 | +1.9 | +0.8 | +0.1 |
| 98 % | +2.4 | +1.8 | +1.2 | 0.0 |
| 99 % | +2.8 | +1.8 | +0.5 | (9 pairs) |
| 100 % | +2.5 | +1.7 | +0.1 | — |

(Our SpO2 minus the monitor, median, points; 959 usable pairs.) Pooled over the levels with enough pairs in both
groups: **+1.98 points [+1.48, +2.62]** between r 0.87 and r 0.96. The mix of section 1 predicts +0.87 for those
two values of r.

- The effect is in a neonate, with one probe against one monitor: no second site, so the delay of section 2 does
  not enter. It is about twice what additive noise through the estimator gives, as on the adult finger.
- Within this baby it is r, not PI, that orders the excess (r against PI: Spearman 0.42; PI 0.63 % at r 0.80–0.85,
  0.74 % at r 0.95–0.98).
- One neonate. SUBJ13 and SUBJ12 have no window with r below 0.90. Where SUBJ12's r dips to 0.95–0.98 (PI
  1.6–1.9 %) it reads **lower**, not higher: possibly noise correlated between the channels (movement), which
  pulls R towards 1. Not measured.
- At r 0.80–0.90 the library publishes (the gate is at 0.8) and, by its PI ramp, SpO2_SQI is about 0.1 at PI 0.65 %.

## 4. Open

- Why the warming hand reads 2–3 points high at PI 1.5–2.7 % with r ≥ 0.98 while the cooling hand does not
  (section 2b): probe temperature, re-perfusion or drift. A session where the probe is not heated or iced with
  the hand, and where each hand goes down and comes back, would separate them. Not proposed in detail yet.
- Whether the excess the estimator produces (a function of r) should be corrected, flagged or left: no decision.
- The r threshold (0.8) and SpO2 at a weak pulse: no decision (`docs/two_hand_crossover_20261130.md`).
- The neonates already measured reach this zone (`experiments/neonates_r_vs_pi_20261201.py`, every second with
  the probe applied): SUBJ14 has 64 % of its time at PI below 1 % with a median r of 0.90 there (5th percentile
  0.73), SUBJ13 41 % with r 0.98; the other still babies stay above PI 1 % with r 0.99. On the curve of section
  1, r 0.90 is about one point of excess. Whether SUBJ14's reading against its reference shows it has not been
  looked at: the next analysis to do, and it needs no new session.
