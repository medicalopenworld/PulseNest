"""Does R-METHOD-2 read low when a real pulse is made small over real noise? Offline mix, 2026-12-01.

Why this exists
---------------
docs/two_hand_crossover_20261130.md: each probe reads 1.3 to 4.3 points of SpO2 higher when its finger's PI is
0.5-1 % than at 2.5-4 %. Two explanations: the R estimator (a least-squares slope loses slope with noise in the
regressor) or the cold finger itself. The simulator test was shelved (Alex, 2026-12-01: its signals are synthetic
and its logic unknown). This test separates the two with recorded data and the library itself:

  - clean pulse: board 74:4C, part 3 of the crossover session (right hand warm, PI 2.4-3.9 %, r 0.996);
  - noise without a pulse: the last minutes of the left hand, iced (82:5C and 87:A4, PI 0.08 %, r 0.0 +- 0.1):
    what the probe gives on a finger when there is no pulse;
  - mix, per channel:  OT = L_c * (1 + k * H_c / L_c + g * H_n / L_n),  L = zero-phase low-pass at 0.3 Hz,
    H = OT - L, c = clean, n = noise. The pulse of BOTH channels is scaled by the same k, so the true R does not
    change; the noise keeps whatever correlation it has between red and infrared (tiled forward / reversed);
  - the mix goes through the library (tools/offline_runner, --input ot, ProbeState APPLIED) and R is compared,
    sample by sample, with the replay of the unscaled, noise-free signal.

Criterion, fixed before running:
  - at a published PI of 0.5-1 %, with g = 1 (the noise as recorded): "estimator explains it" if R falls by
    0.033 or more (1.3 points, the low end of what the finger showed); "estimator ruled out as the main cause" if
    it falls by less than 0.013 (0.5 point); in between, "part of it";
  - control g = 0 must give a change of R below 0.003 at every k (the method itself is amplitude-independent);
  - the mix's r is compared with the r the finger showed at the same PI (0.94 at 0.7-1 %, 0.78-0.90 at 0.5-0.7 %):
    if the mix's r is clearly higher, additive noise does not reproduce the weak-pulse finger, and the verdict
    covers additive noise only.

    python experiments/pulse_noise_mix_20261201.py

Output: captures/sessions/PULSE_NOISE_MIX_20261201/ (summary.csv, figure; not versioned).

Result (2026-12-01; investigation in progress, provisional)
------
- Validation: the replay of the unmodified OT gives the board's R within 0.00002 (median; runner built with lib
  0.120, board 0.124b: R-METHOD-2 is the same). Control without noise: |dR| <= 0.0012 at every k.
- By the letter of the criterion (PUBLISHED PI 0.5-1 %): "estimator explains it" (R falls by up to 0.062 / 0.082).
  But that axis is flawed, found on the first run: the mix's published PI stays at 0.57 % when the pulse is at
  0.25 %, because the baseline wander below 0.3 Hz is not scaled and leaks into PI's band.
- Against the PULSE's PI, noise as recorded: +0.2 / +0.3 points at 1 %, +0.4 / +0.5 at 0.7 %, +0.7 / +1.0 at
  0.5 %, +1.4 / +1.8 at 0.35 %, +2.4 / +3.2 at 0.25 % (r 0.97, 0.95, 0.91, 0.84, 0.74). The finger showed 1.3 to
  4.3 points at PI 0.5-1 %.
- Against r, which needs no PI: at r 0.94-0.95 the mix reads +0.4 / +0.5 high and the finger +1.3 to +4.3; at r
  0.98-0.99 the mix +0.1 / +0.2 and the finger +0.3 to +2.1. So additive noise through the estimator is real and
  explains a part (roughly a tenth to a half, more as r falls), not the whole: something else is in the cold finger.
- The fall of R is about a third of what R * (1 - r) would give: the noise is correlated between red and infrared
  (+0.50 / +0.64), which pulls R towards its own slope. This is why R / r overcorrects.
- With the noise doubled the library's r gate (0.8) withholds SpO2 before the excess passes about 2.5 points.
"""
import csv
import os
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402
from scipy.signal import butter, sosfiltfilt               # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER = os.path.join(ROOT, "tools", "offline_runner", "build", "incunest_offline_runner.exe")
SUBJ = os.path.join(B.SESSIONS_DIR, "SUBJ01")
CLEAN = os.path.join(SUBJ, "SUBJ01_ERRENIEGA_20261130_224133", "SUBJ01_ERRENIEGA_20261130_224133_p03.csv")
NOISE = {"noise 825C": os.path.join(SUBJ, "SUBJ01_ERRENIEGA_20261130_224129", "SUBJ01_ERRENIEGA_20261130_224130_p03.csv"),
         "noise 87A4": os.path.join(SUBJ, "SUBJ01_ERRENIEGA_20261130_224130", "SUBJ01_ERRENIEGA_20261130_224131_p03.csv")}
