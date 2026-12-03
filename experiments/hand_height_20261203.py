"""Does the height of the hand move the reading? One hand up and the other down, by the clock (2026-12-03 21:20).

Why this exists
---------------
The excess of the cooled hand (docs/low_perfusion_estimator_and_delay_20261201.md, section 2g) has "height of the
hand" among its open candidates, and Alex saw that raising a hand raises its PI. Cold lowers PI and raises the
reading; raising the hand raises PI, and if less venous blood is what raises the reading, it should raise the
reading too. A test without cold, without breath-holds and with each hand as the other's control.

Protocol (Alex, six probes, sitting, calm steady breathing; steps of 2 min by the clock from 21:20:00)
  0-2 min   both hands on the armrests
  2-4 min   left hand up, right hand down
  4-6 min   both hands on the armrests
  6-8 min   left hand down, right hand up
  8-10 min  both hands on the armrests
Heights not recorded.

Criterion, fixed before measuring (conversation_log, 2026-12-03): per finger, the median of the last 90 s of each
posture minus the mean of the two rests around it, only with r >= 0.98; "there is an effect" if it is 1 point of
SpO2 or more, of opposite sign up and down, in both hands. SpO2 is read from R with the library's curve
(123.98 - 39.13 R) and not from the SpO2 column, which stops at 100.

    python experiments/hand_height_20261203.py

Cache: captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261203/hand_height_25hz.npz (not versioned).
Figure: .../20261203/figs/hand_height.png (not versioned).

Result (2026-12-03; one adult, one session, one repetition, provisional)
------
- The criterion is not met: no finger moves 1 point with opposite signs up and down. Left hand -0.45 points up
  and -0.39 down; right hand +0.23 up and -1.02 down.
- Height moves the pulse and the light a great deal (up: PI x0.9 to x2.2, infrared light x1.4 to x1.8, red x1.2
  to x1.3; down: PI x0.45 to x0.71, infrared x0.57 to x0.85) and the reading hardly: within half a point in four
  fingers up, within one point in five fingers down.
- Down reads lower in all six fingers (-0.1 to -1.0; -1.8 in 7484, with r >= 0.98 only 13 % of its 90 s), beyond
  the null contrast (within 0.3) in five. Up does not read higher: +0.0 to +0.45 in four, -0.3 and -1.2 in two.
- The three rests of each finger are within 0.4 points; inside a step the reading wanders half a point to a
  point in slow waves.
- Of the light that changed, red relative to infrared: 0.42 to 0.49 up, 0.67 to 0.94 down (the pulse's R is 0.59
  to 0.65): the blood that pools with the hand down absorbs relatively more red. Descriptive only.
- Report: section 2h.
"""
import os
import sys
from multiprocessing import Pool

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from experiments import after_cold_causes_20261203 as AC   # noqa: E402
from experiments import apnea_to_r_peak_20261203 as AP     # noqa: E402

SESS = {"825C": "SUBJ01_ERRENIEGA_20261203_212004", "87A4": "SUBJ01_ERRENIEGA_20261203_212006",
        "744C": "SUBJ01_ERRENIEGA_20261203_212009", "8850": "SUBJ01_ERRENIEGA_20261203_212011",
        "7484": "SUBJ01_ERRENIEGA_20261203_212013", "73FC": "SUBJ01_ERRENIEGA_20261203_212015"}
FINGER = {"825C": "L index", "87A4": "L middle", "744C": "L ring", "8850": "R ring", "7484": "R middle", "73FC": "R index"}
T0 = 1796329200.0                 # 2026-12-03 21:20:00 +01:00
STEP_S, TAIL_S = 120.0, 90.0      # each step, and the part of it that is measured (its last 90 s)
# What each hand does in each step: 0 on the armrest, +1 up, -1 down.
STEPS = (("rest", 0, 0), ("L up / R down", +1, -1), ("rest", 0, 0), ("L down / R up", -1, +1), ("rest", 0, 0))
COLS = ("I_PD_LED1", "I_PD_LED2", "I_PD_ALED1", "I_PD_ALED2", "R", "PI", "R_METHOD2_REG_CORR", "SpO2", "ProbeState",
        "V_TIA_LED1", "V_TIA_LED2", "HR3")          # LED1 = IR, LED2 = red
