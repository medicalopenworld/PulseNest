"""r of the R-METHOD-2 regression against PI, coloured by SpO2, for each neonate measured at the hospital (2026-12-01).

Why this exists
---------------
The adult tests of 2026-11-30 / 12-01 (docs/two_hand_crossover_20261130.md,
docs/low_perfusion_estimator_and_delay_20261201.md) found that r falls and the reading rises as the finger's PI
goes below 1 %. Alex asked for the same picture (r against PI, colour = SpO2 on the library curve, not clamped)
for every neonate of the HOSPNAV campaigns, to see where the babies sit on it.

Where the signals come from: SUBJ12-SUBJ14 (2026-11-25, fw 0.32 / lib 0.124b) from the board's own columns;
SUBJ08-SUBJ11 (fw 0.15 / 0.22: no r column, or an older PI) from their replays through lib 0.120 fed with the
recorded OT (`derived/replay_lib0.120_inputot`); a session without that replay is left out and named. Only
seconds with the probe applied (ProbeState 2) count. The last panel is the adult crossover session, for scale.

    python experiments/neonates_r_vs_pi_20261201.py

Output: captures/sessions/NEONATES_R_VS_PI_20261201/ (figure, 1 s medians cached per subject; not versioned).
"""
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                  # noqa: E402

SUBJECTS = ("SUBJ08", "SUBJ09", "SUBJ10", "SUBJ11", "SUBJ12", "SUBJ13", "SUBJ14")
REPLAY = "replay_lib0.120_inputot"
OUT = os.path.join(B.SESSIONS_DIR, "NEONATES_R_VS_PI_20261201")
ADULT = os.path.join(B.SESSIONS_DIR, "SUBJ01", "SUBJ01_BIAS_ANALYSIS", "20261130", "figs_crossover", "crossover_1s.npz")
CURVE_A, CURVE_B = 123.98, 39.13
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def one_second(b):
    """1 s medians of PI, r and R over the seconds where the probe is applied throughout."""
    t = b["t"] / 1e6
    g = np.arange(t[0], t[-1], 1.0)
    lo, hi = np.searchsorted(t, g), np.searchsorted(t, g + 1.0)
    out = []
    for a, z in zip(lo, hi):
        if z - a < 50 or not np.all(b["ps"][a:z] == 2):
            continue
        row = [np.nanmedian(b[q][a:z]) if np.isfinite(b[q][a:z]).any() else np.nan
               for q in ("pi", "r_method2_reg_corr", "r")]
        if np.all(np.isfinite(row)):
            out.append(row)
    return np.array(out).reshape(-1, 3)


def load(subj):
    cache = os.path.join(OUT, f"{subj}_1s.npy")
    if os.path.exists(cache):
        return np.load(cache)
    parts = []
    for d in sorted(glob.glob(os.path.join(B.SESSIONS_DIR, subj, f"{subj}_HOSPNAV_*"))):
        if not glob.glob(os.path.join(d, "*_p[0-9][0-9].csv")):
            continue
        with open(glob.glob(os.path.join(d, "*_p01.csv"))[0], encoding="utf-8") as f:
            header = next(ln for ln in f if ln.startswith("LED2,"))
        live = "R_METHOD2_REG_CORR" in header and subj in ("SUBJ12", "SUBJ13", "SUBJ14")
        if not live and not os.path.isdir(os.path.join(d, "derived", REPLAY)):
            print(f"  {os.path.basename(d)}: no {REPLAY}, left out")
            continue
        try:
            b, _ = B.parse_board_session(d, None if live else REPLAY)
        except (ValueError, FileNotFoundError) as e:
            print(f"  {os.path.basename(d)}: left out ({e})")
            continue
        x = one_second(b)
        print(f"  {os.path.basename(d)}: {len(x)} s applied ({'board' if live else REPLAY})")
        parts.append(x)
    a = np.concatenate(parts) if parts else np.zeros((0, 3))
    np.save(cache, a)
    return a


