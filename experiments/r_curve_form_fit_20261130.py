"""Does a curve of the simulator's or the theory's form fit the six still neonates as well as a line, and how far
do they separate below 85 %? (2026-11-30)

Why this exists
---------------
docs/r_curve_shape_20261129.md: the neonatal data do not bend between 88 and 99 %, but Alex does not close the
question as "a line": every maker's table is a curve and below 85 % a line would read high in hypoxia. This
fits curves of fixed form to the same data with only position and scale free and compares them with the line.
Nothing is measured; the windows are those of experiments/r_harmonic_ab_20261128.py.

Proposal shown to Alex on 2026-11-29 (night), accepted 2026-11-30 ("Adelante con tu plan de tareas"). Before
fixing it the levels with data were counted: below 88 % no baby has a level with 10 windows (37 loose windows
from 80 to 87 %), 88-91 % has one to three babies per level, 92-99 % three to six. So the babies cannot say
which form is right below 88 %: the criterion is on 88-99 % as a whole, and below 85 % only the distance between
the extrapolations is reported.

Model (same number of free parameters for a curve and for the free line: one offset per baby, one scale):

    R = c_baby + k * g(SpO2)

  form 1  "simulator": the library's R on the MS100 sweep of 2026-10-19 (Nellcor table, our probe), levels
          72..96 % from the plateaus; at 100 % the table's R x 1.045 = 0.481 (the two plateaus at 100 % gave
          0.477 and 0.528). Monotone cubic through the eight points.
  form 2  "Beer-Lambert": theory without scattering, Prahl extinction coefficients at 660/900 nm, as in the
          register of docs/spo2_r_curves.md (our LEDs are 663/905 nm; with position and scale free the
          difference is second order). It bends the other way: less slope at lower SpO2.
  form 3  "Maxim": SpO2 = 94.845 + 30.354 R - 45.06 R^2 (MAXREFDES117), inverted. It bends like the tables.
  free line   g(SpO2) = SpO2.
  shipped line  slope fixed at 39.13 points per unit of R, offsets free.

Criterion, fixed beforehand:
  - Fit in 88-99 %: weighted RMS residual of the level medians, in points of SpO2 (R residual x 36.0, the common
    slope of the six babies). D = RMS(curve) - RMS(free line). "They fit alike" if the 2.5-97.5 % interval of D,
    resampling whole episodes within each baby, contains 0. Otherwise the smaller RMS wins if the sign of D
    holds leaving each baby out in at least 5 of 6.
  - Sensitivity: the same D on synthetic level medians that follow each form exactly plus the real residuals of
    the free line: what D would be if that form were the truth.
  - Below 85 %: for the average baby, what the line would read where the fitted curve says 85, 80, 75 and 70 %.
    "Relevant" if it reaches 2 points at 80 %.

Slopes are written as in docs/nomenclature.md 3.1: b of SpO2 = a - b R, positive, points of SpO2 per unit of R.

    python experiments/r_curve_form_fit_20261130.py [--sessions DIR] [--out DIR]

Outputs in --out (default captures/sessions/R_CURVE_FORM_FIT_20261130/, not versioned): form_fit_cells.csv,
form_fit.png; tables on stdout. Report: docs/r_curve_form_fit_20261130.md.

Result (2026-11-30)
------
- 46 cells (baby x level), 3313 windows. RMS residual, points of SpO2: free line 0.405 (slope 36.0), shipped
  slope 0.435, Beer-Lambert 0.402, simulator 0.439, Maxim 0.581.
- By the criterion: Beer-Lambert FITS ALIKE (D -0.003, interval -0.009 to +0.003); the simulator form fits worse
  than the line (D +0.033, interval +0.001 to +0.057, 5 of 6 leaving babies out) and so does Maxim (D +0.176,
  6 of 6). The criterion had no minimum size: 0.03 point of RMS against a monitor that reads in steps of 1 point
  is no practical difference. Only Maxim's is (0.18).
- The test cannot tell the line from the simulator form in this range: were the simulator form the truth, it
  would win by 0.013 point only. It could tell Maxim (it would win by 0.14).
- Fitted to the babies the simulator form has a scale of 0.84: slopes 40 / 37 / 31 at 90 / 94 / 98 %, a bend of
  the same sign and less than half the size of the table's.
- Below 85 % the forms that the babies cannot tell apart go opposite ways. Where the curve says 80 %, the shipped
  line reads 82.3 (simulator form) or 77.9 (Beer-Lambert); at 75 %: 78.9 or 71.7. RELEVANT by the 2-point mark,
  in both directions.
- Nothing changes in the library. Report: docs/r_curve_form_fit_20261130.md.
"""
import argparse
import csv
import math
import os
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                 # noqa: E402

