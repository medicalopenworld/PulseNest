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
