"""Scatter plots of the R curve data: reference SpO2 against R, neonates and the rest (2026-11-29).

Asked by Alex on 2026-11-29: one XY cloud for the neonates, each baby in a cold-to-warm colour by weight and
age, and one for the rest (the adult SUBJ01 and the MS100 simulator SUBJ90).

Nothing is recomputed: the windows are those of experiments/r_harmonic_ab_20261128.py (neonates) and
experiments/r_estimators_ab_20261027.py (adult, simulator): R-METHOD-2 "REG", pulse gate "G1 HR3 valid",
published, stationary, reference confidence >= 0.9, 8 s window ending at the reading.

- The neonatal figure has two panels with the same points: coloured by birth weight and by gestational age at
  birth (PulseNest has no weight of the day; values from rationale section 18).
- The reference is an integer; each point is shifted vertically by a random amount within +-0.3 so that the
  cloud shows its density. Large markers: median R per reference level with >= 10 windows.
- The second figure also carries the MS100 tables that were not swept (Masimo, Nihon-Kohden, Ohmeda), PREDICTED
  from the screen's "R Value" x 1.045 at 85/90/95/100 % (dotted, hollow markers).
- The dashed line is the shipped curve R-CURVE-STS0163-HOSPNAV-20261004.

    python experiments/r_curve_scatter_20261129.py [--sessions DIR] [--out DIR]

Outputs in --out (default captures/sessions/R_CURVE_SHAPE_20261129/, not versioned):
r_scatter_neonates.png, r_scatter_adult_simulator.png.
"""
import argparse
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                              # noqa: E402
import numpy as np                                           # noqa: E402
from matplotlib.colors import LinearSegmentedColormap       # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                    # noqa: E402

GATE, ESTIMATOR = "G1 HR3 valid", "REG"
CURVE_A, CURVE_B = 123.98, -39.13
MIN_WINDOWS = 10
JITTER, SEED = 0.3, 20261129
# subject: (birth weight kg, gestational age at birth in weeks, label of the age)
NEONATES = {"SUBJ08": (1.16, 27 + 3 / 7, "27+3"), "SUBJ12": (1.33, 28 + 4 / 7, "28+4"),
            "SUBJ11": (1.50, 30.0, "30+0"), "SUBJ09": (1.53, 26 + 1 / 7, "26+1"),
            "SUBJ14": (1.74, 35 + 1 / 7, "35+1"), "SUBJ13": (2.27, 34 + 2 / 7, "34+2"),
            "SUBJ10": (2.75, 39 + 4 / 7, "39+4")}
OTHERS = {"SUBJ01": ("Adult finger (SUBJ01), home oximeter as reference", "#1f6fb2"),
          "SUBJ90": ("MS100 simulator (SUBJ90), Nellcor table, setpoint as reference", "#c8501e")}
# MS100 "R Value" read off the screen on 2026-11-28 (docs/spo2_r_curves.md); not measured with the library:
# predicted as screen R x 1.045, the factor measured with the Nellcor table only.
MS100_LEVELS, LIB_OVER_SCREEN = (85, 90, 95, 100), 1.045
MS100_OTHER_TABLES = {"Masimo": ((0.94, 0.81, 0.66, 0.48), "#2e8b57"),
                      "Nihon-Kohden": ((0.96, 0.82, 0.66, 0.49), "#7a4fb5"),
                      "Ohmeda": ((1.01, 0.86, 0.69, 0.50), "#8a6d1a")}
COLD_WARM =LinearSegmentedColormap.from_list(
    "cold_warm", ["#1b3fa0", "#2b8fd6", "#1fa89a", "#7d8b2e", "#e0982a", "#de5a2a", "#b3121f"])
INK, MUTED, GRID = "#1a1a1a", "#666666", "#e3e3e3"


def load(path, subjects):
    out = {s: ([], []) for s in subjects}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if (r["subject"] in out and r["gate"] == GATE and r["estimator"] == ESTIMATOR
                    and r["published"] == "1" and r["stationary"] == "1" and r["r_med"] not in ("", "nan")):
                out[r["subject"]][0].append(float(r["r_med"]))
                out[r["subject"]][1].append(round(float(r["ref"])))
    return {s: (np.array(v[0]), np.array(v[1], int)) for s, v in out.items()}


def cloud(ax, r, ref, color, rng, label):
    ax.scatter(r, ref + rng.uniform(-JITTER, JITTER, len(ref)), s=7, color=color, alpha=0.28, linewidths=0,
               rasterized=True)
    levels = [k for k in np.unique(ref) if (ref == k).sum() >= MIN_WINDOWS]
    med = [np.median(r[ref == k]) for k in levels]
    ax.plot(med, levels, "-", color=color, lw=1.2, alpha=0.9)
    ax.scatter(med, levels, s=46, color=color, edgecolors="white", linewidths=1.2, zorder=3, label=label)