OUT = os.path.join(B.SESSIONS_DIR, "PULSE_NOISE_MIX_20261201")
FS = 500.0
CLEAN_ROWS = 255000                 # 8.5 min, before the probe is taken off at the end
NOISE_FROM_ROW = 165000             # 5.5 min into part 3 = minute 24 of the session: PI 0.08-0.12 %, r ~ 0
WARMUP_S = 30
PI_TARGETS = (3.0, 2.0, 1.5, 1.0, 0.7, 0.5, 0.35, 0.25)
GAINS = (1.0, 2.0)
SLOPE = 39.13
# what the finger showed (docs/two_hand_crossover_20261130.md): PI bin centre, excess in points per probe, r
FINGER = {"PI": (0.4, 0.6, 0.85, 1.25, 2.0), "825C": (4.8, 4.1, 4.3, 2.1, 1.0), "87A4": (4.3, 3.4, 1.3, 1.1, 0.3),
          "744C": (6.8, 4.1, 3.5, 2.0, 0.6), "8850": (0.8, 3.3, 1.9, 0.4, 0.0)}
FINGER_R = {"825C": (0.80, 0.90, 0.94, 0.98, 0.99), "87A4": (0.72, 0.78, 0.94, 0.98, 0.99),
            "744C": (0.58, 0.79, 0.91, 0.98, 0.99), "8850": (0.88, 0.96, 0.97, 0.99, 1.00)}
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def read_part(path):
    """Comment lines before the first data row, and OT_LED1 (IR), OT_LED2 (red), R, PI, r, ProbeState per row."""
    head, cols, rows = [], None, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line[0] == "#":
                if not rows:
                    head.append(line.rstrip("\n"))
                continue
            if cols is None:
                names = line.rstrip().split(",")
                cols = [names.index(n) for n in ("OT_LED1", "OT_LED2", "R", "PI", "R_METHOD2_REG_CORR", "ProbeState")]
                continue
            v = line.rstrip().split(",")
            try:
                rows.append([float(v[i]) for i in cols])
            except (ValueError, IndexError):
                pass
    return head, np.array(rows)


def split(x):
    sos = butter(2, 0.3, "low", fs=FS, output="sos")
    low = sosfiltfilt(sos, x)
    return low, x - low


def run(name, head, ot1, ot2):
    """Write a capture with the given OT, replay it through the library, return R, r, PI, SpO2, hold reason."""
    work = os.path.join(OUT, "work")
    os.makedirs(work, exist_ok=True)
    src = os.path.join(work, name + ".csv")
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(head) + "\n")
        f.write("LED2,LED1,ALED2,ALED1,OT_LED1,OT_LED2,ProbeState\n")
        f.writelines(f"0,0,0,0,{a:.9g},{b:.9g},2\n" for a, b in zip(ot1, ot2))
    res = subprocess.run([RUNNER, src, "--input", "ot", "--out", work], capture_output=True, text=True)
    rp = os.path.join(work, name + "_replay.csv")
    if res.returncode != 0 or not os.path.exists(rp):
        raise RuntimeError(f"runner failed on {name}: {res.stdout[-400:]} {res.stderr[-400:]}")
    a = np.genfromtxt(rp, delimiter=",", skip_header=1, usecols=(4, 5, 6, 7, 9))
    os.remove(src)
    os.remove(rp)
    return {"R": a[:, 0], "r": a[:, 1], "PI": a[:, 2], "SpO2": a[:, 3], "hold": a[:, 4]}, res.stdout


