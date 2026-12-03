"""Does pressing the probe on the finger move the reading? Three fingers pressed together, by the clock (2026-12-03 22:00).

Why this exists
---------------
"Contact pressure of the probe" is the open candidate of section 2g of
docs/low_perfusion_estimator_and_delay_20261201.md for the excess of the cooled hand, and the hand-height test of
the same evening (section 2h) left it open. Moderate pressure squeezes venous blood out of the finger; if less
venous blood is what raises the reading, pressing a warm finger should raise it.

Protocol (Alex; left hand only, its three probes one on top of the other so that one push presses the three;
warm hand, calm breathing, no breath-holds; steps of 1 min by the clock from 22:00:00)
  min 1  no added pressure        min 2  medium pressure
  min 3  no added pressure (a few coughs, noise)
  min 4  high pressure            min 5  no added pressure
  min 6  low pressure             min 7  no added pressure
Pressure applied by hand: no force or pressure was measured, the three levels are the operator's.

How it is measured. No criterion was fixed for this protocol beforehand; the arithmetic is the one fixed for the
hand-height test, with the window shortened to the step: per finger, the median of the last 40 s of each pressed
minute (the first 20 s hold the change, the estimator's windows and the gain steps) minus the mean of the two
unpressed minutes around it, only with r >= 0.98; an effect is 1 point of SpO2 or more. SpO2 is read from R with
the library's curve (123.98 - 39.13 R), not from the SpO2 column, which stops at 100. Null = an unpressed minute
between two others (minutes 3 and 5) by the same arithmetic.

    python experiments/probe_pressure_20261203.py

Cache: captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261203/probe_pressure_25hz.npz (not versioned).
Figure: .../20261203/figs/probe_pressure.png (not versioned).

Result (2026-12-03; one adult, one session, one repetition, pressure not measured, provisional)
------
- Pressure moves the reading by 1 to 3 points, at once and for as long as it lasts: six of the eight valid cases
  are beyond 1 point and beyond the null (within 0.7): +1.7, +1.2, +1.1 and -2.3, -2.6, -2.8. Three times what
  the height of the hand did, and the size of the excess after the cold.
- The direction is not one (ring up at low and medium; middle down at medium and high; index up at medium, down
  at low) and it does not grow with the level.
- The light answers in order (infrared: low x1.4 to x2.5, medium x1.7 to x2.9, high x2.0 to x4.6); PI goes either
  way and at high pressure collapses in the index (0.4 %) and the ring (1.1 %), with r at 0.75-0.90.
- Not light from one probe into another: the ambient phase stays under 1 % of the level, pressed or not.
- After the ice the infrared light was only 10 to 15 % above its level before; every pressure here that moved the
  reading moved the light by 40 % or more.
- Report: section 2i.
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

SESS = {"825C": "SUBJ01_ERRENIEGA_20261203_220001", "87A4": "SUBJ01_ERRENIEGA_20261203_220003",
        "744C": "SUBJ01_ERRENIEGA_20261203_220005"}
FINGER = {"825C": "L index", "87A4": "L middle", "744C": "L ring"}
T0 = 1796331600.0                 # 2026-12-03 22:00:00 +01:00
STEP_S, TAIL_S = 60.0, 40.0       # each step, and the part of it that is measured (its last 40 s)
STEPS = ("none", "MEDIUM", "none (coughs)", "HIGH", "none", "LOW", "none")
PRESSED = {1: "medium", 3: "high", 5: "low"}       # step index -> level
SHADE = {1: 0.14, 3: 0.26, 5: 0.07}
COLS = ("I_PD_LED1", "I_PD_LED2", "I_PD_ALED1", "I_PD_ALED2", "R", "PI", "R_METHOD2_REG_CORR", "SpO2", "ProbeState",
        "V_TIA_LED1", "V_TIA_LED2", "HR3", "SPO2_HOLD_REASON")          # LED1 = IR, LED2 = red
R_MIN = 0.98
FS = AP.FS
OUT = AP.OUT4


def _parse(item):
    name, sess = item
    return name, AC.parse_session(sess, COLS)


def load():
    cache = os.path.join(OUT, "probe_pressure_25hz.npz")
    if not os.path.exists(cache):
        os.makedirs(OUT, exist_ok=True)
        with Pool(3) as pool:
            res = dict(pool.map(_parse, SESS.items()))
        np.savez(cache, **{f"{k}|{c}": v for k, d in res.items() for c, v in d.items()})
    return np.load(cache)


def spo2(r):
    return AP.CURVE_A - AP.CURVE_B * r


def tails(z, k, t0=T0):
    """Per step, over its last TAIL_S: medians of what is measured, and how much of it has r >= R_MIN."""
    t = z[f"{k}|t"] - t0
    ir = z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]
    red = z[f"{k}|I_PD_LED2"] - z[f"{k}|I_PD_ALED2"]
    R, PI, RC = z[f"{k}|R"], z[f"{k}|PI"], z[f"{k}|R_METHOD2_REG_CORR"]
    rows = []
    for n in range(len(STEPS)):
        m = (t >= (n + 1) * STEP_S - TAIL_S) & (t < (n + 1) * STEP_S)
        ok = m & (RC >= R_MIN) & (R > 0)
        rows.append(dict(
            R=np.median(R[ok]) if ok.sum() >= 5 * FS else np.nan, Rall=np.nanmedian(np.where(R[m] > 0, R[m], np.nan)),
            good=ok.sum() / max(1, m.sum()), PI=np.nanmedian(PI[m]), r=np.nanmedian(RC[m]),
            ir=np.median(ir[m]), red=np.median(red[m]),
            amb=np.median(np.abs(z[f"{k}|I_PD_ALED1"][m])) / np.median(ir[m]) * 100,
            amb_sd=np.std(z[f"{k}|I_PD_ALED1"][m]) / np.median(ir[m]) * 100,
            vtia=max(z[f"{k}|V_TIA_LED1"][m].max(), z[f"{k}|V_TIA_LED2"][m].max()),
            applied=(z[f"{k}|ProbeState"][m] == 2).mean(), hr=np.nanmedian(z[f"{k}|HR3"][m]),
            lib=np.nanmedian(z[f"{k}|SpO2"][m]), held=(z[f"{k}|SPO2_HOLD_REASON"][m] > 0).mean(),
            afe=AC.settings(z[f"{k}|afe"], t0, n * STEP_S / 60, (n + 1) * STEP_S / 60)))
    return rows


def against_rests(rows, n, key, rel=False):
    base = (rows[n - 1][key] + rows[n + 1][key]) / 2
    return rows[n][key] / base if rel else rows[n][key] - base


def figure(z, path):
    names = ("SpO2 from R, r >= 0.98 [%]", "r of the regression", "PI [%]", "IR light on the photodiode (1 = minute 1)",
             "red light on the photodiode (1 = minute 1)")
    fig, axes = plt.subplots(len(names), 1, figsize=(12, 13), sharex=True)
    for k in SESS:
        t = (z[f"{k}|t"] - T0) / 60
        R, RC = z[f"{k}|R"].copy(), z[f"{k}|R_METHOD2_REG_CORR"]
        R[(RC < R_MIN) | (R <= 0)] = np.nan
        ir = z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]
        red = z[f"{k}|I_PD_LED2"] - z[f"{k}|I_PD_ALED2"]
        base = (t >= 1 / 3) & (t < 1.0)
        for ax, y in zip(axes, (spo2(R), RC, z[f"{k}|PI"], ir / np.median(ir[base]), red / np.median(red[base]))):
            ax.plot(t, y, lw=0.8, label=f"{k} {FINGER[k]}")
    for ax, name in zip(axes, names):
        ax.set_ylabel(name, fontsize=8)
        ax.grid(alpha=0.3)
        lo, hi = np.nanpercentile(np.concatenate([ln.get_ydata() for ln in ax.lines]), [0.5, 99.5])
        ax.set_ylim(lo - 0.08 * (hi - lo), hi + 0.08 * (hi - lo))
        for n, level in PRESSED.items():
            ax.axvspan(n, n + 1, color="tab:red", alpha=SHADE[n])
    axes[0].set_title("Left hand, three probes pressed together (red bands: low at 5-6, medium at 1-2, high at 3-4 min)")
    axes[0].legend(fontsize=8, loc="lower left")
    axes[-1].set_xlabel("minutes from 22:00:00")
    axes[0].set_xlim(0, 7.1)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    z = load()
    T = {k: tails(z, k) for k in SESS}
    print("1. EACH MINUTE, LAST 40 s (SpO2 from R with r >= 0.98; 'any r' = the same with no gate; DC = light on the "
          "photodiode, ambient subtracted, relative to minute 1; ambient = infrared channel's ambient phase, % of its DC)")
    for k in SESS:
        print(f"  {k} {FINGER[k]}")
        for n, step in enumerate(STEPS):
            w = T[k][n]
            print(f"    min {n + 1} {step:14s} | SpO2 {spo2(w['R']):6.2f} (r>=0.98 {w['good'] * 100:3.0f} % of the time; any r "
                  f"{spo2(w['Rall']):6.2f}) lib {w['lib']:5.1f} held {w['held'] * 100:3.0f} % | PI {w['PI']:5.2f} r {w['r']:.3f} | "
                  f"DC IR {w['ir'] / T[k][0]['ir']:.2f} red {w['red'] / T[k][0]['red']:.2f} | ambient {w['amb']:.2f} % sd {w['amb_sd']:.3f} % | V_TIA max {w['vtia']:.2f} V | "
                  f"applied {w['applied'] * 100:3.0f} % | HR {w['hr']:.0f} | {w['afe']}")
    print("\n2. EACH PRESSED MINUTE AGAINST THE MEAN OF THE TWO UNPRESSED MINUTES AROUND IT (SpO2 in points; the rest as ratios)")
    print("   'red/IR' = ln(red x) / ln(IR x): of the light that changed, the red relative to the infrared. 'null' = an unpressed")
    print("   minute against the mean of the unpressed minutes before and after it.")
    print("   finger        | " + " | ".join(f"{lv.upper():6s}: SpO2   any r   PI x   IR x   red x  red/IR" for lv in ("low", "medium", "high"))
          + " | null min 3, min 5")
    for k in SESS:
        cells = []
        for n in (5, 1, 3):
            ir, red = against_rests(T[k], n, "ir", True), against_rests(T[k], n, "red", True)
            cells.append(f"       {-AP.CURVE_B * against_rests(T[k], n, 'R'):+6.2f}  {-AP.CURVE_B * against_rests(T[k], n, 'Rall'):+6.2f}  "
                         f"{against_rests(T[k], n, 'PI', True):5.2f}  {ir:5.2f}  {red:5.2f}   {np.log(red) / np.log(ir):4.2f} ")
        null = [-AP.CURVE_B * (T[k][n]["R"] - (T[k][n - 2]["R"] + T[k][n + 2]["R"]) / 2) for n in (2, 4)]
        print(f"   {k} {FINGER[k]:8s}| " + " | ".join(cells) + f" | {null[0]:+5.2f}, {null[1]:+5.2f}")
    path = os.path.join(OUT, "figs", "probe_pressure.png")
    figure(z, path)
    print(f"\nfigure: {path}")


if __name__ == "__main__":
    main()
