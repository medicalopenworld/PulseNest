"""Is the shipped R curve wrong for being a straight line at the top of the range? Six still neonates
(2026-11-29).

Why this exists
---------------
The MS100 "R Value" tables read on 2026-11-28 (docs/spo2_r_curves.md, last section) all bend: R falls 30-50 %
faster per point of SpO2 between 95 and 100 % than between 85 and 90 %. The shipped curve
R-CURVE-STS0163-HOSPNAV-20261004 is a line (123.98 - 39.13 R). Two questions, with data that already exist:

  A. Are the VideoNest OCR readings of confidence 0.5 worse than the others? (The shipped line was fitted on
     SUBJ08+SUBJ09 with every reading; refitted with confidence >= 0.9 its slope is 34.9 instead of 39.1.)
  B. Do the neonatal data bend above 95 % as the simulator tables do?

The criteria were fixed and shown to Alex before any number was looked at (2026-11-28):

  A. Each confidence-0.5 reading is compared with the nearest reading of confidence >= 0.9 within 3 s. All
     readings are usable if >= 98 % agree within +-1 point and <= 1 % differ by more than 2.
  B. "It bends" if (1) R changes at least 15 % more per point of SpO2 in 95-99 % than in 88-94 %, (2) that
     holds leaving each baby out in turn (6 of 6), and (3) at least 4 of the 5 babies with levels on both
     sides show it on their own. Reference level 100 % is left out (the monitor saturates) and SUBJ10 (motion)
     and the adult are reported apart.

What it does
------------
Nothing is recomputed from the raw captures: the windows are those of experiments/r_harmonic_ab_20261128.py
(R-METHOD-2 "REG", pulse gate "G1 HR3 valid", published, stationary; reference confidence >= 0.9, 8 s window
ending at the reading). Per baby and integer reference level with >= 10 windows: the median R (the convention
of tools/spo2_bias_analysis.binfit). Per band, one slope dR/dSpO2 common to the babies and one offset per
baby (weighted least squares, weight = windows of the level).

Added to what was proposed, none of it part of the criterion: an interval for the ratio by resampling whole
episodes (runs of windows at one reference level) within each baby; the error of the shipped line per level
with the babies' offsets removed; and a sensitivity check that adds the bend of the simulator's Nellcor table
to the real windows. The positive control on the simulator sweep of 2026-10-19 cannot use the two bands (its
plateaus are 4 points apart: one level in 95-99), so it compares 92-96 with 84-92.

    python experiments/r_curve_shape_20261129.py [--sessions DIR] [--out DIR]

Outputs in --out (default captures/sessions/R_CURVE_SHAPE_20261129/, not versioned): level_medians.csv,
ocr_confidence.csv; tables on stdout. Report: docs/r_curve_shape_20261129.md.

Result (2026-11-29)
------
- B, NOT SHOWN, the line stays: dR per point -0.0303 in 88-94 % and -0.0286 in 95-99 %, ratio 0.95 (criterion
  >= 1.15); leave-one-out 0 of 6; steeper at the top on their own 2 of 5. Episodes resampled: 0.78 to 1.08.
  The Nellcor table sampled like the data gives 1.28, its bend added to the real windows 1.23: the test could
  see it. Simulator sweep: 1.27.
- The shipped line's error (not clamped) is flat within +-0.4 point from 92 to 100 % once each baby's offset is
  removed; about 1 point lower at 88-91 % (one to three babies). One slope with one offset per baby: 36.0 points
  per unit R, against the shipped 39.13.
- Pooled fits swing between 33 and 47 with level 100 in or out and with the mix of babies; that, not the OCR
  readings, moved the slope from 39.1 to 34.9.
- A, the confidence filter stays: 94.1 % within 1 point and 1.45 % beyond 2 (needed 98 % and 1 %). High-confidence
  readings among themselves: 96.5 % and 0.88 %, so the threshold was out of reach. No bias (+0.005).
- Adult SUBJ01, apart: the babies' slope in 95-99 % (-0.0280 against -0.0286) and 3.8-4.1 points above them at
  every level: an offset, not a shape.
- Nothing changes in the library.
"""
import argparse
import csv
import glob
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                 # noqa: E402

