"""Two-hand perfusion test of 2026-11-30 (SUBJ01): one hand cold, the other warm, two probes per hand.

Why this exists
---------------
docs/apnea_low_perfusion_20261130.md found R lower at low perfusion, against references that were themselves at
low perfusion. Alex proposed comparing his two hands at once, one cold (Raynaud, provoked) and one warm: same
arterial blood at the same moment, no reference needed. Layout (Alex): left middle PPG-001 / 825C, left ring
PPG-002 / 87A4, right ring PPG-003 / 744C, right middle PPG-004 / 8850; right hand cold. fw 0.34 / lib 0.124b,
HGAC on (no RF move during the session). 10 min, 17:15-17:25. No notes typed; no reference oximeter.

Criterion, fixed before the session (shown to Alex):
  - base = instants where both hands have a similar PI; comparison = right PI <= 1 % and left PI >= 2.5 %;
  - "effect" if each right probe against the mean of the left two moves more than 0.5 point of SpO2 from base
    to comparison; "estimator" if correcting R by r removes more than half of it;
  - not evaluable without at least one minute of each.
Added on seeing the data: Alex also made breath-holds (four dips), so the lag and the damping of the dips in the
cold hand are measured, and the base R is taken on the warm hand's plateaus.

    python experiments/two_hand_perfusion_20261130.py

Result (2026-11-30)
------
- NOT EVALUABLE by the criterion: the right hand stayed cold the whole session (PI 0.5-1.7 %), the left warm
  (2-7 %); there is no base with similar PI, so the offset between probes and fingers cannot be removed.
- On the warm hand's plateaus the cold probes read R 0.508 / 0.529 against 0.573 / 0.571, i.e. 1.7 to 2.5 points
  higher on the shipped line. Dividing by r removes 0.02 (744C, r 0.961) and 0.01 (8850, r 0.987): the attenuation
  of the regression explains a third and a sixth of it here. 19 s of plateau only.
- The dips reach the cold hand 31 s later (cross-correlation 0.89) and damped to 73 % of their depth in R: lowest
  SpO2 91 % on the warm hand, 94-95 % on the cold one. Physiology of the site (slow transit, mixing), not the
  estimator: the same library runs on the four boards.
- Report: docs/two_hand_perfusion_20261130.md.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                 # noqa: E402

SESSIONS = {"L-middle 825C": "SUBJ01_ERRENIEGA_20261130_171503", "L-ring 87A4": "SUBJ01_ERRENIEGA_20261130_171504",
            "R-ring 744C": "SUBJ01_ERRENIEGA_20261130_171505", "R-middle 8850": "SUBJ01_ERRENIEGA_20261130_171506"}
WARM, COLD = ("L-middle 825C", "L-ring 87A4"), ("R-ring 744C", "R-middle 8850")
CURVE_A, CURVE_B = 123.98, 39.13
MAX_LAG_S, PLATEAU_S, PLATEAU_SPAN, PLATEAU_MAX_R = 60, 60, 0.04, 0.61


def main():
    root = os.path.join(B.SESSIONS_DIR, "SUBJ01")
    per = {}
    for k, s in SESSIONS.items():
        b, _ = B.parse_board_session(os.path.join(root, s))
        per[k] = (b["t"] / 1e6, b)
    g = np.arange(max(p[0][0] for p in per.values()) + 15, min(p[0][-1] for p in per.values()), 1.0)

    def series(k, key):
        t, b = per[k]
        v = b[key]
        out = np.full(len(g), np.nan)
        for i, (a, z) in enumerate(zip(np.searchsorted(t, g - 0.5), np.searchsorted(t, g + 0.5))):
            x = v[a:z]
            x = x[np.isfinite(x)]
            if len(x) > 50:
                out[i] = np.median(x)
        return out

    R = {k: series(k, "r") for k in SESSIONS}
    C = {k: series(k, "r_method2_reg_corr") for k in SESSIONS}
    P = {k: series(k, "pi") for k in SESSIONS}
    print("median PI %: " + ", ".join(f"{k} {np.nanmedian(P[k]):.2f}" for k in SESSIONS))
    print("median r:    " + ", ".join(f"{k} {np.nanmedian(C[k]):.4f}" for k in SESSIONS))
    both_similar = sum(1 for i in range(len(g)) if all(np.isfinite(P[k][i]) for k in SESSIONS)
                       and min(P[k][i] for k in COLD) >= 2.5)
    cold_vs_warm = sum(1 for i in range(len(g)) if all(np.isfinite(P[k][i]) for k in SESSIONS)
                       and max(P[k][i] for k in COLD) <= 1.0 and min(P[k][i] for k in WARM) >= 2.5)
    print(f"CRITERION: seconds with the cold hand at PI >= 2.5 % (base): {both_similar}; seconds right <= 1 % and "
          f"left >= 2.5 %: {cold_vs_warm} -> " + ("evaluable" if both_similar >= 60 and cold_vs_warm >= 60
                                                  else "NOT EVALUABLE"))

    warm = np.nanmean([R[k] for k in WARM], axis=0)
    cold = np.nanmean([R[k] for k in COLD], axis=0)
    best = (0, -1.0)
    for lag in range(MAX_LAG_S + 1):
        a, b = warm[:len(warm) - lag], cold[lag:]
        m = np.isfinite(a) & np.isfinite(b)
        c = float(np.corrcoef(a[m], b[m])[0, 1])
        if c > best[1]:
            best = (lag, c)
    lag = best[0]
    a, b = warm[:len(warm) - lag], cold[lag:]
    m = np.isfinite(a) & np.isfinite(b)
    k, c0 = np.polyfit(a[m], b[m], 1)
    print(f"\nDIPS: the cold hand lags the warm one by {lag} s (correlation {best[1]:.2f}); aligned, cold R = "
          f"{c0:.3f} + {k:.3f} x warm R: dips damped to {100 * k:.0f} %")
    for name in SESSIONS:
        sm = np.convolve(np.nan_to_num(R[name], nan=np.nanmedian(R[name])), np.ones(10) / 10, "same")
        print(f"  {name}: highest R (10 s mean) {sm.max():.3f} -> lowest SpO2 on the shipped line "
              f"{CURVE_A - CURVE_B * sm.max():.1f} %")

    plat = np.zeros(len(g), bool)
    for i in range(PLATEAU_S + lag, len(g)):
        w = warm[i - PLATEAU_S - lag:i + 1]
        if np.all(np.isfinite(w)) and w.max() - w.min() < PLATEAU_SPAN and w.max() < PLATEAU_MAX_R:
            plat[i] = True
    print(f"\nBASE R: instants with the warm hand on its plateau for >= {PLATEAU_S + lag} s: {int(plat.sum())}")
    for name in SESSIONS:
        x, c, p = R[name][plat], C[name][plat], P[name][plat]
        print(f"  {name}: R {np.nanmedian(x):.3f}  r {np.nanmedian(c):.4f}  R/r {np.nanmedian(x / c):.3f}  PI "
              f"{np.nanmedian(p):.2f}  SpO2 on the shipped line {CURVE_A - CURVE_B * np.nanmedian(x):.1f} (not clamped)")


if __name__ == "__main__":
    main()
