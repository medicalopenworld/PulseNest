"""Six-finger two-hand perfusion test of 2026-12-02 (SUBJ01): two blocks, three probes per hand.

Why this exists
---------------
docs/low_perfusion_estimator_and_delay_20261201.md section 2b: in the crossover session of 2026-11-30 the hand that
was WARMING read 2-3 points high at PI 1.5-2.7 % with r >= 0.98, and the hand that was COOLING did not. That
session could not tell the direction of the change from the hand (the right hand warmed, the left cooled, once).
This test repeats it with six probes and in both directions:
  block 1 (20:12-20:46) and block 2 (20:50-21:26), heated seed bags and ice bags, light breath-holds, no notes
  typed, no reference oximeter. Which hand warms or cools in each block is read from the PI (Alex: block 1 as on
  2026-11-30, block 2 the other way round; confirmed or not by the PI table this script prints).
Probes (Medle ST-S0163-26, lot 260521002): PPG-001 825C left index, PPG-002 87A4 left middle, PPG-003 744C left
ring, PPG-004 8850 right ring, PPG-005 7484 right middle, PPG-006 73FC right index. fw 0.34 / lib 0.124b.

Method (the one of experiments/two_hand_crossover_aligned_20261201.py, method B, fixed on 2026-12-01)
  Means over 2 min of SpO2 (library curve, not clamped) of the probe minus the mean of the other hand's probes
  over the same 2 min: D. A mean over whole breath-hold cycles does not depend on a shift between the hands.
  A window counts when the other hand is a valid reference on 90 % of it and the probe's own median r is 0.8 or
  more. D is also given with the reference shifted by the lag of the window (cross-correlation, as method A).
  Changed on seeing the data: the reference is the mean of the other hand's probes with r >= 0.99, valid with
  two of the three (with the three required, block 2 had no valid window at all and block 1 only the right hand).
  Direction of a window: PI of the next window over PI of the previous one above 1.15 (rising) or below 1/1.15.
Criterion, fixed before the session (2026-12-02): windows with own PI 1.5-2.7 % and own r >= 0.98, D on the
  hand while it warms against D on the same hand while it cools.
Block 3, criterion written before opening its data (conversation_log.md, 2026-12-02): per left-hand probe,
  baseline = median D of its initial run of valid windows with own PI above 2.7 %; D' = D - baseline (reference
  shifted by the lag). (a) "reads high at low PI" if the median D' of the windows in the criterion zone is above
  +1 point on at least two of the three probes; "does not" if below +1 on the three. (b) "direction" if, in the
  zone, the median D' with PI rising differs from the median with PI falling by more than 1 point with the same
  sign on at least two probes; "not the direction" if within 1 point on the three; not evaluable with fewer than
  two windows on either side. Also reported, without a threshold: D' against r below the zone.

    python experiments/six_finger_two_hand_20261202.py

The 1 s medians are cached in captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261202/ (not versioned), and the
figures go to its figs/ folder: block3_timeline.png, block3_before_after_cold.png, block1_right_hand.png.

Result (2026-12-02; one adult, provisional)
------
- Sequence confirmed from the PI. Block 1 as on 2026-11-30: right hand from PI 0.4-0.5 % up to 2-4 %, left from
  4-7 % down to no pulse. Block 2 the other way: left from 0.1-0.7 % up to 2-6 %, right from 1.3-2.1 % down to
  0.2 %. The breath-holds were deep (2 min means down to 85 %).
- Criterion NOT evaluable. In block 2 the right hand never was a valid reference (r below 0.99 from the start),
  so the left hand warming has no window; the left hand cooling in block 1 has one. The comparison "same hand,
  warming against cooling" has 11 windows on one side and 1 on the other.
- Block 1 reproduces 2026-11-30 on the right hand with three other finger/probe pairs: D +5 to +7 at PI 1 %
  (r 0.92-0.97), +1.5 to +3.5 at PI 1.6-1.9 % (r 0.98-0.99), +0.5 to +2 at PI 2.5-4 %. 744C, which read high on
  the right hand on 2026-11-30, is on the left hand today and agrees with its two neighbours within 1 point: the
  excess goes with the hand's state, not with that probe.
- Inside the criterion zone on the right hand of block 1, windows with PI falling read no lower than windows
  with PI rising (+4.2 against +2.1, 3 and 5 windows): no support for "it is the direction of the change".
- Block 2, right hand cooling against the left: +0.3 to +3.3 at PI 0.8-1.4 % with r 0.93-0.96 (reference shifted
  by 25-43 s); the estimator alone gives about half a point there.
- Probes of one hand: the left three agree within 1 point at PI 2-7 %; on the right, 7484 (middle) reads 1 to 4
  points above 8850 (ring) throughout both blocks. A finger-to-finger offset of the size of the effect.
- Report: docs/low_perfusion_estimator_and_delay_20261201.md section 2c.

Result of block 3 (2026-12-02; one adult, one block, provisional)
------
- As Alex described it: right hand at PI 2.5-13 % with r 0.99 or more throughout (a valid reference in every
  window but four); left hand from PI 4-8 % down in steps to 0.4-0.6 % (min 26-36) and back to 1.2-2.2 %.
- Criterion (a): "does not read high" in the zone. Median D' +0.50 (825C), -0.16 (87A4), +0.17 (744C).
- Criterion (b): within 1 point on the two probes that can be evaluated (825C falling +0.56 / rising +0.34; 744C
  +0.09 / +0.17); 87A4 has one rising window. The local slope of PI is not what matters.
- Seen in the windows, NOT in the criterion: before the deep cold (min 6-26) D' is within 1 point of zero at
  PI 1-2.7 % with r >= 0.98; after it (min 38-54), at the same PI and r, D' is +1.3 to +3.6, median +2.3 / +2.5 /
  +2.4 on the three probes. Same PI, same r, 2 points apart: the reading depends on what the finger (or the probe)
  has been through, not on PI alone. This is what 2026-11-30 showed as "the warming hand reads high".
- With the pulse weak (PI 0.4-0.7 %, r 0.83-0.97): D' -0.7 to +2.8.
- Lag of the left hand: 4-10 s with both hands warm, 15-25 s at PI 1-2.5 %, 33-54 s below 1 %.
- Report: section 2d.
"""
import os
import sys
from multiprocessing import Pool

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                  # noqa: E402
from experiments import two_hand_crossover_aligned_20261201 as A    # noqa: E402