STILL = ("SUBJ08", "SUBJ09", "SUBJ11", "SUBJ12", "SUBJ13", "SUBJ14")
GATE, ESTIMATOR = "G1 HR3 valid", "REG"
RANGE = (88, 99)                       # reference levels of the fit, inclusive (100 % left out: the monitor saturates)
MIN_WINDOWS = 10
SHIPPED_A, SHIPPED_B = 123.98, 39.13   # R-CURVE-STS0163-HOSPNAV-20261004
POINTS_PER_R = 36.0                    # common slope of the six babies (docs/r_curve_shape_20261129.md)
EPISODE_GAP_S, N_BOOT, SEED = 10.0, 2000, 20261130
LOO_MIN = 5
EXTRAPOLATE = (85, 80, 75, 70)
RELEVANT_AT, RELEVANT_POINTS = 80, 2.0
# form 1: MS100 sweep of 2026-10-19, median R per plateau (captures/sessions/SUBJ90/Analysis/plateaus.csv)
SIM_LEVELS = (72.0, 76.0, 80.0, 84.0, 88.0, 92.0, 96.0, 100.0)
SIM_R = (1.2018, 1.1368, 1.0506, 0.9649, 0.8789, 0.7636, 0.6353, 0.46 * 1.045)
SIM_R_100_ALT = 0.5279                 # the other plateau at 100 %, for the sensitivity line
# form 2: Prahl, cm-1/M
E_HB_R, E_HBO2_R, E_HB_IR, E_HBO2_IR = 3226.56, 319.6, 761.84, 1198.0
# form 3: Maxim MAXREFDES117
MAXIM = (94.845, 30.354, -45.06)


def g_simulator(level, r100=SIM_R[-1]):
    return PchipInterpolator(SIM_LEVELS, SIM_R[:-1] + (r100,))(np.asarray(level, float))


def g_beer_lambert(level):
    s = np.asarray(level, float) / 100.0
    return (E_HB_R - s * (E_HB_R - E_HBO2_R)) / (E_HB_IR + s * (E_HBO2_IR - E_HB_IR))


def g_maxim(level):
    c, b, a = MAXIM
    return (-b - np.sqrt(b * b - 4.0 * a * (c - np.asarray(level, float)))) / (2.0 * a)


def g_line(level):
    return np.asarray(level, float)


FORMS = (("simulator", g_simulator), ("Beer-Lambert", g_beer_lambert), ("Maxim", g_maxim))
FORM_MIN = {"simulator": SIM_LEVELS[0]}    # lowest SpO2 at which a form is defined (the sweep starts at 72 %)
FORM_MAX = {"Maxim": 99.9}                 # the quadratic tops out at 99.96 %


# ----------------------------------------------------------------------------- data (as r_curve_shape_20261129)

def load_windows(path, subjects):
    rows = {s: [] for s in subjects}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if (r["subject"] in rows and r["gate"] == GATE and r["estimator"] == ESTIMATOR
                    and r["published"] == "1" and r["stationary"] == "1" and r["r_med"] not in ("", "nan")):
                rows[r["subject"]].append((r["session"], int(r["t_epoch_us"]), round(float(r["ref"])),
                                           float(r["r_med"])))
    out = {}
    for s, v in rows.items():
        v.sort()
        out[s] = {"session": np.array([x[0] for x in v]), "t": np.array([x[1] for x in v], float) / 1e6,
                  "ref": np.array([x[2] for x in v], int), "r": np.array([x[3] for x in v])}
    return out


