"""XY plots of the sensitivity of R to the perfusion index (PI), SUBJ01, 2026-11-29/30.

Why this exists
---------------
docs/apnea_low_perfusion_20261130.md and docs/two_hand_perfusion_20261130.md found R lower (SpO2 higher) at low PI.
Alex asked to see it as XY plots. Two data sets:
  - two-hand test (30-nov 17:15): four probes at once, right hand cold, left warm; the warm hand's mean R is the
    reference for each instant (shifted by the 31 s the cold hand lags);
  - breath-holds of 29-nov 23:31 (PI 4-7 %) and 30-nov 13:16 / 13:50 (PI 0.5-1.5 %) against the combined reference
    of the home oximeters: R is compared with the 29-nov median R of the same reference level.

    python experiments/r_vs_pi_plots_20261130.py

Figures go to captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261130/figs_r_vs_pi/ (not versioned).
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from experiments import apnea_low_perfusion_20261130 as A  # noqa: E402
from experiments import two_hand_perfusion_20261130 as T   # noqa: E402
from tools import spo2_bias_analysis as B                  # noqa: E402

OUT = os.path.join(B.SESSIONS_DIR, "SUBJ01", "SUBJ01_BIAS_ANALYSIS", "20261130", "figs_r_vs_pi")
SLOPE = 39.13                       # points of SpO2 per unit of R on the library curve
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
# warm hand = warm hues (orange, red), cold hand = cool hues (blue, aqua)
COL = {"L-middle 825C": "#eb6834", "L-ring 87A4": "#e34948", "R-ring 744C": "#2a78d6", "R-middle 8850": "#1baf7a"}
COL_B = {"825C": "#2a78d6", "87A4": "#1baf7a", "744C": "#eb6834"}
MK = {"L-middle 825C": "o", "L-ring 87A4": "o", "R-ring 744C": "^", "R-middle 8850": "^"}
LAG = 31
YD = "SpO2 of the probe - SpO2 of the reference (points)"


def style(ax, title, xl, yl):
    ax.set_facecolor(SURF)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.set_title(title, color=INK, fontsize=11, loc="left")
    ax.set_xlabel(xl, color=INK2, fontsize=10)
    ax.set_ylabel(yl, color=INK2, fontsize=10)


def binned(ax, x, y, color, edges):
    """Median of y per bin of x, drawn as a line with markers (bins with >= 10 points)."""
    xs, ys = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (x >= lo) & (x < hi) & np.isfinite(y)
        if m.sum() >= 10:
            xs.append(np.median(x[m]))
            ys.append(np.median(y[m]))
    ax.plot(xs, ys, "-", color=color, lw=2, marker="o", ms=7, mec=SURF, mew=1.5, zorder=4)


def save(fig, name):
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=130)
    plt.close(fig)
    print("wrote", p)


def two_hand():
    root = os.path.join(B.SESSIONS_DIR, "SUBJ01")
    per = {}
    for k, s in T.SESSIONS.items():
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

    R = {k: series(k, "r") for k in T.SESSIONS}
    C = {k: series(k, "r_method2_reg_corr") for k in T.SESSIONS}
    P = {k: series(k, "pi") for k in T.SESSIONS}
    t0 = g - g[0]

    # reference R per probe: the other warm probe for a warm probe; the warm mean, LAG s earlier, for a cold probe
    def shift(x, lag):
        y = np.full(len(x), np.nan)
        y[lag:] = x[:len(x) - lag]
        return y
    warm_mean = np.nanmean([R[k] for k in T.WARM], axis=0)
    ref = {T.WARM[0]: R[T.WARM[1]], T.WARM[1]: R[T.WARM[0]],
           T.COLD[0]: shift(warm_mean, LAG), T.COLD[1]: shift(warm_mean, LAG)}
    # instants where the warm reference is on a plateau (no dip under way): span < 0.04 over the last 60 s + lag
    plat = np.zeros(len(g), bool)
    for i in range(60 + LAG, len(g)):
        w = warm_mean[i - 60 - LAG:i + 1]
        plat[i] = np.all(np.isfinite(w)) and w.max() - w.min() < 0.04
    dsp = {k: -SLOPE * (R[k] - ref[k]) for k in T.SESSIONS}        # SpO2 of the probe - SpO2 of its reference

    # 1. R against PI, raw
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for k in T.SESSIONS:
        ax.scatter(P[k], R[k], s=10, color=COL[k], marker=MK[k], alpha=0.45, lw=0, label=k)
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 3, 5, 7])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    style(ax, "Two-hand test 30-nov: R against PI (1 s medians, raw)", "PI (%, log scale)", "R")
    ax.legend(frameon=False, fontsize=9, markerscale=2)
    ax.text(0.99, 0.02, "dips of the breath-holds included: R also moves with SpO2", transform=ax.transAxes,
            ha="right", fontsize=8, color=INK2)
    save(fig, "1_twohand_R_vs_PI.png")

    # 2. difference against the reference, against PI
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for k in T.SESSIONS:
        ok = np.isfinite(dsp[k]) & np.isfinite(P[k])
        ax.scatter(P[k][ok & ~plat], dsp[k][ok & ~plat], s=8, color=COL[k], marker=MK[k], alpha=0.18, lw=0)
        ax.scatter(P[k][ok & plat], dsp[k][ok & plat], s=36, color=COL[k], marker=MK[k], alpha=0.95,
                   edgecolors=SURF, lw=1, label=f"{k} (plateau)", zorder=3)
    ax.axhline(0, color=INK2, lw=1)
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 3, 5, 7])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    style(ax, "Two-hand test: SpO2 difference against the reference, against PI",
          "PI of the probe (%, log scale)", YD)
    ax.legend(frameon=False, fontsize=8, markerscale=1)
    ax.text(0.99, 0.02, "reference: warm probe -> the other warm probe; cold probe -> warm mean 31 s earlier.\n"
            "Faint dots: dips under way (the cold hand damps them). Large dots: warm plateau.",
            transform=ax.transAxes, ha="right", fontsize=7.5, color=INK2)
    save(fig, "2_twohand_dSpO2_vs_PI.png")

    # 3. r of the regression against PI
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for k in T.SESSIONS:
        ax.scatter(P[k], C[k], s=10, color=COL[k], marker=MK[k], alpha=0.45, lw=0, label=k)
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 3, 5, 7])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    style(ax, "Two-hand test: correlation r of the R-METHOD-2 regression against PI", "PI (%, log scale)",
          "r (R_METHOD2_REG_CORR)")
    ax.legend(frameon=False, fontsize=9, markerscale=2, loc="lower right")
    save(fig, "3_twohand_r_vs_PI.png")

    # 4. difference against r, with the R/r correction line
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for k in T.SESSIONS:
        ok = np.isfinite(dsp[k]) & np.isfinite(C[k]) & plat
        ax.scatter(C[k][ok], dsp[k][ok], s=36, color=COL[k], marker=MK[k], edgecolors=SURF, lw=1, label=k, zorder=3)
    rr = np.linspace(0.93, 1.0, 50)
    ax.plot(rr, SLOPE * 0.55 * (1 / rr - 1), "--", color=INK2, lw=1.5,
            label="what R/r would explain (R 0.55)")
    ax.axhline(0, color=INK2, lw=1)
    style(ax, "Two-hand test, warm plateau: SpO2 difference against r", "r (R_METHOD2_REG_CORR)",
          YD)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "4_twohand_dSpO2_vs_r.png")

    # 5. time course: PI and difference, to see the two variables together (shared time axis, two panels)
    fig, (a1, a3, a2) = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
    spo2 = {k: T.CURVE_A - T.CURVE_B * R[k] for k in T.SESSIONS}       # library curve, not clamped at 100
    for k in T.SESSIONS:
        a1.plot(t0, P[k], color=COL[k], lw=1.2, label=k)
        a3.plot(t0, spo2[k], color=COL[k], lw=1.2)
        a2.plot(t0, dsp[k], color=COL[k], lw=1.2)
    a3.plot(t0, T.CURVE_A - T.CURVE_B * shift(warm_mean, LAG), "--", color=INK, lw=1.2,
            label="reference of the cold probes: left-hand mean, 31 s earlier")
    a3.axhline(100, color=INK2, lw=0.8, ls=":")
    a3.legend(frameon=False, fontsize=8, loc="lower left")
    a2.axhline(0, color=INK2, lw=1)
    for a, lo, hi in ((a3, 85, 107), (a2, -6, 6)):
        a.fill_between(t0, lo, hi, where=plat, color=GRID, alpha=0.8, step="mid", lw=0)
        a.set_ylim(lo, hi)
    style(a1, "Two-hand test over time: PI, SpO2, and SpO2 difference against the reference", "", "PI (%)")
    style(a3, "", "", "SpO2 (%), library curve,\nnot clamped at 100")
    style(a2, "", "time from start (s)", "SpO2 of the probe -\nSpO2 of its reference (points)")
    a1.legend(frameon=False, fontsize=8, ncol=4)
    a2.text(0.01, 0.03, "reference: warm probe -> the other warm probe; cold probe -> the dashed line above "
            "(left-hand mean, 31 s earlier). Grey bands: warm plateau.", transform=a2.transAxes, fontsize=7.5,
            color=INK2)
    save(fig, "5_twohand_timecourse.png")

    # 9. R of one probe against R of another at the same instant, colour = PI of the probe on the y axis.
    # If R did not depend on PI, the points would lie on one line whatever their colour.
    pairs = [("Both warm (left hand)", T.WARM[0], R[T.WARM[0]], T.WARM[1], 0),
             ("Both cold (right hand)", T.COLD[0], R[T.COLD[0]], T.COLD[1], 0),
             ("Cold 744C against the warm hand", "left hand mean (31 s earlier)", warm_mean, T.COLD[0], LAG),
             ("Cold 8850 against the warm hand", "left hand mean (31 s earlier)", warm_mean, T.COLD[1], LAG)]
    fig, axs = plt.subplots(2, 2, figsize=(11, 10))
    norm = matplotlib.colors.LogNorm(0.4, 8)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("pi", ["#cde2fb", "#3987e5", "#0d366b"])
    for ax, (title, xname, x, yname, lag) in zip(axs.flat, pairs):
        xs = shift(x, lag) if lag else x
        y, c = R[yname], P[yname]
        ok = np.isfinite(xs) & np.isfinite(y) & np.isfinite(c)
        o = np.argsort(c[ok])[::-1]                         # low PI drawn last, on top
        sc = ax.scatter(xs[ok][o], y[ok][o], c=c[ok][o], cmap=cmap, norm=norm, s=14, lw=0)
        ax.plot([0.4, 0.95], [0.4, 0.95], "--", color=INK2, lw=1)
        ax.text(0.93, 0.915, "y = x", color=INK2, fontsize=8, ha="right")
        ax.set_xlim(0.4, 0.95)
        ax.set_ylim(0.4, 0.95)
        ax.set_aspect("equal")
        style(ax, title, f"R, {xname}", f"R, {yname}")
    cb = fig.colorbar(sc, ax=axs, shrink=0.6, label="PI of the probe on the y axis (%)")
    cb.set_ticks([0.5, 1, 2, 3, 5, 7])
    cb.set_ticklabels(["0.5", "1", "2", "3", "5", "7"])
    fig.suptitle("Two-hand test, 30-nov: R against R at the same instant (1 s medians); dashed: y = x",
                 color=INK, fontsize=12, x=0.01, ha="left")
    fig.patch.set_facecolor(SURF)
    p = os.path.join(OUT, "9_twohand_R_left_vs_R_right.png")
    fig.savefig(p, dpi=120)
    plt.close(fig)
    print("wrote", p)


def breath_holds():
    out = os.path.dirname(OUT)
    names = [s for gr in A.SESSIONS.values() for s in gr.values()] + list(A.PREVIOUS.values())
    pairs = A.load_pairs(os.path.join(out, "pairs.csv"), names)

    def comb(path, session_filter=None):
        with open(path, encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["combined"] not in ("", "nan")
                    and (session_filter is None or r.get("session") == session_filter)]
        return np.array([float(r["t_epoch_s"]) for r in rows]), np.array([float(r["combined"]) for r in rows])

    pt, pc = comb(os.path.join(os.path.dirname(out), "20261129", "combined_reference.csv"))
    # clock offset laptop - phone of the 29-nov file is already applied there (t_epoch_s is laptop time)
    data = {}
    for b in A.BOARDS:
        p29 = pairs[A.PREVIOUS[b]]
        lag = A.CORR_LAGS[int(np.argmin([np.corrcoef(pc, np.interp(pt - L, p29["t"], p29["r"]))[0, 1]
                                         for L in A.CORR_LAGS]))]
        sets = [("29-nov 23:31", pt, pc, p29, lag)]
        for gname, m in A.SESSIONS.items():
            t, c = comb(os.path.join(out, "combined_reference.csv"), gname)
            # t here is phone time + clock: the file stores laptop time already (t_lap)
            d = pairs[m[b]]
            L = A.CORR_LAGS[int(np.argmin([np.corrcoef(c, np.interp(t - x, d["t"], d["r"]))[0, 1]
                                           for x in A.CORR_LAGS]))]
            sets.append((f"30-nov {gname}", t, c, d, L))
        rows = []
        for name, t, c, d, L in sets:
            inside = (t - L >= d["t"][0]) & (t - L <= d["t"][-1])
            near = np.array([np.min(np.abs(d["t"] - (x - L))) for x in t]) <= 3.0
            ok = inside & near
            rows.append((name, c[ok], np.interp(t[ok] - L, d["t"], d["r"]), np.interp(t[ok] - L, d["t"], d["pi"]),
                         np.interp(t[ok] - L, d["t"], d["corr"])))
        data[b] = rows

    # reference R per level: median of 29-nov (high PI) at that combined level
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.8), sharey=True)
    fig2, axs2 = plt.subplots(1, 3, figsize=(14, 4.8), sharey=True)
    fig3, axs3 = plt.subplots(1, 3, figsize=(14, 4.8), sharey=True)
    sess_col = {"29-nov 23:31": "#e34948", "30-nov 13:16": "#2a78d6", "30-nov 13:50": "#1baf7a"}   # warm / cold
    for ax, ax2, ax3, b in zip(axs, axs2, axs3, A.BOARDS):
        rows = data[b]
        lv29 = np.rint(rows[0][1])
        med = {int(k): float(np.median(rows[0][2][lv29 == k])) for k in np.unique(lv29) if (lv29 == k).sum() >= 5}
        allx, ally, allk = [], [], []
        for name, c, r, pi, k in rows:
            ax.scatter(c + np.random.uniform(-0.3, 0.3, len(c)), r, s=9, alpha=0.4, lw=0, color=sess_col[name],
                       label=f"{name} (PI median {np.median(pi):.1f} %)")
            lv = np.rint(c).astype(int)
            has = np.array([x in med for x in lv])
            ref = np.array([med.get(x, np.nan) for x in lv])
            dsp = -SLOPE * (r - ref)
            ax2.scatter(pi[has], dsp[has], s=9, alpha=0.4, lw=0, color=sess_col[name], label=name)
            dspr = -SLOPE * (r / k - ref)
            ax3.scatter(pi[has], dspr[has], s=9, alpha=0.4, lw=0, color=sess_col[name], label=name)
            allx.append(pi[has])
            ally.append(dsp[has])
            allk.append(dspr[has])
        edges = np.array([0.3, 0.6, 0.8, 1.0, 1.3, 1.7, 2.5, 3.5, 4.5, 5.5, 7, 10])
        binned(ax2, np.concatenate(allx), np.concatenate(ally), INK, edges)
        binned(ax3, np.concatenate(allx), np.concatenate(allk), INK, edges)
        for a in (ax2, ax3):
            a.axhline(0, color=INK2, lw=1)
            a.set_xscale("log")
            a.set_xticks([0.5, 1, 2, 3, 5, 7])
            a.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
            a.set_ylim(-4, 8)
        style(ax, f"{b}", "combined reference SpO2 (%)", "R" if b == A.BOARDS[0] else "")
        style(ax2, f"{b}", "PI (%, log scale)", YD if b == A.BOARDS[0] else "")
        style(ax3, f"{b}", "PI (%, log scale)", YD + ", with R/r" if b == A.BOARDS[0] else "")
        ax.legend(frameon=False, fontsize=7.5, markerscale=2)
    axs2[0].legend(frameon=False, fontsize=8, markerscale=2)
    fig.suptitle("Breath-holds: R against the combined reference, high PI (29-nov) and low PI (30-nov)",
                 color=INK, fontsize=12, x=0.01, ha="left")
    fig2.suptitle("Breath-holds: SpO2 difference against R of 29-nov at the same reference level, against PI "
                  "(black: median per PI bin)", color=INK, fontsize=12, x=0.01, ha="left")
    fig3.suptitle("Same, with R divided by r (the correction for the attenuation of the regression)",
                  color=INK, fontsize=12, x=0.01, ha="left")
    save(fig, "6_breathholds_R_vs_reference.png")
    save(fig2, "7_breathholds_dSpO2_vs_PI.png")
    save(fig3, "8_breathholds_dSpO2_Rr_vs_PI.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    np.random.seed(0)
    two_hand()
    breath_holds()


if __name__ == "__main__":
    main()