PROBES = ("L-index 825C", "L-middle 87A4", "L-ring 744C", "R-ring 8850", "R-middle 7484", "R-index 73FC")
LEFT, RIGHT = PROBES[:3], PROBES[3:]
BLOCKS = {
    "block 1": dict(zip(PROBES, ("SUBJ01_ERRENIEGA_20261202_201157", "SUBJ01_ERRENIEGA_20261202_201159",
                                 "SUBJ01_ERRENIEGA_20261202_201201", "SUBJ01_ERRENIEGA_20261202_201203",
                                 "SUBJ01_ERRENIEGA_20261202_201205", "SUBJ01_ERRENIEGA_20261202_201208"))),
    "block 2": dict(zip(PROBES, ("SUBJ01_ERRENIEGA_20261202_205034", "SUBJ01_ERRENIEGA_20261202_205036",
                                 "SUBJ01_ERRENIEGA_20261202_205039", "SUBJ01_ERRENIEGA_20261202_205041",
                                 "SUBJ01_ERRENIEGA_20261202_205043", "SUBJ01_ERRENIEGA_20261202_205045"))),
    # Block 3 (22:51-23:46, proposed by Alex after blocks 1 and 2): right hand warm throughout (the reference),
    # left hand starts warm, is cooled, and warms again a little at the end.
    "block 3": dict(zip(PROBES, ("SUBJ01_ERRENIEGA_20261202_225058", "SUBJ01_ERRENIEGA_20261202_225100",
                                 "SUBJ01_ERRENIEGA_20261202_225102", "SUBJ01_ERRENIEGA_20261202_225104",
                                 "SUBJ01_ERRENIEGA_20261202_225107", "SUBJ01_ERRENIEGA_20261202_225109"))),
}
BASE_PI = 2.7            # block 3: a probe's baseline is its initial run of valid windows with own PI above this
CURVE_A, CURVE_B = 123.98, 39.13
REF_R_MIN, OWN_R_MIN = 0.99, 0.8
REF_MIN_PROBES = 2       # relaxed on seeing the data (see the docstring): 2 of the 3 probes of the reference hand
DIR_RATIO = 1.15         # PI of the next window / PI of the previous one: above = rising, below 1/x = falling
WIN = 120
CRIT_PI, CRIT_R = (1.5, 2.7), 0.98
KEYS = ("r", "pi", "r_method2_reg_corr")
ROOT = os.path.join(B.SESSIONS_DIR, "SUBJ01")
OUT = os.path.join(ROOT, "SUBJ01_BIAS_ANALYSIS", "20261202")