R_MIN = 0.98
FS = AP.FS
OUT = AP.OUT4


def _parse(item):
    name, sess = item
    return name, AC.parse_session(sess, COLS)


def load():
    cache = os.path.join(OUT, "hand_height_25hz.npz")
    if not os.path.exists(cache):
        os.makedirs(OUT, exist_ok=True)
        with Pool(6) as pool:
            res = dict(pool.map(_parse, SESS.items()))
        np.savez(cache, **{f"{k}|{c}": v for k, d in res.items() for c, v in d.items()})
    return np.load(cache)


def spo2(r):
    return AP.CURVE_A - AP.CURVE_B * r


def tails(z, k):
    """Per step, over its last TAIL_S: medians of what is measured, and how much of it has r >= R_MIN."""
    t = z[f"{k}|t"] - T0
    ir = z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]
    red = z[f"{k}|I_PD_LED2"] - z[f"{k}|I_PD_ALED2"]
    R, PI, RC = z[f"{k}|R"], z[f"{k}|PI"], z[f"{k}|R_METHOD2_REG_CORR"]
    rows = []
    for n in range(len(STEPS)):
        m = (t >= (n + 1) * STEP_S - TAIL_S) & (t < (n + 1) * STEP_S)
        ok = m & (RC >= R_MIN) & (R > 0)
        rows.append(dict(
            R=np.median(R[ok]) if ok.sum() >= 10 * FS else np.nan, good=ok.sum() / max(1, m.sum()),
            PI=np.nanmedian(PI[m]), r=np.nanmedian(RC[m]), ir=np.median(ir[m]), red=np.median(red[m]),
            amb=np.median(np.abs(z[f"{k}|I_PD_ALED2"][m])) / np.median(red[m]) * 100,
            vtia=max(z[f"{k}|V_TIA_LED1"][m].max(), z[f"{k}|V_TIA_LED2"][m].max()),
            applied=(z[f"{k}|ProbeState"][m] == 2).mean(), hr=np.nanmedian(z[f"{k}|HR3"][m]),
            lib=np.nanmedian(z[f"{k}|SpO2"][m]), afe=AC.settings(z[f"{k}|afe"], T0, n * STEP_S / 60, (n + 1) * STEP_S / 60)))
    return rows


def effect(rows, n, key, rel=False):
    """A posture step against the mean of the two rests around it (difference, or ratio when rel)."""
    base = (rows[n - 1][key] + rows[n + 1][key]) / 2
    return rows[n][key] / base if rel else rows[n][key] - base