STILL = ("SUBJ08", "SUBJ09", "SUBJ11", "SUBJ12", "SUBJ13", "SUBJ14")
MOTION_SUBJECT = "SUBJ10"
ADULT = "SUBJ01"
GATE, ESTIMATOR = "G1 HR3 valid", "REG"
LOW, TOP = (88, 94), (95, 99)          # reference bands, inclusive
SATURATED_LEVEL = 100                  # reported apart
MIN_WINDOWS = 10                       # a level needs this many windows (binfit convention)
RATIO_MIN, LOO_MIN, OWN_MIN = 1.15, 6, 4
CURVE_A, CURVE_B = 123.98, -39.13      # R-CURVE-STS0163-HOSPNAV-20261004
# confidence of the OCR readings (part A)
CONF_HIGH, PAIR_MAX_S, AGREE_PT, FAR_PT, AGREE_MIN, FAR_MAX = 0.9, 3.0, 1.0, 2.0, 0.98, 0.01
# MS100 "R Value", Nellcor table, read 2026-11-28; the library's R is 1.045 x the screen's (sweep of 2026-10-19)
TABLE_LEVELS, TABLE_R, LIB_OVER_SCREEN = (85.0, 90.0, 95.0, 100.0), (0.90, 0.78, 0.64, 0.46), 1.045
EPISODE_GAP_S, N_BOOT, SEED = 10.0, 2000, 20261129


# ----------------------------------------------------------------------------- part A

def ocr_confidence(sessions_dir, subject):
    """Low-confidence readings against their nearest high-confidence neighbour, and the same statistic for
    high-confidence readings against their nearest other high-confidence neighbour (what 'agreement' is worth
    when the saturation itself moves)."""
    d_low, d_ctl, lag_low, lag_ctl, n_low, n_high = [], [], [], [], 0, 0
    for sd in sorted(glob.glob(os.path.join(sessions_dir, subject, f"{subject}_*_20*"))):
        t, s, c = B.parse_reference(sd)
        if not len(t):
            continue
        order = np.argsort(t)
        t, s, c = t[order] / 1e6, s[order], c[order]
        hi = c >= CONF_HIGH
        n_low += int((~hi).sum())
        n_high += int(hi.sum())
        th, sh = t[hi], s[hi]
        if len(th) < 2:
            continue
        for ti, si in zip(t[~hi], s[~hi]):
            k = np.searchsorted(th, ti)
            cand = [j for j in (k - 1, k) if 0 <= j < len(th)]
            j = min(cand, key=lambda q: abs(th[q] - ti))
            if abs(th[j] - ti) <= PAIR_MAX_S:
                d_low.append(si - sh[j])
                lag_low.append(abs(th[j] - ti))
        for i in range(len(th)):
            cand = [j for j in (i - 1, i + 1) if 0 <= j < len(th)]
            j = min(cand, key=lambda q: abs(th[q] - th[i]))
            if abs(th[j] - th[i]) <= PAIR_MAX_S:
                d_ctl.append(sh[i] - sh[j])
                lag_ctl.append(abs(th[j] - th[i]))
    return {"n_low": n_low, "n_high": n_high, "d_low": np.array(d_low), "d_ctl": np.array(d_ctl),
            "lag_low": np.array(lag_low), "lag_ctl": np.array(lag_ctl)}


def agreement(d):
    if not len(d):
        return math.nan, math.nan, math.nan, math.nan
    a = np.abs(d)
    return float((a <= AGREE_PT).mean()), float((a > FAR_PT).mean()), float((a == 0).mean()), float(d.mean())


# ----------------------------------------------------------------------------- part B

def load_windows(path, subjects):
    """subject -> dict of arrays (session, t, ref, r, bias) of the criterion's windows. `bias` is the error of
    the shipped line NOT clamped at 100 (the table's own column is clamped, which hides the slope at the top)."""
    rows = {s: [] for s in subjects}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if (r["subject"] in rows and r["gate"] == GATE and r["estimator"] == ESTIMATOR
                    and r["published"] == "1" and r["stationary"] == "1" and r["r_med"] not in ("", "nan")):
                rows[r["subject"]].append((r["session"], int(r["t_epoch_us"]), round(float(r["ref"])),
                                           float(r["r_med"]),
                                           CURVE_A + CURVE_B * float(r["r_med"]) - float(r["ref"])))
    out = {}
    for s, v in rows.items():
        v.sort()
        out[s] = {"session": np.array([x[0] for x in v]), "t": np.array([x[1] for x in v], float) / 1e6,
                  "ref": np.array([x[2] for x in v], int), "r": np.array([x[3] for x in v]),
                  "bias": np.array([x[4] for x in v])}
    return out


