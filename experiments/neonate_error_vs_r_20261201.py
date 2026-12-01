"""Does a neonate read higher against its monitor when the regression's r is low? SUBJ14 (and SUBJ13), 2026-12-01.

Why this exists
---------------
experiments/pulse_noise_mix_20261201.py: with real noise R-METHOD-2 reads high as a function of its own
correlation r (about +0.5 point at r 0.95, +1 at 0.90, +2 at 0.83). experiments/neonates_r_vs_pi_20261201.py:
SUBJ14 spends 64 % of its time at PI below 1 % with a median r of 0.90 there. SUBJ14 has a reference monitor
(Mindray N17, Nellcor module, read by VideoNest), so the prediction can be checked on a neonate without a new
session. SUBJ13 (PI low, r 0.98) and SUBJ12 (PI normal) are the comparison.

Data: the pairs of the 2026-11-25 campaign (tools/spo2_bias_analysis.py, 8 s window ending at each monitor
reading; captures/sessions/BIAS_ANALYSIS_20261125/spo2_bias/pairs.csv), usable pairs. Our SpO2 is recomputed
from the window's median R on the library curve, NOT clamped at 100 (the published one is).

Criterion, fixed before looking:
  - at a fixed monitor reading (so the form of the curve does not enter), E = our SpO2 at r < 0.90 minus our SpO2
    at r >= 0.95, pooled over the monitor levels that have at least 15 pairs in each group (weighted by the
    smaller group); "the effect is there" if E >= 0.5 point and its 2.5-97.5 % interval (resampling pairs within
    level and group) excludes 0; "not there" if the interval lies below 0.5;
  - E is compared with what the mix predicts for the two groups' median r.
Known limit, stated beforehand: the monitor stops at 100, so at a reading of 100 the truth may be anything the
monitor rounds to 100; levels 100 and below are given separately.

    python experiments/neonate_error_vs_r_20261201.py

Output: captures/sessions/NEONATES_R_VS_PI_20261201/neonate_error_vs_r.png (not versioned).

Result (2026-12-01; investigation in progress, provisional: one neonate)
------
- SUBJ14: THE EFFECT IS THERE. At the same monitor reading (levels 95, 97, 98), our SpO2 at r < 0.90 (median r
  0.867) is +1.98 points [+1.48, +2.62] above our SpO2 at r >= 0.95 (median 0.956). It grades with r at every
  level from 95 to 100: +1.8 to +2.8 at r 0.80-0.85, +1.6 to +1.9 at 0.85-0.90, +0.1 to +1.2 at 0.90-0.95, about 0
  at 0.95-0.98. The mix predicts +0.87 for those two r: the neonate shows about twice that.
- No second site and no delay between sites enters here (one probe against one monitor at fixed monitor level),
  so the delay that clouds the adult two-hand comparison does not explain this.
- Low r in SUBJ14 goes with low PI only weakly (Spearman 0.42; PI median 0.63 % at r 0.80-0.85 against 0.74 % at
  r 0.95-0.98): within this baby r, not PI, is what orders the excess.
- SUBJ13 and SUBJ12 have no pairs with r < 0.90: not evaluable. Where their r dips a little the sign is not the
  same: SUBJ12 reads LOWER at r 0.95-0.98 than at r >= 0.98 (-5 to -8 against -4), at PI 1.6-1.9 %. A guess, not
  measured: noise that is correlated between the channels (movement) pulls R towards 1, the opposite of the
  dilution by uncorrelated noise at a weak pulse.
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                  # noqa: E402

PAIRS = os.path.join(B.SESSIONS_DIR, "BIAS_ANALYSIS_20261125", "spo2_bias", "pairs.csv")
MIX = os.path.join(B.SESSIONS_DIR, "PULSE_NOISE_MIX_20261201", "summary.csv")
OUT = os.path.join(B.SESSIONS_DIR, "NEONATES_R_VS_PI_20261201")
CURVE_A, CURVE_B = 123.98, 39.13
R_LOW, R_HIGH, MIN_PAIRS, EFFECT_MIN = 0.90, 0.95, 15, 0.5
BINS = ((0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.98), (0.98, 1.01))
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def mix_curve():
    """Excess (points) against r from the mix, noise as recorded, mean of the two noise sources."""
    with open(MIX, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["condition"].endswith("x1")]
    r = np.array([float(x["r_median"]) for x in rows])
    e = np.array([float(x["dSpO2_points"]) for x in rows])
    o = np.argsort(r)
    return r[o], e[o]


def load(subj):
    with open(PAIRS, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["subject"] == subj and r["usable"] == "1"
                and r["r_med"] not in ("", "nan") and r["r_method2_reg_corr_med"] not in ("", "nan")]
    a = np.array([[float(r["ref_spo2"]), float(r["r_med"]), float(r["r_method2_reg_corr_med"]), float(r["pi_med"])]
                  for r in rows])
    return {"ref": a[:, 0], "ours": CURVE_A - CURVE_B * a[:, 1], "r": a[:, 2], "pi": a[:, 3]}


def effect(d, rng=None, levels=None):
    """E pooled over monitor levels; with rng, one bootstrap draw."""
    num = den = 0.0
    used = []
    for lv in (levels if levels is not None else np.unique(d["ref"])):
        m = d["ref"] == lv
        lo, hi = d["ours"][m & (d["r"] < R_LOW)], d["ours"][m & (d["r"] >= R_HIGH)]
        if len(lo) < MIN_PAIRS or len(hi) < MIN_PAIRS:
            continue
        if rng is not None:
            lo, hi = rng.choice(lo, len(lo)), rng.choice(hi, len(hi))
        w = min(len(lo), len(hi))
        num += w * (np.median(lo) - np.median(hi))
        den += w
        used.append(int(lv))
    return (num / den if den else np.nan), used


def main():
    os.makedirs(OUT, exist_ok=True)
    mr, me = mix_curve()
    pred = lambda r: float(np.interp(r, mr, me))           # noqa: E731
    rng = np.random.default_rng(0)
    fig, axs = plt.subplots(1, 3, figsize=(16, 5.2), sharey=True)
    for ax, subj in zip(axs, ("SUBJ14", "SUBJ13", "SUBJ12")):
        d = load(subj)
        print(f"\n{subj}: {len(d['ref'])} usable pairs; monitor median {np.median(d['ref']):.0f} "
              f"[{d['ref'].min():.0f}-{d['ref'].max():.0f}]; PI median {np.median(d['pi']):.2f} %; r median "
              f"{np.median(d['r']):.3f}; pairs with r < {R_LOW}: {int((d['r'] < R_LOW).sum())}, r >= {R_HIGH}: "
              f"{int((d['r'] >= R_HIGH).sum())}")
        print("  monitor level: n | ours - monitor, median, by r bin  " + "  ".join(f"[{a:.2f},{b:.2f})" for a, b in BINS))
        for lv in np.unique(d["ref"]):
            m = d["ref"] == lv
            if m.sum() < 30:
                continue
            cells = []
            for a, b in BINS:
                k = m & (d["r"] >= a) & (d["r"] < b)
                cells.append(f"{np.median(d['ours'][k] - lv):+5.1f} ({int(k.sum()):3d})" if k.sum() >= 8 else "     .     ")
            print(f"  {lv:5.0f}: {int(m.sum()):4d} | " + "  ".join(cells))
        for label, levels in (("all levels", None), ("monitor below 100 only", [x for x in np.unique(d["ref"]) if x < 100]),
                              ("monitor at 100 only", [100.0])):
            e, used = effect(d, levels=levels)
            if not used:
                print(f"  E ({label}): not evaluable (no level with {MIN_PAIRS} pairs in each group)")
                continue
            boot = np.array([effect(d, rng, levels)[0] for _ in range(2000)])
            lo, hi = np.nanpercentile(boot, [2.5, 97.5])
            sel = np.isin(d["ref"], used)
            r_lo, r_hi = np.median(d["r"][sel & (d["r"] < R_LOW)]), np.median(d["r"][sel & (d["r"] >= R_HIGH)])
            verdict = ("THE EFFECT IS THERE" if e >= EFFECT_MIN and lo > 0 else
                       "not there" if hi < EFFECT_MIN else "not decided")
            print(f"  E ({label}; levels {used}): {e:+.2f} points [{lo:+.2f}, {hi:+.2f}]; r {r_lo:.3f} against {r_hi:.3f}; "
                  f"the mix predicts {pred(r_lo) - pred(r_hi):+.2f} -> {verdict}")

        # figure: ours - monitor against r, one line per monitor level (median per r bin), and the mix's curve
        ax.set_facecolor(SURF)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.scatter(d["r"], d["ours"] - d["ref"], s=6, color=INK2, alpha=0.15, lw=0)
        cols = {96.0: "#86b6ef", 97.0: "#5598e7", 98.0: "#2a78d6", 99.0: "#1c5cab", 100.0: "#0d366b"}
        for lv, col in cols.items():
            m = d["ref"] == lv
            xs, ys = [], []
            for a, b in BINS:
                k = m & (d["r"] >= a) & (d["r"] < b)
                if k.sum() >= 8:
                    xs.append(np.median(d["r"][k]))
                    ys.append(np.median(d["ours"][k] - lv))
            if len(xs) >= 2:
                ax.plot(xs, ys, "-o", color=col, lw=2, ms=6, mec=SURF, mew=1.2, label=f"monitor {lv:.0f} %")
        rr = np.linspace(0.74, 0.995, 60)
        ax.plot(rr, [pred(x) for x in rr], "--", color="#eb6834", lw=2, label="shape the mix predicts (offset free)")
        ax.axhline(0, color=INK2, lw=1)
        ax.set_xlim(0.55, 1.005)
        ax.set_ylim(-8, 8)
        ax.set_title(f"{subj}  ({len(d['ref'])} pairs, PI median {np.median(d['pi']):.2f} %)", loc="left", fontsize=11, color=INK)
        ax.set_xlabel("r of the regression, median of the 8 s window", color=INK2)
        ax.tick_params(colors=INK2, labelsize=9)
        ax.legend(frameon=False, fontsize=8, loc="lower left")
    axs[0].set_ylabel("our SpO2 (curve, not clamped) - monitor (points)", color=INK2)
    fig.suptitle("Neonates of 2026-11-25: reading against the monitor as the regression's r falls "
                 "(lines: median per r bin at one monitor level)", x=0.01, ha="left", fontsize=12, color=INK)
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    p = os.path.join(OUT, "neonate_error_vs_r.png")
    fig.savefig(p, dpi=120)
    print("wrote", p)


if __name__ == "__main__":
    main()