def figure(z, path):
    fig, axes = plt.subplots(4, 2, figsize=(14, 11), sharex=True)
    for col, (hand, probes) in enumerate((("LEFT hand", AP.LEFT), ("RIGHT hand", AP.RIGHT))):
        for k in probes:
            t = (z[f"{k}|t"] - T0) / 60
            R, RC = z[f"{k}|R"].copy(), z[f"{k}|R_METHOD2_REG_CORR"]
            R[(RC < R_MIN) | (R <= 0)] = np.nan
            ir = z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]
            red = z[f"{k}|I_PD_LED2"] - z[f"{k}|I_PD_ALED2"]
            base = (t >= 0.5) & (t < 2.0)
            axes[0, col].plot(t, spo2(R), lw=0.8, label=f"{k} {FINGER[k]}")
            axes[1, col].plot(t, z[f"{k}|PI"], lw=0.8)
            axes[2, col].plot(t, ir / np.median(ir[base]), lw=0.8)
            axes[3, col].plot(t, red / np.median(red[base]), lw=0.8)
        for row, name in enumerate(("SpO2 from R, r >= 0.98 [%]", "PI [%]", "IR light on the photodiode (1 = first rest)",
                                    "red light on the photodiode (1 = first rest)")):
            ax = axes[row, col]
            ax.set_ylabel(name, fontsize=8)
            ax.grid(alpha=0.3)
            lo, hi = np.nanpercentile(np.concatenate([ln.get_ydata() for ln in ax.lines]), [0.2, 99.8])
            ax.set_ylim(lo - 0.08 * (hi - lo), hi + 0.08 * (hi - lo))      # a spike at the start must not set the scale
            for n, (label, left, right) in enumerate(STEPS):
                pos = (left, right)[col]
                if pos:
                    ax.axvspan(n * 2, n * 2 + 2, color="tab:red" if pos > 0 else "tab:blue", alpha=0.10)
        axes[0, col].set_title(f"{hand}  (red band: hand up, blue band: hand down)")
        axes[0, col].legend(fontsize=8, loc="lower left")
        axes[3, col].set_xlabel("minutes from 21:20:00")
    axes[0, 0].set_xlim(0, 10)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    z = load()
    probes = AP.LEFT + AP.RIGHT
    T = {k: tails(z, k) for k in probes}
    print("1. EACH STEP, LAST 90 s (SpO2 from R with r >= 0.98; DC = light on the photodiode, ambient subtracted, "
          "relative to the first rest)")
    for k in probes:
        hand = 1 if k in AP.LEFT else 2
        print(f"  {k} {FINGER[k]}")
        for n, step in enumerate(STEPS):
            w = T[k][n]
            pos = {0: "armrest", 1: "UP", -1: "DOWN"}[step[hand]]
            print(f"    {n * 2}-{n * 2 + 2} min {pos:7s} | SpO2 {spo2(w['R']):6.2f} (R {w['R']:.3f}, r>=0.98 {w['good'] * 100:3.0f} % "
                  f"of the time) lib {w['lib']:5.1f} | PI {w['PI']:5.2f} r {w['r']:.3f} | DC IR {w['ir'] / T[k][0]['ir']:.2f} "
                  f"red {w['red'] / T[k][0]['red']:.2f} | ambient {w['amb']:.1f} % | V_TIA max {w['vtia']:.2f} V | applied "
                  f"{w['applied'] * 100:3.0f} % | HR {w['hr']:.0f} | {w['afe']}")
    print("\n2. EACH POSTURE AGAINST THE MEAN OF THE TWO RESTS AROUND IT")
    print("   'red/IR' = ln(DC red x) / ln(DC IR x): of the light that changed, the red relative to the infrared. 'null' = the")
    print("   middle rest against the mean of the first and the last, the same arithmetic with no posture in it.")
    print("   finger         |   UP: SpO2 pts   PI x    DC IR x  DC red x  red/IR |  DOWN: SpO2 pts   PI x    DC IR x  DC red x  red/IR | null pts")
    summary = {}
    for k in probes:
        hand = 1 if k in AP.LEFT else 2
        cells = {}
        for n in (1, 3):
            pos = STEPS[n][hand]
            d = AP.CURVE_B * -effect(T[k], n, "R")
            ir, red = effect(T[k], n, "ir", True), effect(T[k], n, "red", True)
            cells[pos] = (d, effect(T[k], n, "PI", True), ir, red, np.log(red) / np.log(ir))
        null = AP.CURVE_B * -(T[k][2]["R"] - (T[k][0]["R"] + T[k][4]["R"]) / 2)
        summary[k] = cells
        print(f"   {k} {FINGER[k]:8s} | " + " | ".join(
            f"     {cells[p][0]:+6.2f}      {cells[p][1]:5.2f}   {cells[p][2]:5.2f}    {cells[p][3]:5.2f}     {cells[p][4]:4.2f} "
            for p in (1, -1)) + f" |  {null:+5.2f}")
    for name, ks in (("LEFT hand", AP.LEFT), ("RIGHT hand", AP.RIGHT)):
        up = np.nanmean([summary[k][1][0] for k in ks])
        down = np.nanmean([summary[k][-1][0] for k in ks])
        print(f"   {name}: up {up:+.2f} points, down {down:+.2f} points")
    print("\n3. THE THREE RESTS (is the baseline steady?): SpO2 from R per finger")
    for k in probes:
        print(f"   {k} {FINGER[k]:8s} | " + "  ".join(f"{spo2(T[k][n]['R']):6.2f}" for n in (0, 2, 4)))
    path = os.path.join(OUT, "figs", "hand_height.png")
    figure(z, path)
    print(f"\nfigure: {path}")


if __name__ == "__main__":
    main()