def dress(ax, xlim, ylim, title):
    x = np.array(xlim)
    ax.plot(x, CURVE_A + CURVE_B * x, "--", color=INK, lw=1.2, zorder=2, label="Shipped curve: 123.98 - 39.13 R")
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xlabel("R (R-METHOD-2, median of the 8 s window)", color=INK)
    ax.set_ylabel("Reference SpO2 (%)", color=INK)
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessions", default=B.SESSIONS_DIR)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    out_dir = args.out or os.path.join(args.sessions, "R_CURVE_SHAPE_20261129")
    os.makedirs(out_dir, exist_ok=True)

    # ------------------------------------------------------------------ neonates
    neo = load(os.path.join(args.sessions, "R_HARMONIC_AB_20261128", "ab_windows.csv"), NEONATES)
    fig, axes = plt.subplots(1, 2, figsize=(15, 7), sharey=True)
    panels = (("birth weight", 0, lambda v: f"{v[0]:.2f} kg"), ("gestational age at birth", 1, lambda v: f"{v[2]} wk"))
    for ax, (what, idx, fmt) in zip(axes, panels):
        rng = np.random.default_rng(SEED)
        order = sorted(NEONATES, key=lambda s: NEONATES[s][idx])
        for rank, s in enumerate(order):
            r, ref = neo[s]
            c = COLD_WARM(rank / (len(order) - 1))      # by rank: the values cluster at the low end
            note = ", motion" if s == "SUBJ10" else ""
            cloud(ax, r, ref, c, rng, f"{s}  {fmt(NEONATES[s])}  ({len(r)} windows{note})")
        dress(ax, (0.45, 1.05), (83, 101), f"Coloured by rank of {what}: cold = lowest, warm = highest")
        ax.legend(loc="lower left", fontsize=8.5, frameon=True, facecolor="white", edgecolor="none",
                  framealpha=0.9, title=f"Ordered by {what}", title_fontsize=9)
    axes[1].set_ylabel("")
    fig.suptitle("Neonatal foot: reference SpO2 (bedside monitor) against R. Seven babies, HOSPNAV campaigns",
                 x=0.01, ha="left", fontsize=13, color=INK)
    fig.text(0.01, 0.01, "Points: stationary windows under the pulse gate, shifted vertically within +-0.3 to show "
             "density. Large markers: median R per level (>= 10 windows).", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    p1 = os.path.join(out_dir, "r_scatter_neonates.png")
    fig.savefig(p1, dpi=130)
    plt.close(fig)

    # ------------------------------------------------------------------ adult and simulator
    oth = load(os.path.join(args.sessions, "R_ESTIMATORS_AB_20261027", "ab_windows.csv"), OTHERS)
    fig, ax = plt.subplots(figsize=(9.5, 7))
    rng = np.random.default_rng(SEED)
    for s, (label, color) in OTHERS.items():
        r, ref = oth[s]
        cloud(ax, r, ref, color, rng, f"{label}  ({len(r)} windows)")
    for name, (screen_r, color) in MS100_OTHER_TABLES.items():
        ax.plot(LIB_OVER_SCREEN * np.array(screen_r), MS100_LEVELS, ":", color=color, lw=1.6, marker="o", ms=6,
                mfc="white", mew=1.4, zorder=3, label=f"MS100 {name} table, PREDICTED (screen R x {LIB_OVER_SCREEN})")
    dress(ax, (0.40, 1.30), (69, 101.5), "")
    ax.legend(loc="lower left", fontsize=8.5, frameon=False)
    fig.suptitle("Not neonates: adult finger and MS100 simulator, same probe model", x=0.015, ha="left",
                 fontsize=13, color=INK)
    fig.text(0.015, 0.01, "Same windows and markers as the neonatal figure; note the wider axes. Simulator level "
             "100 %: the library clamps, R still plotted.", fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    p2 = os.path.join(out_dir, "r_scatter_adult_simulator.png")
    fig.savefig(p2, dpi=130)
    plt.close(fig)
    for s in list(neo) + list(oth):
        d = neo.get(s) or oth.get(s)
        print(f"{s}: {len(d[0])} windows, R {d[0].min():.3f}-{d[0].max():.3f}, ref {d[1].min()}-{d[1].max()}")
    print(p1)
    print(p2)


if __name__ == "__main__":
    main()
