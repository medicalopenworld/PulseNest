"""Pressing the probe again, with one finger left alone as the reference (2026-12-03 22:33).

Why this exists
---------------
The pressure test of 22:00 (experiments/probe_pressure_20261203.py, section 2i of
docs/low_perfusion_estimator_and_delay_20261201.md) pressed the three fingers of the hand at once: the reading
moved 1 to 3 points, in no single direction, and the slow waves of the hand (half a point to a point) were in the
numbers. Alex's proposal: press two fingers and leave the third alone, so that what the hand does by itself can
be subtracted.

Protocol as run (left hand; the probes of the middle and ring fingers one on top of the other and pressed
together by hand, the index finger free and still; warm hand, calm breathing; steps of 1 min by the clock from
22:33:00). The programme is the seven steps of 22:00, not the nine-minute one with repeated levels that was
proposed, and it is read from the light, since no note was typed:
  min 1  no added pressure        min 2  medium pressure
  min 3  no added pressure        min 4  high pressure
  min 5  no added pressure        min 6  low pressure
  min 7  no added pressure
No force was measured; the order of the two fingers in the stack was not recorded.

Criterion, fixed before measuring (conversation_log.md, 2026-12-03): D = SpO2 of the pressed finger minus SpO2 of
the index, sample by sample, only where r >= 0.98 in both; the median of D over the last 40 s of each pressed
minute minus the mean of that median in the two unpressed minutes around it. An effect is 1 point or more. The
direction is reproducible if the two repetitions of a level in a finger have the same sign and both pass 1 point.
The index is a valid reference only if its own reading changes by less than 0.7 points between pressed and
unpressed minutes. SpO2 is read from R with the library's curve (123.98 - 39.13 R), not from the SpO2 column,
which stops at 100.

    python experiments/probe_pressure_ref_finger_20261203.py

Cache: captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261203/probe_pressure_ref_25hz.npz (not versioned).
Figure: .../20261203/figs/probe_pressure_ref.png (not versioned).

Result (2026-12-03; one adult, one session, each level once, pressure not measured, provisional)
------
- Medium and high closed the pulse in both pressed fingers (PI 0.25 to 0.31 %, r 0.57 to 0.76; the library held
  the reading): no valid R, nothing to say about the reading. The pressure was well above that of 22:00 at the
  same word (infrared light x3.6 and x4.8 at "medium" here, x1.7 to x2.9 then).
- Low: under 1 point either way. Middle -0.91 by itself, -0.25 against the index; ring +0.09 and +0.65. The +1.1
  of the ring at low of 22:00 does not repeat. The light was not steady through the minute (x1.5-1.8, x1.4-1.7, x1.85).
- The free finger is not a reference: in the unpressed minutes its reading correlates with the other two at
  +0.05 to +0.80 (four of eight under +0.3) and the spread of the difference is larger than that of the pressed
  finger by itself in seven of eight. By the letter the index passes (own change -0.62, +0.21, +0.25; limit 0.7).
- The reproducibility test (same sign twice) cannot be applied: each level was done once.
- On release R with r >= 0.98 reads 4 to 21 points low for 2 to 10 s (light falling back, PI 12-29 %);
  the library published 2 points or more below the level before for 1.0 s at most (ring, down to 87.5).
- Report: section 2j.
"""
import os
import sys
from multiprocessing import Pool

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from experiments import apnea_to_r_peak_20261203 as AP     # noqa: E402
from experiments import probe_pressure_20261203 as PP      # noqa: E402

SESS = {"825C": "SUBJ01_ERRENIEGA_20261203_223301", "87A4": "SUBJ01_ERRENIEGA_20261203_223303",
        "744C": "SUBJ01_ERRENIEGA_20261203_223305"}
