"""Two-hand crossover perfusion test of 2026-11-30, 22:41-23:09 (SUBJ01): each hand goes through cold and warm.

Why this exists
---------------
The first two-hand test (docs/two_hand_perfusion_20261130.md) was not evaluable: the cold hand never warmed, so
the offset of each probe on its finger could not be told from the effect of the cold. Alex proposed a crossover:
the probes stay on their fingers (left middle PPG-001 / 825C, left ring PPG-002 / 87A4, right ring PPG-003 / 744C,
right middle PPG-004 / 8850) while the hands change temperature. As done (Alex): left hand cooled with ice bags,
right hand warmed with a heated seed bag, short breath-holds; stopped when the left hand was too cold to type.
fw 0.34 / lib 0.124b. No notes typed, no reference oximeter.

Criterion, fixed before the session (shown to Alex):
  - per probe, D = SpO2 of the probe - mean SpO2 of the two probes of the other hand (library curve, not clamped),
    against the probe's own PI;
  - "cold" if, on the two probes of one hand, D changes by more than 1 point between PI < 1 % and PI > 2.5 %
    (at least 60 s in each state); "probe" if D does not change.
Added on seeing the data: D is also given only where the other hand is a valid reference (both its probes with
r >= 0.99), because each hand lost its pulse at one end of the session (r near 0, R near 0, "SpO2" above 110) and
is no reference there; and with R divided by r. Alex made breath-holds throughout, so there are no quiet minutes.

    python experiments/two_hand_crossover_20261130.py

Figures go to captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261130/figs_crossover/ (not versioned). The 1 s
medians are cached next to them (crossover_1s.npz).

Result (2026-11-30; investigation in progress, provisional)
------
- Criterion: "cold" on both hands. With a valid reference, D falls as the probe's own PI rises on the four
  probes: from the bins of 0.5-1 % to the highest bin, 4.1-4.3 points on 825C, 1.3-3.4 on 87A4, 3.5-4.1 on 744C,
  1.9-3.3 on 8850. The probe never left its finger: it follows the PI, not the probe.
- At similar PI the right-hand probes read 2-3 points higher than the left-hand ones (probe, finger or hand).
- R / r does not remove it in general. Estimator or physiology of the cold finger: not separated here.
- Without a pulse the library withheld SpO2 (hold reason 4); with a weak pulse (PI 0.4-1.2 %) it published.
- Report: docs/two_hand_crossover_20261130.md.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                  # noqa: E402

SESSIONS = {"L-middle 825C": "SUBJ01_ERRENIEGA_20261130_224129", "L-ring 87A4": "SUBJ01_ERRENIEGA_20261130_224130",
            "R-ring 744C": "SUBJ01_ERRENIEGA_20261130_224133", "R-middle 8850": "SUBJ01_ERRENIEGA_20261130_224135"}
LEFT, RIGHT = ("L-middle 825C", "L-ring 87A4"), ("R-ring 744C", "R-middle 8850")
CURVE_A, CURVE_B = 123.98, 39.13
PI_LOW, PI_HIGH, MIN_S, CHANGE_MIN = 1.0, 2.5, 60, 1.0
REF_R_MIN = 0.99
OUT = os.path.join(B.SESSIONS_DIR, "SUBJ01", "SUBJ01_BIAS_ANALYSIS", "20261130", "figs_crossover")
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
# left hand = orange / red, right hand = blue / aqua (fixed per probe; the hands change temperature in this test)
COL = {"L-middle 825C": "#eb6834", "L-ring 87A4": "#e34948", "R-ring 744C": "#2a78d6", "R-middle 8850": "#1baf7a"}
KEYS = ("r", "pi", "r_method2_reg_corr")


def load():
    cache = os.path.join(OUT, "crossover_1s.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        return z["g"], {k: {q: z[f"{k}|{q}"] for q in KEYS} for k in SESSIONS}
    root = os.path.join(B.SESSIONS_DIR, "SUBJ01")
    per = {}
    for k, s in SESSIONS.items():
        b, _ = B.parse_board_session(os.path.join(root, s))
        per[k] = (b["t"] / 1e6, b)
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
    np.savez(cache, g=g, **{f"{k}|{q}": out[k][q] for k in SESSIONS for q in KEYS})
    return g, out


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


def save(fig, name):
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    p = os.path.join(OUT, name)
    fig.savefig(p, dpi=120)
    plt.close(fig)
    print("wrote", p)


def main():
    os.makedirs(OUT, exist_ok=True)
    g, d = load()
    tm = (g - g[0]) / 60.0
    R = {k: d[k]["r"] for k in SESSIONS}
    P = {k: d[k]["pi"] for k in SESSIONS}
    C = {k: d[k]["r_method2_reg_corr"] for k in SESSIONS}
    S = {k: CURVE_A - CURVE_B * R[k] for k in SESSIONS}
    hand_R = {"L": np.nanmean([R[k] for k in LEFT], axis=0), "R": np.nanmean([R[k] for k in RIGHT], axis=0)}
    other = {k: ("R" if k in LEFT else "L") for k in SESSIONS}
    D = {k: S[k] - (CURVE_A - CURVE_B * hand_R[other[k]]) for k in SESSIONS}
    hand_ok = {"L": np.all([C[k] >= REF_R_MIN for k in LEFT], axis=0),
               "R": np.all([C[k] >= REF_R_MIN for k in RIGHT], axis=0)}
    refok = {k: hand_ok[other[k]] for k in SESSIONS}
    Dr = {k: (CURVE_A - CURVE_B * R[k] / C[k]) - (CURVE_A - CURVE_B * hand_R[other[k]]) for k in SESSIONS}

    print(f"session: {len(g)} s ({tm[-1]:.1f} min)")
    print("\nPER 2 MIN: PI % | r | SpO2 on the library curve (not clamped), per probe")
    for a in range(0, int(tm[-1]) + 1, 2):
        m = (tm >= a) & (tm < a + 2)
        print(f"  {a:2d}-{a + 2:2d} min  " + "  ".join(
            f"{k.split()[1]} {np.nanmedian(P[k][m]):4.2f} {np.nanmedian(C[k][m]):.3f} {np.nanmedian(S[k][m]):5.1f}"
            for k in SESSIONS))

    print(f"\nCRITERION: D = SpO2 probe - mean SpO2 of the other hand, at own PI < {PI_LOW} % and > {PI_HIGH} %")
    verdict = {}
    for label, mask_of in (("every instant", lambda k: np.ones(len(g), bool)),
                           ("other hand a valid reference (r >= 0.99 on both its probes)", lambda k: refok[k])):
        print(f"  {label}:")
        for k in SESSIONS:
            ok = np.isfinite(D[k]) & np.isfinite(P[k]) & mask_of(k)
            lo, hi = ok & (P[k] < PI_LOW), ok & (P[k] > PI_HIGH)
            if lo.sum() >= MIN_S and hi.sum() >= MIN_S:
                ch = float(np.median(D[k][lo]) - np.median(D[k][hi]))
                txt = (f"D {np.median(D[k][lo]):+.2f} at low PI ({int(lo.sum())} s, r {np.nanmedian(C[k][lo]):.3f}), "
                       f"{np.median(D[k][hi]):+.2f} at high PI ({int(hi.sum())} s) -> change {ch:+.2f}")
                verdict.setdefault(label, {})[k] = ch
            else:
                txt = f"not evaluable: {int(lo.sum())} s at low PI, {int(hi.sum())} s at high PI"
            print(f"    {k}: {txt}")
    for label, v in verdict.items():
        for hand, probes in (("left", LEFT), ("right", RIGHT)):
            if all(p in v for p in probes):
                both = all(abs(v[p]) > CHANGE_MIN for p in probes)
                print(f"  {label}, {hand} hand: " + ("COLD (both probes change more than 1 point)" if both
                                                     else "no change above 1 point on both probes"))

    print("\nD AGAINST PI, valid reference only: median per PI bin | same with R / r | (r) | seconds, per probe")
    edges = [0.0, 0.3, 0.5, 0.7, 1.0, 1.5, 2.5, 4.0, 6.0, 20.0]
    for k in SESSIONS:
        row = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = np.isfinite(D[k]) & (P[k] >= lo) & (P[k] < hi) & refok[k]
            row.append(f"{lo:g}-{hi:g}: {np.median(D[k][m]):+.1f} | {np.nanmedian(Dr[k][m]):+.1f} "
                       f"({np.nanmedian(C[k][m]):.2f}) {int(m.sum())} s" if m.sum() >= 20 else f"{lo:g}-{hi:g}: .")
        print(f"  {k}:\n      " + "\n      ".join(row))

    # Delay between the hands against perfusion (hypothesis of Alex, 2026-12-01): cross-correlation of the two
    # hands' mean R in windows of 4 min; + = the left hand is later.
    print("\nDELAY BETWEEN HANDS, windows of 4 min: PI left | PI right | delay s (+ = left later) | correlation")
    hand_P = {"L": np.nanmean([P[k] for k in LEFT], axis=0), "R": np.nanmean([P[k] for k in RIGHT], axis=0)}
    win, max_lag = 240, 60
    for a in range(0, len(g) - win, 60):
        x, y = hand_R["R"][a:a + win], hand_R["L"][a:a + win]
        if np.isnan(x).any() or np.isnan(y).any():
            continue
        best = (0, -2.0)
        for lag in range(-max_lag, max_lag + 1):
            u, v = (x[:win - lag], y[lag:]) if lag >= 0 else (x[-lag:], y[:win + lag])
            c = float(np.corrcoef(u, v)[0, 1])
            if c > best[1]:
                best = (lag, c)
        print(f"  {a / 60:4.1f}-{(a + win) / 60:4.1f} min: {np.median(hand_P['L'][a:a + win]):5.2f} | "
              f"{np.median(hand_P['R'][a:a + win]):5.2f} | {best[0]:+4d} | {best[1]:.2f}")

    # ------------------------------------------------------------------ figures
    fig, axs = plt.subplots(4, 1, figsize=(11, 12), sharex=True)
    for k in SESSIONS:
        axs[0].plot(tm, P[k], color=COL[k], lw=1.1, label=k)
        axs[1].plot(tm, C[k], color=COL[k], lw=1.1)
        axs[2].plot(tm, S[k], color=COL[k], lw=1.1)
        axs[3].plot(tm, D[k], color=COL[k], lw=1.1)
    axs[0].set_yscale("log")
    axs[0].set_yticks([0.1, 0.2, 0.5, 1, 2, 5, 10])
    axs[0].get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    axs[0].axhline(PI_LOW, color=INK2, lw=0.8, ls=":")
    axs[0].axhline(PI_HIGH, color=INK2, lw=0.8, ls=":")
    axs[2].axhline(100, color=INK2, lw=0.8, ls=":")
    axs[2].set_ylim(85, 112)
    axs[3].axhline(0, color=INK2, lw=1)
    axs[3].set_ylim(-10, 10)
    style(axs[0], "Crossover test 30-nov 22:41: left hand cooled with ice, right hand warmed with a seed bag", "",
          "PI (%, log scale)")
    style(axs[1], "", "", "r of the regression\n(R_METHOD2_REG_CORR)")
    style(axs[2], "", "", "SpO2 (%), library curve,\nnot clamped at 100")
    style(axs[3], "", "time from start (min)", "SpO2 of the probe - mean SpO2\nof the other hand (points)")
    axs[0].legend(frameon=False, fontsize=8, ncol=4)
    save(fig, "1_crossover_timecourse.png")

    fig, axs = plt.subplots(2, 2, figsize=(11, 9), sharex=True, sharey=True)
    for ax, k in zip(axs.flat, SESSIONS):
        ok = np.isfinite(D[k]) & np.isfinite(P[k])
        q = ok & refok[k]
        ax.scatter(P[k][ok & ~q], D[k][ok & ~q], s=7, color=COL[k], alpha=0.15, lw=0)
        sc = ax.scatter(P[k][q], D[k][q], s=12, c=tm[q], cmap="Greys", vmin=-8, vmax=tm[-1], lw=0)
        ax.axhline(0, color=INK2, lw=1)
        ax.axvline(PI_LOW, color=INK2, lw=0.8, ls=":")
        ax.axvline(PI_HIGH, color=INK2, lw=0.8, ls=":")
        ax.set_xscale("log")
        ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5, 10])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.set_ylim(-10, 10)
        style(ax, k, "PI of the probe (%, log scale)", "SpO2 probe - mean SpO2 other hand (points)")
    fig.colorbar(sc, ax=axs, shrink=0.6, label="time from start (min), other hand a valid reference; coloured faint dots: the rest")
    fig.suptitle("Crossover test: SpO2 of each probe minus the other hand's, against its own PI",
                 color=INK, fontsize=12, x=0.01, ha="left")
    fig.patch.set_facecolor(SURF)
    p = os.path.join(OUT, "2_crossover_D_vs_PI.png")
    fig.savefig(p, dpi=120)
    plt.close(fig)
    print("wrote", p)

    fig, axs = plt.subplots(1, 3, figsize=(15, 5.3))
    norm = matplotlib.colors.LogNorm(0.15, 8)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("pi", ["#cde2fb", "#3987e5", "#0d366b"])
    panels = (("Both left: 87A4 against 825C", R[LEFT[0]], R[LEFT[1]], np.minimum(P[LEFT[0]], P[LEFT[1]])),
              ("Both right: 8850 against 744C", R[RIGHT[0]], R[RIGHT[1]], np.minimum(P[RIGHT[0]], P[RIGHT[1]])),
              ("Left hand mean against right hand mean", hand_R["R"], hand_R["L"],
               np.nanmean([P[k] for k in LEFT], axis=0)))
    for ax, (title, x, y, c) in zip(axs, panels):
        ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(c)
        o = np.argsort(c[ok])[::-1]
        sc = ax.scatter(x[ok][o], y[ok][o], c=c[ok][o], cmap=cmap, norm=norm, s=10, lw=0)
        ax.plot([0.2, 1.0], [0.2, 1.0], "--", color=INK2, lw=1)
        ax.set_xlim(0.2, 1.0)
        ax.set_ylim(0.2, 1.0)
        ax.set_aspect("equal")
        style(ax, title, "R (x probe / right hand)", "R (y probe / left hand)")
    cb = fig.colorbar(sc, ax=axs, shrink=0.8, label="PI (%): lower of the two probes; left-hand mean in the 3rd")
    cb.set_ticks([0.2, 0.5, 1, 2, 5])
    cb.set_ticklabels(["0.2", "0.5", "1", "2", "5"])
    fig.suptitle("Crossover test: R against R at the same instant (1 s medians); dashed: y = x",
                 color=INK, fontsize=12, x=0.01, ha="left")
    fig.patch.set_facecolor(SURF)
    p = os.path.join(OUT, "3_crossover_R_vs_R.png")
    fig.savefig(p, dpi=120)
    plt.close(fig)
    print("wrote", p)

    # 4. r against PI, colour = SpO2 of the probe on the library curve, not clamped (Alex, 2026-12-01).
    # Diverging around 100 %: blue below, grey at 100, red above (a reading that cannot be true).
    fig, axs = plt.subplots(2, 2, figsize=(11.5, 9), sharex=True, sharey=True)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("spo2", ["#184f95", "#3987e5", "#e4e3df", "#e66767", "#8f1d1d"])
    norm = matplotlib.colors.TwoSlopeNorm(vmin=90, vcenter=100, vmax=110)
    for ax, k in zip(axs.flat, SESSIONS):
        ok = np.isfinite(P[k]) & np.isfinite(C[k]) & np.isfinite(S[k])
        o = np.argsort(np.abs(S[k][ok] - 100))                # readings far from 100 drawn last, on top
        sc = ax.scatter(P[k][ok][o], C[k][ok][o], c=np.clip(S[k][ok][o], 90, 110), cmap=cmap, norm=norm, s=12, lw=0)
        ax.axhline(0.8, color=INK2, lw=0.8, ls=":")
        ax.text(0.055, 0.82, "library gate r = 0.8: SpO2 withheld below", fontsize=7.5, color=INK2)
        ax.set_xscale("log")
        ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.set_xlim(0.05, 6)
        ax.set_ylim(-0.2, 1.03)
        style(ax, k, "PI (%, log scale)", "r of the regression (R_METHOD2_REG_CORR)")
    cb = fig.colorbar(sc, ax=axs, shrink=0.6, extend="both",
                      label="SpO2 of the probe (%), library curve 123.98 - 39.13 R, not clamped; scale cut at 90 and 110")
    cb.set_ticks([90, 95, 100, 105, 110])
    fig.suptitle("Crossover test: correlation r against PI, coloured by the SpO2 the curve gives (1 s medians)",
                 color=INK, fontsize=12, x=0.01, ha="left")
    fig.patch.set_facecolor(SURF)
    p = os.path.join(OUT, "4_crossover_r_vs_PI_SpO2.png")
    fig.savefig(p, dpi=120)
    plt.close(fig)
    print("wrote", p)


if __name__ == "__main__":
    main()