def level_medians(ref, val):
    """level -> (median, windows) for the levels with enough windows."""
    return {int(k): (float(np.median(val[ref == k])), int((ref == k).sum()))
            for k in np.unique(ref) if (ref == k).sum() >= MIN_WINDOWS}


def band_slope(medians, band, subjects):
    """One dR/dSpO2 for the band with one offset per baby (weighted LS on the level medians, weight =
    windows). A baby needs two levels in the band to count. Returns slope, babies that counted."""
    num = den = 0.0
    used = []
    for s in subjects:
        lv = [k for k in medians.get(s, {}) if band[0] <= k <= band[1]]
        if len(lv) < 2:
            continue
        x = np.array(lv, float)
        y = np.array([medians[s][k][0] for k in lv])
        w = np.array([medians[s][k][1] for k in lv], float)
        xm, ym = np.average(x, weights=w), np.average(y, weights=w)
        num += float((w * (x - xm) * (y - ym)).sum())
        den += float((w * (x - xm) ** 2).sum())
        used.append(s)
    return (num / den if den > 0 else math.nan), used


def ratio(medians, subjects):
    lo, _ = band_slope(medians, LOW, subjects)
    hi, _ = band_slope(medians, TOP, subjects)
    return hi / lo if lo and np.isfinite(lo) and np.isfinite(hi) else math.nan


def episodes(w):
    """Index arrays of the runs of windows at one reference level (same session, gaps <= EPISODE_GAP_S)."""
    if not len(w["t"]):
        return []
    cut = np.flatnonzero((w["session"][1:] != w["session"][:-1]) | (w["ref"][1:] != w["ref"][:-1])
                         | (np.diff(w["t"]) > EPISODE_GAP_S)) + 1
    return np.split(np.arange(len(w["t"])), cut)


def bootstrap_ratio(windows, subjects, rng):
    eps = {s: episodes(windows[s]) for s in subjects}
    out = []
    for _ in range(N_BOOT):
        med = {}
        for s in subjects:
            pick = rng.integers(0, len(eps[s]), len(eps[s]))
            idx = np.concatenate([eps[s][i] for i in pick])
            med[s] = level_medians(windows[s]["ref"][idx], windows[s]["r"][idx])
        out.append(ratio(med, subjects))
    out = np.array(out)
    return out[np.isfinite(out)]


def level_profile(windows, subjects, lo, hi):
    """Error of the shipped line per reference level with one offset per baby removed: bias = c_baby + d_level
    (weighted LS on the level medians of the bias), returned as d_level + the window-weighted mean of the
    offsets, i.e. what the average baby reads at that level. level -> (value, babies, windows)."""
    cells = []
    for s in subjects:
        for k, (m, n) in level_medians(windows[s]["ref"], windows[s]["bias"]).items():
            if lo <= k <= hi:
                cells.append((s, k, m, n))
    subs = sorted({c[0] for c in cells})
    levels = sorted({c[1] for c in cells})
    A = np.zeros((len(cells), len(subs) + len(levels) - 1))
    y = np.zeros(len(cells))
    w = np.zeros(len(cells))
    for i, (s, k, m, n) in enumerate(cells):
        A[i, subs.index(s)] = 1.0
        if levels.index(k) > 0:
            A[i, len(subs) + levels.index(k) - 1] = 1.0
        y[i], w[i] = m, n
    sw = np.sqrt(w)
    sol, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
    c = sol[:len(subs)]
    d = np.concatenate([[0.0], sol[len(subs):]])
    n_sub = np.array([sum(x[3] for x in cells if x[0] == s) for s in subs], float)
    base = float(np.average(c, weights=n_sub))
    return {k: (base + d[i], sum(1 for x in cells if x[1] == k), sum(x[3] for x in cells if x[1] == k))
            for i, k in enumerate(levels)}