REF, PRESSED_FINGERS = "825C", ("87A4", "744C")    # the index is left alone; the middle and the ring are pressed
T0 = 1796333580.0                 # 2026-12-03 22:33:00 +01:00
STEPS = ("none", "MEDIUM", "none", "HIGH", "none", "LOW", "none")
PRESSED = {5: "low", 1: "medium", 3: "high"}       # step index -> level
SHADE = {1: 0.14, 3: 0.26, 5: 0.07}
STEP_S, TAIL_S, R_MIN, FS = PP.STEP_S, PP.TAIL_S, PP.R_MIN, PP.FS
REF_LIMIT = 0.7                   # points: beyond it the index is not a reference


def load():
    cache = os.path.join(PP.OUT, "probe_pressure_ref_25hz.npz")
    if not os.path.exists(cache):
        os.makedirs(PP.OUT, exist_ok=True)
        with Pool(3) as pool:
            res = dict(pool.map(PP._parse, SESS.items()))
        np.savez(cache, **{f"{k}|{c}": v for k, d in res.items() for c, v in d.items()})
    return np.load(cache)


def on_grid(z):
    """SpO2 from R of each finger on one 25 Hz time base (seconds from T0); NaN where r < R_MIN."""
    grid = np.arange(0.0, len(STEPS) * STEP_S, 1.0 / FS)
    out = {}
    for k in SESS:
        t = z[f"{k}|t"] - T0
        R, RC = z[f"{k}|R"], z[f"{k}|R_METHOD2_REG_CORR"]
        i = np.clip(np.searchsorted(t, grid), 0, len(t) - 1)
        s = PP.spo2(R[i])
        s[(RC[i] < R_MIN) | (R[i] <= 0) | (grid < t[0]) | (grid > t[-1])] = np.nan
        out[k] = s
    return grid, out


def diff_tails(grid, s, k):
    """Per step: the median of (finger k minus the reference) over the step's last TAIL_S, and how much of it is valid."""
    d = s[k] - s[REF]
    rows = []
    for n in range(len(STEPS)):
        m = (grid >= (n + 1) * STEP_S - TAIL_S) & (grid < (n + 1) * STEP_S)
        ok = m & np.isfinite(d)
        rows.append(dict(D=np.median(d[ok]) if ok.sum() >= 5 * FS else np.nan, good=ok.sum() / m.sum()))
    return rows