def cells_of(windows, subjects, idx=None):
    """(baby index, level, median R, windows) for the levels of RANGE with enough windows."""
    out = []
    for i, s in enumerate(subjects):
        ref = windows[s]["ref"] if idx is None else windows[s]["ref"][idx[s]]
        r = windows[s]["r"] if idx is None else windows[s]["r"][idx[s]]
        for k in np.unique(ref):
            m = ref == k
            if RANGE[0] <= k <= RANGE[1] and m.sum() >= MIN_WINDOWS:
                out.append((i, int(k), float(np.median(r[m])), int(m.sum())))
    return out


def episodes(w):
    cut = np.flatnonzero((w["session"][1:] != w["session"][:-1]) | (w["ref"][1:] != w["ref"][:-1])
                         | (np.diff(w["t"]) > EPISODE_GAP_S)) + 1
    return np.split(np.arange(len(w["t"])), cut)


# ----------------------------------------------------------------------------- fits

def fit(cells, n_sub, g, k_fixed=None):
    """Weighted LS of R = c_baby + k g(level). Returns offsets (nan for a baby without cells), k, weighted RMS in
    points of SpO2, residuals in R."""
    sub = np.array([c[0] for c in cells])
    lev = np.array([c[1] for c in cells], float)
    y = np.array([c[2] for c in cells])
    w = np.array([c[3] for c in cells], float)
    gx = g(lev)
    used = sorted(set(sub.tolist()))
    A = np.zeros((len(cells), len(used) + (0 if k_fixed is not None else 1)))
    for j, u in enumerate(used):
        A[sub == u, j] = 1.0
    rhs = y.copy()
    if k_fixed is None:
        A[:, -1] = gx
    else:
        rhs = y - k_fixed * gx
    sw = np.sqrt(w)
    sol, *_ = np.linalg.lstsq(A * sw[:, None], rhs * sw, rcond=None)
    k = sol[-1] if k_fixed is None else k_fixed
    c = np.full(n_sub, np.nan)
    for j, u in enumerate(used):
        c[u] = sol[j]
    res = y - (c[sub] + k * gx)
    rms = POINTS_PER_R * math.sqrt(float((w * res ** 2).sum() / w.sum()))
    return c, float(k), rms, res


def all_rms(cells, n_sub):
    out = {"free line": fit(cells, n_sub, g_line)[2],
           "shipped line": fit(cells, n_sub, g_line, k_fixed=-1.0 / SHIPPED_B)[2]}
    for name, g in FORMS:
        out[name] = fit(cells, n_sub, g)[2]
    return out