def _parse(session):
    b, _ = B.parse_board_session(os.path.join(ROOT, session))
    return session, b["t"] / 1e6, {q: b[q] for q in KEYS}


def load(block):
    """1 s medians of every probe of a block on a common grid: g (epoch s), {probe: {key: array}}."""
    os.makedirs(OUT, exist_ok=True)
    cache = os.path.join(OUT, block.replace(" ", "") + "_1s.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        return z["g"], {k: {q: z[f"{k}|{q}"] for q in KEYS} for k in PROBES}
    with Pool(6) as pool:
        parsed = {s: (t, b) for s, t, b in pool.map(_parse, BLOCKS[block].values())}
    per = {k: parsed[s] for k, s in BLOCKS[block].items()}
    g = np.arange(max(p[0][0] for p in per.values()) + 15, min(p[0][-1] for p in per.values()), 1.0)
    out = {}
    for k, (t, b) in per.items():
        out[k] = {}
        lo, hi = np.searchsorted(t, g - 0.5), np.searchsorted(t, g + 0.5)
        for q in KEYS:
            v = b[q]
            s = np.full(len(g), np.nan)
            for i, (a, z) in enumerate(zip(lo, hi)):
                x = v[a:z]
                x = x[np.isfinite(x)]
                if len(x) > 50:
                    s[i] = np.median(x)
            out[k][q] = s
    np.savez(cache, g=g, **{f"{k}|{q}": out[k][q] for k in PROBES for q in KEYS})
    return g, out


def baseline(v):
    """Shifted D of a probe's initial run of valid windows with own PI above BASE_PI (v = its rows, in order)."""
    base = []
    for r in v:
        if r[3] <= BASE_PI:
            break
        base.append(r[7])
    return base


def analyse(block):
    g, d = load(block)
    n = len(g)
    R = {k: d[k]["r"] for k in PROBES}
    P = {k: d[k]["pi"] for k in PROBES}
    C = {k: d[k]["r_method2_reg_corr"] for k in PROBES}
    S = {k: CURVE_A - CURVE_B * R[k] for k in PROBES}
    # Reference of a hand, per second: mean R of its probes with r >= REF_R_MIN, valid with REF_MIN_PROBES of them.
    hand_R, hand_ok = {}, {}
    for h, probes in (("L", LEFT), ("R", RIGHT)):
        good = np.array([C[k] >= REF_R_MIN for k in probes])
        vals = np.where(good, np.array([R[k] for k in probes]), np.nan)
        hand_ok[h] = good.sum(axis=0) >= REF_MIN_PROBES
        with np.errstate(all="ignore"):
            hand_R[h] = np.where(hand_ok[h], np.nanmean(vals, axis=0), np.nan)
    hand_S = {h: CURVE_A - CURVE_B * hand_R[h] for h in hand_R}
    other = {k: ("R" if k in LEFT else "L") for k in PROBES}

    print(f"\n================ {block}: {n} s ({n / 60:.1f} min) ================")
    print("PER 2 MIN: PI % | r | SpO2 on the library curve (mean, not clamped), per probe")
    print("            " + "  ".join(f"{k.split()[1]:^17s}" for k in PROBES))
    for a in range(0, n - WIN + 1, WIN):
        w = slice(a, a + WIN)
        print(f"  {a // 60:2d}-{(a + WIN) // 60:2d} min  " + "  ".join(
            f"{np.nanmedian(P[k][w]):5.2f} {np.nanmedian(C[k][w]):.3f} {np.nanmean(S[k][w]):5.1f}" for k in PROBES))

    print("\nD = 2 min mean SpO2 of the probe - 2 min mean of the other hand: PI | r | direction | D | D with the "
          "reference shifted by the lag")
    rows = []
    centres = np.arange(A.HALF, n - A.HALF, A.STEP)
    for k in PROBES:
        ref_r, ref_s, ref_v = hand_R[other[k]], hand_S[other[k]], hand_ok[other[k]]
        lc = [A.lag_of(ref_r[c - A.HALF:c + A.HALF], R[k][c - A.HALF:c + A.HALF]) for c in centres]
        near = np.abs(np.arange(n)[:, None] - centres[None, :]).argmin(axis=1)
        lag_s = np.array([lc[j][0] for j in near])
        pim = np.array([np.nanmedian(P[k][a:a + WIN]) for a in range(0, n - WIN + 1, WIN)])
        print(f"  {k}:")
        for i, a in enumerate(range(0, n - WIN + 1, WIN)):
            w = np.arange(a, a + WIN)
            lag = int(np.median(lag_s[w]))
            ws = w - lag
            if ws[0] < 0 or ws[-1] >= n or np.isnan(S[k][w]).any():
                continue
            if ref_v[w].mean() < 0.9 or ref_v[ws].mean() < 0.9 or np.nanmedian(C[k][w]) < OWN_R_MIN:
                continue
            pi, r = float(pim[i]), float(np.nanmedian(C[k][w]))
            lo, hi = max(i - 1, 0), min(i + 1, len(pim) - 1)
            ratio = pim[hi] / pim[lo]
            way = "rising" if ratio > DIR_RATIO else "falling" if ratio < 1 / DIR_RATIO else "steady"
            d0 = float(np.mean(S[k][w]) - np.nanmean(ref_s[w]))
            d1 = float(np.mean(S[k][w]) - np.nanmean(ref_s[ws]))
            crit = CRIT_PI[0] <= pi <= CRIT_PI[1] and r >= CRIT_R
            rows.append((block, k, a // 60, pi, r, way, d0, d1, crit, lag))
            print(f"      {a // 60:2d}-{(a + WIN) // 60:2d} min: PI {pi:4.2f} | r {r:.3f} | {way:7s} | {d0:+5.2f} | "
                  f"{d1:+5.2f} (lag {lag:+d} s)" + ("   <- criterion zone" if crit else ""))

    print("\nWITHIN A HAND: 2 min mean SpO2 of each probe - mean of the three, where the three have r >= "
          f"{REF_R_MIN} on 90 % of the window (PI of each)")
    for h, probes in (("left", LEFT), ("right", RIGHT)):
        for a in range(0, n - WIN + 1, WIN):
            w = slice(a, a + WIN)
            if min(np.mean(C[k][w] >= REF_R_MIN) for k in probes) < 0.9:
                continue
            m = np.mean([np.nanmean(S[k][w]) for k in probes])
            print(f"  {h:5s} {a // 60:2d}-{(a + WIN) // 60:2d} min (hand mean {m:5.1f}): " + "  ".join(
                f"{k.split()[1]} {np.nanmean(S[k][w]) - m:+.2f} (PI {np.nanmedian(P[k][w]):.1f})" for k in probes))
    if block == "block 3":
        print(f"\nBLOCK 3, D' = D shifted - baseline (initial run of valid windows with own PI > {BASE_PI} %)")
        for k in LEFT:
            v = [r for r in rows if r[1] == k]
            base = baseline(v)
            if not base:
                print(f"  {k}: no baseline")
                continue
            b0 = float(np.median(base))
            print(f"  {k}: baseline {b0:+.2f} over {len(base)} windows ({min(base):+.2f} to {max(base):+.2f})")
            for r in v[len(base):]:
                print(f"      {r[2]:2d} min: PI {r[3]:4.2f} | r {r[4]:.3f} | {r[5]:7s} | D' {r[7] - b0:+5.2f}"
                      + ("   <- criterion zone" if r[8] else ""))
            for way in ("falling", "rising", "steady"):
                z = [r[7] - b0 for r in v[len(base):] if r[8] and r[5] == way]
                if z:
                    print(f"      zone, PI {way}: {len(z)} windows, median D' {np.median(z):+.2f} "
                          f"({min(z):+.2f} to {max(z):+.2f})")
            z = [r[7] - b0 for r in v[len(base):] if r[8]]
            if z:
                print(f"      zone, all: {len(z)} windows, median D' {np.median(z):+.2f}")
    return rows


# ---------------------------------------------------------------------------------------------- figures
SURF, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
MARK = {0: "o", 1: "s", 2: "^"}                 # index, middle, ring of a hand
COLD = (26, 38)                                  # block 3: the left hand at PI 0.4-1 %, minutes


def _style(ax, title, xl, yl):
    ax.set_facecolor(SURF)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.set_title(title, color=INK, fontsize=11, loc="left")
    ax.set_xlabel(xl, color=INK2, fontsize=10)
    ax.set_ylabel(yl, color=INK2, fontsize=10)


def _save(fig, name):
    d = os.path.join(OUT, "figs")
    os.makedirs(d, exist_ok=True)
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    fig.savefig(os.path.join(d, name), dpi=130)
    plt.close(fig)
    print("wrote", os.path.join(d, name))


def _log_pi(ax, axis="y"):
    ticks = [0.2, 0.5, 1, 2, 5, 10]
    getattr(ax, f"set_{axis}scale")("log")
    getattr(ax, f"set_{axis}ticks")(ticks)
    getattr(ax, f"set_{axis}ticklabels")([f"{t:g}" for t in ticks])
    ax.minorticks_off()


def _smooth(x, n=15):
    """Centred running mean over n seconds that ignores NaN (display only)."""
    ok = np.isfinite(x).astype(float)
    k = np.ones(n)
    with np.errstate(all="ignore"):
        return np.convolve(np.where(np.isfinite(x), x, 0.0), k, "same") / np.convolve(ok, k, "same")


def figures(rows):
    # --- block 3: what happened, on one time axis (four panels, one y scale each)
    g, d = load("block 3")
    tm = (g - g[0]) / 60.0
    P = {k: d[k]["pi"] for k in PROBES}
    S = {k: CURVE_A - CURVE_B * d[k]["r"] for k in PROBES}
    r3 = {k: [r for r in rows if r[0] == "block 3" and r[1] == k] for k in LEFT}
    b0 = {k: float(np.median(baseline(r3[k]))) for k in LEFT}
    fig, axs = plt.subplots(4, 1, figsize=(11, 12.5), sharex=True, gridspec_kw={"height_ratios": [1, 1.1, 0.8, 1.1]})
    for hand, probes, col in (("right hand (kept warm, the reference)", RIGHT, BLUE),
                              ("left hand (ice, then rewarmed)", LEFT, ORANGE)):
        pm = np.array([_smooth(P[k]) for k in probes])
        with np.errstate(all="ignore"):
            axs[0].fill_between(tm, np.nanmin(pm, axis=0), np.nanmax(pm, axis=0), color=col, alpha=0.22, lw=0)
            axs[0].plot(tm, np.nanmedian(pm, axis=0), color=col, lw=2, label=hand)
            axs[1].plot(tm, _smooth(np.nanmean([S[k] for k in probes], axis=0), 5), color=col, lw=1.6, label=hand)
    _log_pi(axs[0])
    axs[0].axhspan(*CRIT_PI, color=GREY, alpha=0.15, lw=0)
    axs[0].text(tm[-1], CRIT_PI[1], " criterion zone", color=INK2, fontsize=8, va="top", ha="right")
    axs[1].axhline(100, color=AXIS, lw=1)
    axs[1].set_ylim(78, 108)
    for i, k in enumerate(LEFT):
        col = (BLUE, ORANGE, AQUA)[i]
        t = [r[2] + 1 for r in r3[k]]
        axs[2].plot(t, [r[9] for r in r3[k]], color=col, lw=1.2, marker=MARK[i], ms=5, label=k)
        axs[3].plot(t, [r[7] - b0[k] for r in r3[k]], color=col, lw=1.2, marker=MARK[i], ms=6, label=k)
    axs[3].axhline(0, color=AXIS, lw=1)
    for ax in axs:
        ax.axvspan(*COLD, color=GREY, alpha=0.12, lw=0)
    axs[3].text(sum(COLD) / 2, axs[3].get_ylim()[1], "deep cold", color=INK2, fontsize=9, ha="center", va="top")
    _style(axs[0], "PI of each hand (median of three probes, band = range)", "", "PI, %")
    _style(axs[1], "SpO2 of each hand, library curve, not clamped", "", "SpO2, %")
    _style(axs[2], "Lag of each left-hand probe behind the right hand", "", "seconds")
    _style(axs[3], "Left-hand probe minus right hand, baseline and lag removed (2 min means)",
           "minutes from the start of block 3 (2026-12-02 22:51)", "points of SpO2")
    for ax in (axs[0], axs[2]):                  # one legend per pair of panels, on the title line, off the data
        ax.legend(frameon=False, fontsize=9, labelcolor=INK2, loc="lower right", bbox_to_anchor=(1.0, 0.99), ncol=3)
    _save(fig, "block3_timeline.png")

    # --- block 3: the same PI before and after the deep cold
    fig, ax = plt.subplots(figsize=(9.5, 6.2))
    ax.axvspan(*CRIT_PI, color=GREY, alpha=0.15, lw=0)
    ax.axhline(0, color=AXIS, lw=1)
    groups = (("before the deep cold (min 6-26)", BLUE, lambda r: r[2] < COLD[0]),
              ("after it (min 38-54)", ORANGE, lambda r: r[2] >= COLD[1]),
              ("during it (pulse weak)", GREY, lambda r: COLD[0] <= r[2] < COLD[1]))
    for label, col, sel in groups:
        for i, k in enumerate(LEFT):
            v = [r for r in r3[k][len(baseline(r3[k])):] if sel(r)]
            hi = [r for r in v if r[4] >= CRIT_R]
            lo = [r for r in v if r[4] < CRIT_R]
            ax.scatter([r[3] for r in hi], [r[7] - b0[k] for r in hi], s=70, marker=MARK[i], color=col,
                       edgecolor=SURF, lw=1.2, zorder=3)
            ax.scatter([r[3] for r in lo], [r[7] - b0[k] for r in lo], s=70, marker=MARK[i], facecolor=SURF,
                       edgecolor=col, lw=1.6, zorder=3)
    _log_pi(ax, "x")
    ax.set_xlim(0.35, 6)
    h = [plt.Line2D([], [], ls="", marker="o", color=c, ms=8, label=lab) for lab, c, _ in groups]
    h += [plt.Line2D([], [], ls="", marker=MARK[i], color=INK2, ms=8, label=k) for i, k in enumerate(LEFT)]
    h += [plt.Line2D([], [], ls="", marker="o", mfc=SURF, mec=INK2, mew=1.6, ms=8, label=f"r below {CRIT_R}")]
    ax.legend(handles=h, frameon=False, fontsize=9, labelcolor=INK2, loc="upper right")
    ax.text(CRIT_PI[0] * 1.02, ax.get_ylim()[0], "criterion zone", color=INK2, fontsize=8, va="bottom")
    _style(ax, "Block 3: same finger, same PI, about 2.4 points higher after the deep cold",
           "PI of the left-hand probe in the window, % (log scale)",
           "probe minus right hand, baseline and lag removed, points of SpO2")
    _save(fig, "block3_before_after_cold.png")

    # --- block 1: the right hand warming from cold, against its own PI (no baseline in this block)
    fig, ax = plt.subplots(figsize=(9.5, 6.2))
    ax.axvspan(*CRIT_PI, color=GREY, alpha=0.15, lw=0)
    ax.axhline(0, color=AXIS, lw=1)
    for i, k in enumerate(RIGHT):
        col = (BLUE, ORANGE, AQUA)[i]
        v = [r for r in rows if r[0] == "block 1" and r[1] == k]
        hi = [r for r in v if r[4] >= CRIT_R]
        lo = [r for r in v if r[4] < CRIT_R]
        ax.scatter([r[3] for r in hi], [r[7] for r in hi], s=70, marker=MARK[i], color=col, edgecolor=SURF, lw=1.2,
                   zorder=3, label=k)
        ax.scatter([r[3] for r in lo], [r[7] for r in lo], s=70, marker=MARK[i], facecolor=SURF, edgecolor=col,
                   lw=1.6, zorder=3)
    _log_pi(ax, "x")
    ax.set_xlim(0.8, 5)
    h, _ = ax.get_legend_handles_labels()
    h += [plt.Line2D([], [], ls="", marker="o", mfc=SURF, mec=INK2, mew=1.6, ms=8, label=f"r below {CRIT_R}")]
    ax.legend(handles=h, frameon=False, fontsize=9, labelcolor=INK2, loc="upper right")
    ax.text(CRIT_PI[0] * 1.02, ax.get_ylim()[0], "criterion zone", color=INK2, fontsize=8, va="bottom")
    _style(ax, "Block 1: right hand coming out of the cold, against its own PI (2 min windows)",
           "PI of the right-hand probe in the window, % (log scale)",
           "probe minus left hand, lag removed, points of SpO2 (no baseline)")
    _save(fig, "block1_right_hand.png")


def main():
    rows = [r for block in BLOCKS for r in analyse(block)]
    figures(rows)
    print(f"\n================ CRITERION: own PI {CRIT_PI[0]}-{CRIT_PI[1]} %, own r >= {CRIT_R} ================")
    for block in BLOCKS:
        for hand, probes in (("left", LEFT), ("right", RIGHT)):
            for way in ("rising", "falling", "steady"):
                v = [r for r in rows if r[0] == block and r[1] in probes and r[5] == way and r[8]]
                if v:
                    d0, d1 = [r[6] for r in v], [r[7] for r in v]
                    print(f"  {block}, {hand} hand, PI {way:7s}: {len(v):2d} windows, D median {np.median(d0):+.2f} "
                          f"(range {min(d0):+.2f} to {max(d0):+.2f}); shifted {np.median(d1):+.2f} "
                          f"({min(d1):+.2f} to {max(d1):+.2f})")


if __name__ == "__main__":
    main()