def figure(z, grid, s, path):
    names = ("SpO2 from R, r >= 0.98 [%]", "pressed finger minus the index [points]", "r of the regression", "PI [%]",
             "IR light on the photodiode (1 = minute 1)")
    fig, axes = plt.subplots(len(names), 1, figsize=(12, 13), sharex=True)
    for j, k in enumerate(SESS):
        c = f"C{j}"
        t = (z[f"{k}|t"] - T0) / 60
        ir = z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]
        base = (t >= 1 / 3) & (t < 1.0)
        label = f"{k} {PP.FINGER[k]}" + (" (free)" if k == REF else " (pressed)")
        axes[0].plot(grid / 60, s[k], lw=0.8, color=c, label=label)
        if k != REF:
            axes[1].plot(grid / 60, s[k] - s[REF], lw=0.8, color=c)
        axes[2].plot(t, z[f"{k}|R_METHOD2_REG_CORR"], lw=0.8, color=c)
        axes[3].plot(t, z[f"{k}|PI"], lw=0.8, color=c)
        axes[4].plot(t, ir / np.median(ir[base]), lw=0.8, color=c)
    for ax, name in zip(axes, names):
        ax.set_ylabel(name, fontsize=8)
        ax.grid(alpha=0.3)
        lo, hi = np.nanpercentile(np.concatenate([ln.get_ydata() for ln in ax.lines]), [0.5, 99.5])
        ax.set_ylim(lo - 0.08 * (hi - lo), hi + 0.08 * (hi - lo))
        for n in PRESSED:
            ax.axvspan(n, n + 1, color="tab:red", alpha=SHADE[n])
    axes[0].set_title("Left hand: middle and ring pressed together, index free (red bands: medium at 1-2, high at 3-4, low at 5-6 min)")
    axes[0].legend(fontsize=8, loc="lower left")
    axes[-1].set_xlabel("minutes from 22:33:00")
    axes[0].set_xlim(0, 7.1)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    z = load()
    T = {k: PP.tails(z, k, T0) for k in SESS}
    grid, s = on_grid(z)
    print("1. EACH MINUTE, LAST 40 s (SpO2 from R with r >= 0.98; 'lib' = the library's SpO2 column and how long it was held;")
    print("   DC = light on the photodiode, ambient subtracted, relative to minute 1)")
    for k in SESS:
        print(f"  {k} {PP.FINGER[k]}" + ("  (free: the reference)" if k == REF else "  (pressed)"))
        for n, step in enumerate(STEPS):
            w = T[k][n]
            print(f"    min {n + 1} {step:7s}| SpO2 {PP.spo2(w['R']):6.2f} (r>=0.98 {w['good'] * 100:3.0f} % of the time) lib {w['lib']:5.1f} "
                  f"held {w['held'] * 100:3.0f} % | PI {w['PI']:5.2f} r {w['r']:.3f} | DC IR {w['ir'] / T[k][0]['ir']:.2f} red "
                  f"{w['red'] / T[k][0]['red']:.2f} | ambient {w['amb']:.2f} % | V_TIA max {w['vtia']:.2f} V | HR {w['hr']:.0f} | {w['afe']}")
    print("\n2. EACH PRESSED MINUTE AGAINST THE MEAN OF THE TWO UNPRESSED MINUTES AROUND IT")
    print("   'own' = the finger by itself (the arithmetic of 22:00); 'vs index' = the criterion: finger minus index, both r >= 0.98")
    print("   finger        | level  | own SpO2 | vs index (valid) | PI x   IR x   red x")
    for k in PRESSED_FINGERS:
        D = diff_tails(grid, s, k)
        for n, level in PRESSED.items():
            vs = D[n]["D"] - (D[n - 1]["D"] + D[n + 1]["D"]) / 2
            print(f"   {k} {PP.FINGER[k]:8s}| {level:6s} |  {-AP.CURVE_B * PP.against_rests(T[k], n, 'R'):+6.2f}  |  {vs:+6.2f}  ({D[n]['good'] * 100:3.0f} %)  | "
                  f"{PP.against_rests(T[k], n, 'PI', True):5.2f}  {PP.against_rests(T[k], n, 'ir', True):5.2f}  "
                  f"{PP.against_rests(T[k], n, 'red', True):5.2f}")
        print(f"   {'':14s}| finger minus index per minute: " + "  ".join(f"{d['D']:+5.2f}" for d in D))
    print(f"\n3. IS THE INDEX A REFERENCE? Its own reading, pressed minute against the two around it (limit {REF_LIMIT} points),")
    print("   and the null: an unpressed minute against the unpressed minutes before and after it")
    own = {level: -AP.CURVE_B * PP.against_rests(T[REF], n, "R") for n, level in PRESSED.items()}
    print("   " + "   ".join(f"{level} {v:+5.2f} (PI x{PP.against_rests(T[REF], n, 'PI', True):.2f}, IR x{PP.against_rests(T[REF], n, 'ir', True):.2f})"
                             for (n, level), v in zip(PRESSED.items(), own.values())))
    for k in SESS:
        null = [-AP.CURVE_B * (T[k][n]["R"] - (T[k][n - 2]["R"] + T[k][n + 2]["R"]) / 2) for n in (2, 4)]
        print(f"   null {k} {PP.FINGER[k]:8s}: min 3 {null[0]:+5.2f}, min 5 {null[1]:+5.2f}")
    path = os.path.join(PP.OUT, "figs", "probe_pressure_ref.png")
    figure(z, grid, s, path)
    print(f"\nfigure: {path}")


if __name__ == "__main__":
    main()