def main():
    os.makedirs(OUT, exist_ok=True)
    head, c = read_part(CLEAN)
    c = c[:CLEAN_ROWS]
    n = len(c)
    w = int(WARMUP_S * FS)
    print(f"clean: {n} rows ({n / FS / 60:.1f} min), board PI median {np.nanmedian(c[:, 3]):.2f} %, r "
          f"{np.nanmedian(c[:, 4]):.4f}, OT IR {np.median(c[:, 0]):.4g}, red {np.median(c[:, 1]):.4g}")
    Li, Hi = split(c[:, 0])
    Lr, Hr = split(c[:, 1])

    base, log = run("base", head, c[:, 0], c[:, 1])
    print("runner:", log.splitlines()[0])
    d = base["R"][w:] - c[w:, 2]
    ok = np.isfinite(d)
    print(f"VALIDATION, replay of the unmodified OT against the board's R: median |difference| "
          f"{np.median(np.abs(d[ok])):.5f}, p99 {np.percentile(np.abs(d[ok]), 99):.5f}  ({int(ok.sum())} rows)")
    pi0 = float(np.nanmedian(base["PI"][w:]))

    noise = {}
    for name, path in NOISE.items():
        _, x = read_part(path)
        x = x[NOISE_FROM_ROW:]
        x = x[x[:, 5] == 2]
        print(f"{name}: {len(x)} rows ({len(x) / FS / 60:.1f} min), board PI median {np.nanmedian(x[:, 3]):.3f} %, r "
              f"{np.nanmedian(x[:, 4]):+.3f}, OT IR {np.median(x[:, 0]):.4g}, red {np.median(x[:, 1]):.4g}")
        rel = []
        for ch in (0, 1):
            low, high = split(x[:, ch])
            r = (high / low)[1000:-1000]                    # drop the filter's edges
            t = np.concatenate([r, r[::-1]] * (n // (2 * len(r)) + 1))[:n]
            rel.append(t)
        noise[name] = rel
        print(f"    relative noise, sd: IR {np.std(rel[0]):.2e}, red {np.std(rel[1]):.2e}, correlation "
              f"{np.corrcoef(rel[0], rel[1])[0, 1]:+.2f}")

    rows = []
    conds = [("no noise (control)", None, 0.0)] + [(f"{nm} x{g:g}", nm, g) for nm in NOISE for g in GAINS]
    cached = os.path.join(OUT, "summary.csv")
    if os.path.exists(cached) and "--rerun" not in sys.argv:
        with open(cached, encoding="utf-8", newline="") as f:
            rows = [{k: (v if k == "condition" else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]
        print(f"(runs read from {cached}; --rerun to repeat them)")
    for label, nm, g in ([] if rows else conds):
        for pt in PI_TARGETS:
            k = pt / pi0
            ni, nr = (noise[nm][0] * g, noise[nm][1] * g) if nm else (0.0, 0.0)
            out, _ = run(f"mix_{len(rows)}", head, Li * (1 + k * Hi / Li + ni), Lr * (1 + k * Hr / Lr + nr))
            dR = (out["R"] - base["R"])[w:]
            ok = np.isfinite(dR)
            hold = out["hold"][w:]
            row = {"condition": label, "k": k, "PI_target": pt, "PI_published": float(np.nanmedian(out["PI"][w:])),
                   "dR_median": float(np.median(dR[ok])), "dR_p10": float(np.percentile(dR[ok], 10)),
                   "dR_p90": float(np.percentile(dR[ok], 90)), "r_median": float(np.nanmedian(out["r"][w:])),
                   "withheld_pct": 100.0 * float(np.mean(hold != 0)),
                   "withheld_regcorr_pct": 100.0 * float(np.mean(hold == 4))}
            row["dSpO2_points"] = -SLOPE * row["dR_median"]
            rows.append(row)
            print(f"  {label:22s} k {k:5.3f}  PI {row['PI_published']:5.2f} %  dR {row['dR_median']:+.4f} "
                  f"[{row['dR_p10']:+.4f}, {row['dR_p90']:+.4f}]  = {row['dSpO2_points']:+5.2f} points  r "
                  f"{row['r_median']:.3f}  withheld {row['withheld_pct']:4.1f} % (reg_corr {row['withheld_regcorr_pct']:.1f})")
    with open(cached, "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)

    print("\nVERDICT (criterion fixed before running; published PI 0.5-1 %, noise as recorded, x1):")
    ctl = max(abs(r["dR_median"]) for r in rows if r["condition"].startswith("no noise"))
    print(f"  control: largest |dR| without noise {ctl:.4f} -> " + ("ok" if ctl < 0.003 else "NOT amplitude-independent"))
    for nm in NOISE:
        sel = [r for r in rows if r["condition"] == f"{nm} x1" and 0.5 <= r["PI_published"] <= 1.0]
        worst = min(r["dR_median"] for r in sel)
        v = ("estimator explains it" if worst <= -0.033 else
             "estimator ruled out as the main cause (additive noise)" if worst > -0.013 else "part of it")
        print(f"  {nm}: R changes by {worst:+.4f} at most ({-SLOPE * worst:+.2f} points), r "
              + ", ".join(f"{r['r_median']:.3f} at PI {r['PI_published']:.2f}" for r in sel) + f" -> {v}")

    # Found on the first run: the published PI of the mix does not follow k (0.57 % at k 0.085, where the pulse is
    # 0.25 %): the baseline wander below 0.3 Hz is in L, is not scaled, and leaks into PI's 0.5-15 Hz band. In a
    # cold finger the wander shrinks with the pulse. So the comparison with the finger is made against the PULSE's
    # PI (k x the clean PI) and, more robustly, against r, which both the mix and the finger report.
    print("\nSAME VERDICT AGAINST THE PULSE'S OWN PI (k x clean PI) AND AGAINST r, noise x1:")
    for nm in NOISE:
        sel = [r for r in rows if r["condition"] == f"{nm} x1"]
        print(f"  {nm}: " + "; ".join(f"pulse PI {r['PI_target']:g} %: {r['dSpO2_points']:+.2f} points, r {r['r_median']:.3f}"
                                      for r in sel if r["PI_target"] <= 1.0))
    print("  finger (crossover, excess against its own PI 2.5-4 % | r): "
          + "; ".join(f"{p} " + ", ".join(f"{e:+.1f}|{c:.2f}" for e, c in zip(FINGER[p], FINGER_R[p])) for p in FINGER_R))

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.2))
    cc = {"no noise (control)": INK2, "noise 825C x1": "#2a78d6", "noise 825C x2": "#86b6ef",
          "noise 87A4 x1": "#1baf7a", "noise 87A4 x2": "#8fd9bd"}
    for label, _, _ in conds:
        sel = [r for r in rows if r["condition"] == label]
        a1.plot([r["r_median"] for r in sel], [r["dSpO2_points"] for r in sel], "-o", color=cc[label], lw=2, ms=6,
                mec=SURF, mew=1.2, label="mix: " + label)
        a2.plot([r["PI_target"] for r in sel], [r["dSpO2_points"] for r in sel], "-o", color=cc[label], lw=2, ms=6,
                mec=SURF, mew=1.2)
    for p, mk in (("825C", "s"), ("87A4", "D"), ("744C", "^"), ("8850", "v")):
        a1.plot(FINGER_R[p], FINGER[p], mk, color="#eb6834", ms=8, mec=SURF, mew=1, label=f"finger {p} (crossover)")
        a2.plot(FINGER["PI"], FINGER[p], mk, color="#eb6834", ms=8, mec=SURF, mew=1)
    a1.axvline(0.8, color=INK2, lw=0.8, ls=":")
    a1.text(0.795, 8.6, "library gate r = 0.8", fontsize=8, color=INK2, ha="right")
    a1.set_xlim(0.55, 1.005)
    a2.set_xscale("log")
    a2.set_xticks([0.25, 0.5, 1, 2, 3])
    a2.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    for ax, title, xl in ((a1, "Excess of SpO2 against the correlation r", "r of the regression (R_METHOD2_REG_CORR)"),
                          (a2, "Excess of SpO2 against the PI of the pulse",
                           "PI (%, log): mix = k x clean PI; finger = published PI")):
        ax.set_facecolor(SURF)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.set_ylim(-0.5, 9.5)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
        ax.set_xlabel(xl, color=INK2)
        ax.set_ylabel("points of SpO2 (+ = reads higher)", color=INK2)
        ax.tick_params(colors=INK2, labelsize=9)
    a1.legend(frameon=False, fontsize=7.5, loc="upper right")
    fig.suptitle("Real pulse scaled down over real no-pulse noise, through the library (blue / green), "
                 "against the cold finger (orange)", x=0.01, ha="left", fontsize=12, color=INK)
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    p = os.path.join(OUT, "pulse_noise_mix.png")
    fig.savefig(p, dpi=120)
    print("wrote", p)


if __name__ == "__main__":
    main()