def local_slope(g, k, level):
    """b at a level for R = c + k g(SpO2): points of SpO2 per unit of R, positive."""
    d = k * (g(level + 0.5) - g(level - 0.5))
    return float(-1.0 / d)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessions", default=B.SESSIONS_DIR)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    out_dir = args.out or os.path.join(args.sessions, "R_CURVE_FORM_FIT_20261130")
    os.makedirs(out_dir, exist_ok=True)
    windows = load_windows(os.path.join(args.sessions, "R_HARMONIC_AB_20261128", "ab_windows.csv"), STILL)
    n = len(STILL)
    cells = cells_of(windows, STILL)
    w = np.array([c[3] for c in cells], float)
    sub = np.array([c[0] for c in cells])
    print(f"{len(cells)} cells (baby x level, {RANGE[0]}-{RANGE[1]} %), {int(w.sum())} windows")
    print("  babies per level: " + "  ".join(f"{k}:{sum(1 for c in cells if c[1] == k)}"
                                              for k in range(RANGE[0], RANGE[1] + 1)))

    # ------------------------------------------------------------------ the fits
    models = {"free line": (g_line, None), "shipped line": (g_line, -1.0 / SHIPPED_B)}
    models.update({name: (g, None) for name, g in FORMS})
    fits = {name: fit(cells, n, g, k_fixed=kf) for name, (g, kf) in models.items()}
    base = fits["free line"][2]
    print("\nFIT IN %d-%d %%: weighted RMS residual, points of SpO2 (R residual x %.1f); slope b at 90 / 94 / 98 %%"
          % (RANGE[0], RANGE[1], POINTS_PER_R))
    for name, (c, k, rms, res) in fits.items():
        g = models[name][0]
        lo = [c_[1] <= 91 for c_ in cells]
        hi = [c_[1] >= 92 for c_ in cells]
        m_lo = POINTS_PER_R * float(np.average(res[lo], weights=w[lo]))
        m_hi = POINTS_PER_R * float(np.average(res[hi], weights=w[hi]))
        print(f"  {name:13s}: RMS {rms:.3f}  D vs free line {rms - base:+.3f} | k {k:+.5f} | slope "
              + " / ".join(f"{local_slope(g, k, x):.1f}" for x in (90, 94, 98))
              + f" | mean residual 88-91 %: {m_lo:+.2f}, 92-99 %: {m_hi:+.2f} points (R scale; + = R above the model)")

    # ------------------------------------------------------------------ interval of D, leave-one-out
    rng = np.random.default_rng(SEED)
    eps = {s: episodes(windows[s]) for s in STILL}
    boot = {name: [] for name in models}
    for _ in range(N_BOOT):
        idx = {}
        for s in STILL:
            pick = rng.integers(0, len(eps[s]), len(eps[s]))
            idx[s] = np.concatenate([eps[s][i] for i in pick])
        r = all_rms(cells_of(windows, STILL, idx), n)
        for name in models:
            boot[name].append(r[name] - r["free line"])
    loo = {name: [] for name in models}
    for i in range(n):
        r = all_rms([c for c in cells if c[0] != i], n)
        for name in models:
            loo[name].append(r[name] - r["free line"])
    print(f"\nCRITERION: D = RMS(model) - RMS(free line), {N_BOOT} resamples of whole episodes; leave-one-baby-out")
    verdicts = {}
    for name in models:
        if name == "free line":
            continue
        d = np.array(boot[name])
        lo_, hi_ = np.percentile(d, [2.5, 97.5])
        d0 = fits[name][2] - base
        same = sum(1 for x in loo[name] if (x > 0) == (d0 > 0))
        if lo_ <= 0.0 <= hi_:
            v = "FIT ALIKE"
        elif same >= LOO_MIN:
            v = "THE LINE FITS BETTER" if d0 > 0 else "THE CURVE FITS BETTER"
        else:
            v = "DIFFERENT, NOT STABLE leaving babies out"
        verdicts[name] = v
        print(f"  {name:13s}: D {d0:+.3f}  interval {lo_:+.3f} to {hi_:+.3f}  share D > 0: {100 * (d > 0).mean():.0f} %  "
              f"leave-one-out same sign {same} of {n} (" + " ".join(f"{x:+.2f}" for x in loo[name]) + f") -> {v}")

    # ------------------------------------------------------------------ sensitivity
    print("\nSENSITIVITY: D if a form were the truth (its fitted values + the free line's real residuals):")
    res_line = fits["free line"][3]
    for truth, g in FORMS:
        c, k, _rms, _res = fits[truth]
        synth = [(cc[0], cc[1], float(c[cc[0]] + k * g(cc[1]) + res_line[i]), cc[3]) for i, cc in enumerate(cells)]
        r = all_rms(synth, n)
        print(f"  truth = {truth:13s}: " + "  ".join(f"{name} {r[name] - r['free line']:+.3f}" for name in models
                                                    if name != "free line") + f"   (free line RMS {r['free line']:.3f})")

    # ------------------------------------------------------------------ below 85 %
    n_sub = np.array([w[sub == i].sum() for i in range(n)])
    print("\nBELOW 85 %: the average baby (offsets weighted by windows). Where the fitted curve says S, the line "
          "reads (line - S, points):")
    c_ship = float(np.average(fits["shipped line"][0], weights=n_sub))
    c_free, k_free = float(np.average(fits["free line"][0], weights=n_sub)), fits["free line"][1]
    rows = []
    for name, g in FORMS:
        c, k, _rms, _res = fits[name]
        cm = float(np.average(c, weights=n_sub))
        parts = []
        for s_true in (95, 90) + EXTRAPOLATE:
            if s_true < FORM_MIN.get(name, 0):
                parts.append(f"{s_true}: outside the sweep")
                continue
            r_at = cm + k * float(g(s_true))
            ship = (c_ship - r_at) * SHIPPED_B
            free = (r_at - c_free) / k_free
            parts.append(f"{s_true}: shipped {ship - s_true:+.1f} / free {free - s_true:+.1f}")
            rows.append([name, s_true, round(r_at, 4), round(ship - s_true, 2), round(free - s_true, 2),
                         round(local_slope(g, k, s_true), 1)])
        d80 = [r_[3] for r_ in rows if r_[0] == name and r_[1] == RELEVANT_AT][0]
        print(f"  {name:13s}: " + " | ".join(parts) + f"   -> {'RELEVANT' if abs(d80) >= RELEVANT_POINTS else 'small'} at "
              f"{RELEVANT_AT} % (shipped line)")
        print(f"                 slope of the fitted curve at 95 / 90 / 85 / 80 / 75 / 70 %: "
              + " / ".join(f"{local_slope(g, k, x):.0f}" if x - 0.5 >= FORM_MIN.get(name, 0) else "n/a"
                           for x in (95, 90, 85, 80, 75, 70)))
    c, k, rms_alt, _ = fit(cells, n, lambda x: g_simulator(x, SIM_R_100_ALT))
    print(f"  simulator with the other plateau at 100 % (R {SIM_R_100_ALT}): RMS {rms_alt:.3f}, D {rms_alt - base:+.3f}")

    with open(os.path.join(out_dir, "form_fit_cells.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["subject", "ref_level", "windows", "r_median"] + [f"fit_{m.replace(' ', '_')}" for m in models])
        for i, cc in enumerate(cells):
            wr.writerow([STILL[cc[0]], cc[1], cc[3], round(cc[2], 5)]
                        + [round(cc[2] - fits[m][3][i], 5) for m in models])
    with open(os.path.join(out_dir, "form_fit_extrapolation.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["form", "spo2_of_the_curve", "r_average_baby", "shipped_line_minus_curve", "free_line_minus_curve",
                     "slope_of_the_curve"])
        wr.writerows(rows)

    # ------------------------------------------------------------------ figure: SpO2 against R, the average baby
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig, ax = plt.subplots(figsize=(8.5, 6.0))
    cm_line = fits["free line"][0]
    for i, s in enumerate(STILL):
        m = sub == i
        # every baby moved to the average baby's offset, so that the forms can be seen on one cloud
        ax.scatter(np.array([c_[2] for c_ in cells])[m] - cm_line[i] + c_free, np.array([c_[1] for c_ in cells])[m],
                   s=6 + 0.25 * w[m], alpha=0.7, label=s)
    lv = np.linspace(70, 100, 200)
    ax.plot(c_free + k_free * lv, lv, "k-", lw=1.2, label=f"free line (slope {-1 / k_free:.1f})")
    ax.plot(c_ship - lv / SHIPPED_B, lv, "k--", lw=1.0, label=f"shipped slope ({SHIPPED_B})")
    for (name, g), col in zip(FORMS, ("tab:red", "tab:green", "tab:purple")):
        c, k, _rms, _res = fits[name]
        ok = (lv >= FORM_MIN.get(name, 0)) & (lv <= FORM_MAX.get(name, 100))
        ax.plot(float(np.average(c, weights=n_sub)) + k * g(lv[ok]), lv[ok], color=col, lw=1.4, label=name)
    ax.axhspan(RANGE[0], RANGE[1], color="0.92", zorder=0)
    ax.set_xlabel("R (each baby shifted to the average baby)")
    ax.set_ylabel("SpO2 of the monitor, %")
    ax.set_title("Six still neonates: level medians and forms fitted in 88-99 % (grey band)")
    ax.set_ylim(69, 101)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "form_fit.png"), dpi=130)


if __name__ == "__main__":
    main()