def table_r(level):
    """The library's R the MS100 Nellcor table would give at a level (cubic through its four points)."""
    return LIB_OVER_SCREEN * np.polyval(np.polyfit(TABLE_LEVELS, TABLE_R, 3), level)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessions", default=B.SESSIONS_DIR)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    out_dir = args.out or os.path.join(args.sessions, "R_CURVE_SHAPE_20261129")
    os.makedirs(out_dir, exist_ok=True)

    # ------------------------------------------------------------------ part A
    print("PART A - OCR readings of confidence < 0.9 against the nearest reading of confidence >= 0.9 "
          f"within {PAIR_MAX_S:.0f} s")
    print("  (control = each high-confidence reading against its nearest other high-confidence reading)")
    rows_a, all_low, all_ctl = [], [], []
    for s in STILL + (MOTION_SUBJECT,):
        a = ocr_confidence(args.sessions, s)
        w1, f2, eq, mean = agreement(a["d_low"])
        c1, c2, ceq, _ = agreement(a["d_ctl"])
        all_low.append(a["d_low"])
        all_ctl.append(a["d_ctl"])
        lag = float(np.median(a["lag_low"])) if len(a["lag_low"]) else math.nan
        lagc = float(np.median(a["lag_ctl"])) if len(a["lag_ctl"]) else math.nan
        print(f"  {s}: low {a['n_low']:5d} (paired {len(a['d_low']):5d}), high {a['n_high']:5d} | within 1: "
              f"{100 * w1:5.1f} %  beyond 2: {100 * f2:4.1f} %  equal: {100 * eq:5.1f} %  mean diff {mean:+.3f}"
              f"  lag {lag:.2f} s | control within 1: {100 * c1:5.1f} %  beyond 2: {100 * c2:4.1f} %  equal: "
              f"{100 * ceq:5.1f} %  lag {lagc:.2f} s")
        rows_a.append({"subject": s, "n_low": a["n_low"], "n_low_paired": len(a["d_low"]), "n_high": a["n_high"],
                       "within1": round(w1, 4), "beyond2": round(f2, 4), "equal": round(eq, 4),
                       "mean_diff": round(mean, 4), "median_lag_s": round(lag, 3),
                       "control_within1": round(c1, 4), "control_beyond2": round(c2, 4),
                       "control_equal": round(ceq, 4), "control_median_lag_s": round(lagc, 3)})
    d_all, c_all = np.concatenate(all_low), np.concatenate(all_ctl)
    w1, f2, eq, mean = agreement(d_all)
    c1, c2, ceq, _ = agreement(c_all)
    usable = w1 >= AGREE_MIN and f2 <= FAR_MAX
    print(f"  ALL: paired {len(d_all)} | within 1: {100 * w1:.2f} %  beyond 2: {100 * f2:.2f} %  equal: "
          f"{100 * eq:.1f} %  mean diff {mean:+.3f} | control within 1: {100 * c1:.2f} %  beyond 2: "
          f"{100 * c2:.2f} %  equal: {100 * ceq:.1f} %")
    print(f"  CRITERION A (>= {100 * AGREE_MIN:.0f} % within 1 and <= {100 * FAR_MAX:.0f} % beyond 2): "
          f"{'all readings usable' if usable else 'keep the confidence filter'}")
    with open(os.path.join(out_dir, "ocr_confidence.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows_a[0]))
        wr.writeheader()
        wr.writerows(rows_a)

    # ------------------------------------------------------------------ part B
    path = os.path.join(args.sessions, "R_HARMONIC_AB_20261128", "ab_windows.csv")
    windows = load_windows(path, STILL + (MOTION_SUBJECT,))
    med = {s: level_medians(windows[s]["ref"], windows[s]["r"]) for s in windows}
    bias = {s: level_medians(windows[s]["ref"], windows[s]["bias"]) for s in windows}
    with open(os.path.join(out_dir, "level_medians.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["subject", "ref_level", "windows", "r_median", "bias_median"])
        for s in windows:
            for k in sorted(med[s]):
                wr.writerow([s, k, med[s][k][1], round(med[s][k][0], 5), round(bias[s][k][0], 3)])

    print(f"\nPART B - median R per reference level (windows), {ESTIMATOR}, {GATE}, stationary, published")
    levels = list(range(LOW[0], SATURATED_LEVEL + 1))
    print("  level  " + "  ".join(f"{k:>11d}" for k in levels))
    for s in STILL + (MOTION_SUBJECT,):
        print(f"  {s} " + "  ".join(f"{med[s][k][0]:.3f} ({med[s][k][1]:3d})" if k in med[s] else " " * 11
                                    for k in levels))

    lo, lo_used = band_slope(med, LOW, STILL)
    hi, hi_used = band_slope(med, TOP, STILL)
    rat = hi / lo
    print(f"\n  dR per point, {LOW[0]}-{LOW[1]} %: {lo:+.4f} ({len(lo_used)} babies) | {TOP[0]}-{TOP[1]} %: "
          f"{hi:+.4f} ({len(hi_used)} babies) | ratio top/low {rat:.2f}  (criterion >= {RATIO_MIN})")
    whole, _ = band_slope(med, (LOW[0], TOP[1]), STILL)
    print(f"  one slope over {LOW[0]}-{TOP[1]} %, one offset per baby: {whole:+.4f} R per point = {1 / whole:+.1f} "
          f"points per unit R (shipped line {CURVE_B:+.2f})")
    loo = []
    for s in STILL:
        rest = tuple(x for x in STILL if x != s)
        loo.append(ratio(med, rest))
        print(f"    without {s}: low {band_slope(med, LOW, rest)[0]:+.4f}  top {band_slope(med, TOP, rest)[0]:+.4f}"
              f"  ratio {loo[-1]:.2f}")
    own = []
    for s in STILL:
        a, ua = band_slope(med, LOW, (s,))
        b, ub = band_slope(med, TOP, (s,))
        if ua and ub:
            own.append(b / a)
            print(f"    {s} alone: low {a:+.4f}  top {b:+.4f}  ratio {b / a:.2f}")
        else:
            print(f"    {s} alone: no levels on both sides (low {'yes' if ua else 'no'}, top {'yes' if ub else 'no'})")
    c1 = rat >= RATIO_MIN
    c2 = sum(1 for x in loo if x >= RATIO_MIN)
    c3 = sum(1 for x in own if x > 1.0)
    bends = c1 and c2 >= LOO_MIN and c3 >= OWN_MIN
    print(f"  CRITERION B: (1) ratio >= {RATIO_MIN}: {'yes' if c1 else 'no'}; (2) leave-one-out {c2} of "
          f"{len(loo)} (needs {LOO_MIN}); (3) babies steeper at the top on their own {c3} of {len(own)} "
          f"(needs {OWN_MIN}) -> {'IT BENDS' if bends else 'NOT SHOWN: the line stays'}")

    boot = bootstrap_ratio(windows, STILL, np.random.default_rng(SEED))
    print(f"  ratio, episodes resampled within each baby ({len(boot)} of {N_BOOT} resamples): median "
          f"{np.median(boot):.2f}, 2.5-97.5 % {np.percentile(boot, 2.5):.2f} to {np.percentile(boot, 97.5):.2f}; "
          f"share >= {RATIO_MIN}: {100 * (boot >= RATIO_MIN).mean():.0f} %; episodes per baby "
          + ", ".join(f"{s} {len(episodes(windows[s]))}" for s in STILL))

    # what the simulator's table would give with this sampling, and that bend added to the real windows
    lv = np.arange(LOW[0], TOP[1] + 1, dtype=float)
    line = np.polyval(np.polyfit(lv, table_r(lv), 1), lv)
    extra = {int(k): float(table_r(k) - line[i]) for i, k in enumerate(lv)}
    tab = {s: {k: (float(table_r(k)), n) for k, (_, n) in med[s].items()} for s in STILL}
    inj = {s: {k: (m + extra.get(k, 0.0), n) for k, (m, n) in med[s].items()} for s in STILL}
    print(f"  sensitivity: the MS100 Nellcor table sampled like the data gives ratio {ratio(tab, STILL):.2f}; "
          f"its bend added to the real windows gives {ratio(inj, STILL):.2f} (observed {rat:.2f})")

    print("\n  error of the shipped line (not clamped at 100) per level, one offset per baby removed (points; "
          "babies, windows), and what the MS100 Nellcor table predicts relative to the low band:")
    prof = level_profile(windows, STILL, LOW[0], SATURATED_LEVEL)
    pred0 = np.mean([CURVE_A + CURVE_B * table_r(k) - k for k in range(LOW[0], LOW[1] + 1)])
    low_mean = np.average([prof[k][0] for k in prof if LOW[0] <= k <= LOW[1]],
                          weights=[prof[k][2] for k in prof if LOW[0] <= k <= LOW[1]])
    for k in sorted(prof):
        pred = CURVE_A + CURVE_B * table_r(k) - k
        print(f"    {k:3d} %: {prof[k][0]:+.2f} ({prof[k][1]} babies, {prof[k][2]:4d})   relative to {LOW[0]}-{LOW[1]}: "
              f"{prof[k][0] - low_mean:+.2f}   table predicts {pred - pred0:+.2f}"
              + ("   <- left out of the criterion" if k == SATURATED_LEVEL else ""))

    print(f"\n  reference level {SATURATED_LEVEL} % apart (median R, median error, windows):")
    for s in STILL:
        m = windows[s]["ref"] == SATURATED_LEVEL
        if m.sum():
            print(f"    {s}: R {np.median(windows[s]['r'][m]):.3f}  error {np.median(windows[s]['bias'][m]):+.2f}"
                  f"  ({int(m.sum())})")
    w10 = windows[MOTION_SUBJECT]
    print(f"  {MOTION_SUBJECT} apart: {len(w10['t'])} windows, levels with >= {MIN_WINDOWS}: "
          f"{sorted(med[MOTION_SUBJECT]) or 'none'}")

    # the fits behind the shipped line, on these windows (reference confidence >= 0.9)
    print("\n  SpO2 = a + b R on these windows (binfit, all levels):")
    for name, subs in (("SUBJ08", ("SUBJ08",)), ("SUBJ09", ("SUBJ09",)), ("SUBJ08+SUBJ09", ("SUBJ08", "SUBJ09")),
                       ("six still babies", STILL)):
        r = np.concatenate([windows[s]["r"] for s in subs])
        y = np.concatenate([windows[s]["ref"] for s in subs]).astype(float)
        a, b, rms, _sc, nb = B.binfit(r, y)
        r2 = np.concatenate([windows[s]["r"][windows[s]["ref"] < SATURATED_LEVEL] for s in subs])
        y2 = np.concatenate([windows[s]["ref"][windows[s]["ref"] < SATURATED_LEVEL] for s in subs]).astype(float)
        a2, b2, _rms2, _sc2, nb2 = B.binfit(r2, y2)
        print(f"    {name}: {a:.2f} {b:+.2f} R ({nb} levels, rms {rms:.2f}) | without level 100: {a2:.2f} {b2:+.2f} R "
              f"({nb2} levels)")

    # ------------------------------------------------------------------ adult, apart
    oct_path = os.path.join(args.sessions, "R_ESTIMATORS_AB_20261027", "ab_windows.csv")
    if os.path.exists(oct_path):
        adult = load_windows(oct_path, (ADULT,))[ADULT]
        am = level_medians(adult["ref"], adult["r"])
        ab = level_medians(adult["ref"], adult["bias"])
        print(f"\n  {ADULT} (adult finger, table of 2026-10-27) apart: level: median R, error of the shipped line (not clamped), "
              "windows | six babies at that level")
        for k in sorted(am):
            base = f"{prof[k][0]:+.2f}" if k in prof else "  n/a"
            print(f"    {k:3d} %: R {am[k][0]:.3f}  error {ab[k][0]:+.2f}  ({am[k][1]}) | babies {base}")
        a_top, used = band_slope({ADULT: am}, TOP, (ADULT,))
        if used:
            print(f"    dR per point {TOP[0]}-{TOP[1]} %: adult {a_top:+.4f}, babies {hi:+.4f}")

    # ------------------------------------------------------------------ positive control: simulator sweep
    sweep = os.path.join(args.sessions, "SUBJ90", "Analysis", "plateaus.csv")
    if os.path.exists(sweep):
        by = {}
        with open(sweep, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                by.setdefault(int(float(r["ref"])), []).append(float(r["R"]))
        sm = {k: float(np.median(v)) for k, v in by.items()}
        print("\n  POSITIVE CONTROL - MS100 sweep of 2026-10-19 (Nellcor table), median R per plateau: "
              + ", ".join(f"{k}: {sm[k]:.3f}" for k in sorted(sm)))
        s_lo = (sm[92] - sm[84]) / 8.0
        s_hi = (sm[96] - sm[92]) / 4.0
        print(f"    dR per point 84-92 %: {s_lo:+.4f} | 92-96 %: {s_hi:+.4f} | ratio {s_hi / s_lo:.2f} "
              f"(the table itself, cubic: {(table_r(96) - table_r(92)) / 4 / ((table_r(92) - table_r(84)) / 8):.2f})")


if __name__ == "__main__":
    main()