def main():
    os.makedirs(OUT, exist_ok=True)
    data = {}
    for s in SUBJECTS:
        print(s)
        data[s] = load(s)
    z = np.load(ADULT)
    probes = sorted({k.split("|")[0] for k in z.files if "|" in k})
    ad = np.concatenate([np.column_stack([z[f"{p}|pi"], z[f"{p}|r_method2_reg_corr"], z[f"{p}|r"]]) for p in probes])
    data["Adult SUBJ01, crossover test (4 probes)"] = ad[np.all(np.isfinite(ad), axis=1)]

    print("\nPER SUBJECT: seconds | PI p5 / p50 / p95 | r p1 / p5 / p50 | % of seconds with PI < 1 %, PI < 0.5 %, "
          "r < 0.95, r < 0.8 | SpO2 on the curve p5 / p50 / p95")
    for s, a in data.items():
        if not len(a):
            print(f"  {s}: no data")
            continue
        pi, r, sp = a[:, 0], a[:, 1], CURVE_A - CURVE_B * a[:, 2]
        print(f"  {s}: {len(a)} | {np.percentile(pi, 5):.2f} / {np.median(pi):.2f} / {np.percentile(pi, 95):.2f} | "
              f"{np.percentile(r, 1):.3f} / {np.percentile(r, 5):.3f} / {np.median(r):.3f} | "
              f"{100 * np.mean(pi < 1):.1f}, {100 * np.mean(pi < 0.5):.1f}, {100 * np.mean(r < 0.95):.1f}, "
              f"{100 * np.mean(r < 0.8):.1f} | {np.percentile(sp, 5):.1f} / {np.median(sp):.1f} / {np.percentile(sp, 95):.1f}")
        for lo, hi in ((0.0, 0.5), (0.5, 1.0), (1.0, 2.0), (2.0, 100.0)):
            m = (pi >= lo) & (pi < hi)
            if m.sum() >= 20:
                print(f"      PI {lo:g}-{hi:g} %: {int(m.sum())} s, r median {np.median(r[m]):.3f}, p5 {np.percentile(r[m], 5):.3f}, "
                      f"SpO2 on the curve median {np.median(sp[m]):.1f}")

    fig, axs = plt.subplots(2, 4, figsize=(18, 9), sharex=True, sharey=True)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("spo2", ["#184f95", "#3987e5", "#e4e3df", "#e66767", "#8f1d1d"])
    norm = matplotlib.colors.TwoSlopeNorm(vmin=85, vcenter=100, vmax=110)
    sc = None
    for ax, (s, a) in zip(axs.flat, data.items()):
        ax.set_facecolor(SURF)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for sp_ in ("top", "right"):
            ax.spines[sp_].set_visible(False)
        if len(a):
            sp = CURVE_A - CURVE_B * a[:, 2]
            o = np.argsort(np.abs(sp - 100))
            sc = ax.scatter(a[o, 0], a[o, 1], c=np.clip(sp[o], 85, 110), cmap=cmap, norm=norm, s=7, lw=0)
        ax.axhline(0.8, color=INK2, lw=0.8, ls=":")
        ax.axvline(0.5, color=INK2, lw=0.8, ls=":")
        ax.set_xscale("log")
        ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5, 10])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.set_xlim(0.05, 20)
        ax.set_ylim(-0.2, 1.03)
        ax.set_title(f"{s}  ({len(a)} s)", loc="left", fontsize=10.5, color=INK)
        ax.tick_params(colors=INK2, labelsize=9)
    for ax in axs[1]:
        ax.set_xlabel("PI (%, log scale)", color=INK2)
    for ax in axs[:, 0]:
        ax.set_ylabel("r of the regression (R_METHOD2_REG_CORR)", color=INK2)
    cb = fig.colorbar(sc, ax=axs, shrink=0.6, extend="both",
                      label="SpO2 (%) on the library curve 123.98 - 39.13 R, not clamped; scale cut at 85 and 110")
    cb.set_ticks([85, 90, 95, 100, 105, 110])
    fig.suptitle("r against PI, coloured by SpO2: the seven neonates of the HOSPNAV campaigns and the adult crossover "
                 "test (1 s medians, probe applied; dotted: r = 0.8 and PI = 0.5 %)", color=INK, fontsize=12, x=0.01, ha="left")
    fig.patch.set_facecolor(SURF)
    p = os.path.join(OUT, "neonates_r_vs_pi.png")
    fig.savefig(p, dpi=110)
    print("wrote", p)


if __name__ == "__main__":
    main()
