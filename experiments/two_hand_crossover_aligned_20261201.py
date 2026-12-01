"""Crossover test of 2026-11-30 redone with the delay between the hands removed (2026-12-01, asked by Alex).

Why this exists
---------------
docs/two_hand_crossover_20261130.md: each probe reads 1.3 to 4.3 points higher at PI 0.5-1 % than at 2.5-4 %, taken
from D = SpO2 of the probe - SpO2 of the other hand AT THE SAME INSTANT. docs/low_perfusion_estimator_and_delay_
20261201.md section 2 then measured that the hands are out of step by up to half a minute at low PI, and Alex made
breath-holds throughout: part of D may be time, not level. This script removes the delay in two independent ways.

Method, fixed before running
  A. Aligned per second. Per probe, the lag against the other hand's mean R is estimated by cross-correlation in
     windows of 4 min (linear trend removed, lags of -60 to +60 s, a centre every 30 s); the reference is read at
     t - lag. D_aligned = SpO2 probe(t) - SpO2 other hand(t - lag). Same PI bins and same valid-reference rule
     (both probes of the other hand with r >= 0.99, at the instant the reference is read) as the original.
  B. Window means. Mean SpO2 of the probe over 2 min minus mean SpO2 of the other hand over the same 2 min. A
     mean over a window that holds whole breath-hold cycles does not depend on a shift or on a damping of the
     cycle (both keep the mean); only the window's ends leak. Given unshifted and shifted by the window's lag.
Criterion, fixed before running: per probe, fall of D from the bins of 0.5-1 % to the highest PI bin with data.
  "delay" if the aligned fall is below 1 point on the probe; "level" if it stays above 1 point.

    python experiments/two_hand_crossover_aligned_20261201.py

Result (2026-12-01; one adult, one session, provisional)
------
- Criterion: "level" on the four probes. Aligned fall 2.0-3.6 (825C), 1.9-3.8 (87A4), 3.1 (744C), 1.7-2.1 (8850)
  points, against 4.2-4.4, 1.3-3.4, 3.5-4.1 and 1.9-3.3 at the same instant. Window means move by 0.6 at most.
- The window table shows the two hands differ: the warming hand reads 2-3 points high at PI 1.5-2.7 % with
  r >= 0.98; the cooling hand is flat down to PI 1.1-1.4 %. Not one function of PI. Not explained.
- Report: docs/low_perfusion_estimator_and_delay_20261201.md section 2b.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from experiments import two_hand_crossover_20261130 as X    # noqa: E402

HALF, STEP, MAX_LAG, MIN_PAIRS = 120, 30, 60, 120
EDGES = [0.3, 0.5, 0.7, 1.0, 1.5, 2.5, 4.0, 6.0]
WIN_MEAN = 120


def lag_of(ref, probe):
    """Lag (s, + = probe later than ref) that maximises the correlation of the detrended windows."""
    n = len(ref)
    t = np.arange(n)
    best = (0, np.nan)
    for lag in range(-MAX_LAG, MAX_LAG + 1):
        u, v, tt = (ref[:n - lag], probe[lag:], t[lag:]) if lag >= 0 else (ref[-lag:], probe[:n + lag], t[:n + lag])
        ok = np.isfinite(u) & np.isfinite(v)
        if ok.sum() < MIN_PAIRS:
            continue
        u, v, tt = u[ok], v[ok], tt[ok]
        u = u - np.polyval(np.polyfit(tt, u, 1), tt)
        v = v - np.polyval(np.polyfit(tt, v, 1), tt)
        c = float(np.corrcoef(u, v)[0, 1])
        if not np.isfinite(best[1]) or c > best[1]:
            best = (lag, c)
    return best


def main():
    g, d = X.load()
    n = len(g)
    R = {k: d[k]["r"] for k in X.SESSIONS}
    P = {k: d[k]["pi"] for k in X.SESSIONS}
    C = {k: d[k]["r_method2_reg_corr"] for k in X.SESSIONS}
    S = {k: X.CURVE_A - X.CURVE_B * R[k] for k in X.SESSIONS}
    hand_R = {"L": np.nanmean([R[k] for k in X.LEFT], axis=0), "R": np.nanmean([R[k] for k in X.RIGHT], axis=0)}
    hand_S = {h: X.CURVE_A - X.CURVE_B * hand_R[h] for h in hand_R}
    hand_ok = {"L": np.all([C[k] >= X.REF_R_MIN for k in X.LEFT], axis=0),
               "R": np.all([C[k] >= X.REF_R_MIN for k in X.RIGHT], axis=0)}
    other = {k: ("R" if k in X.LEFT else "L") for k in X.SESSIONS}

    centres = np.arange(HALF, n - HALF, STEP)
    lag_s, lag_c = {}, {}
    print("LAG OF EACH PROBE AGAINST THE OTHER HAND (s, + = probe later) | correlation | own PI, per window centre")
    for k in X.SESSIONS:
        ref = hand_R[other[k]]
        lc = [lag_of(ref[c - HALF:c + HALF], R[k][c - HALF:c + HALF]) for c in centres]
        near = np.abs(np.arange(n)[:, None] - centres[None, :]).argmin(axis=1)
        lag_s[k] = np.array([lc[j][0] for j in near])
        lag_c[k] = np.array([lc[j][1] for j in near])
        print(f"  {k}: " + "  ".join(f"{c / 60:.0f}m {l:+d}/{cc:.2f}/{np.nanmedian(P[k][c - HALF:c + HALF]):.1f}"
                                     for c, (l, cc) in list(zip(centres, lc))[::4]))

    print("\nA. D PER PI BIN: at the same instant | aligned | aligned, lag correlation >= 0.5 | (seconds)")
    falls = {}
    for k in X.SESSIONS:
        idx = np.arange(n) - lag_s[k]
        inb = (idx >= 0) & (idx < n)
        j = np.clip(idx, 0, n - 1)
        ref_s, ref_v = hand_S[other[k]], hand_ok[other[k]]
        D0 = S[k] - ref_s
        Da = np.where(inb, S[k] - ref_s[j], np.nan)
        ok0 = np.isfinite(D0) & ref_v
        oka = np.isfinite(Da) & ref_v[j] & inb
        okc = oka & (lag_c[k] >= 0.5)
        rows = {}
        print(f"  {k}:")
        for lo, hi in zip(EDGES[:-1], EDGES[1:]):
            b = (P[k] >= lo) & (P[k] < hi)
            cells = []
            for name, ok, D in (("same", ok0, D0), ("aligned", oka, Da), ("corr", okc, Da)):
                m = b & ok
                if m.sum() >= 20:
                    rows.setdefault(name, {})[(lo, hi)] = float(np.median(D[m]))
                    cells.append(f"{np.median(D[m]):+5.1f} ({int(m.sum()):3d})")
                else:
                    cells.append("    . (  .)")
            print(f"      {lo:g}-{hi:g} %: " + " | ".join(cells) + f"   lag {np.median(lag_s[k][b & oka]) if (b & oka).any() else float('nan'):+.0f} s")
        for name, r in rows.items():
            low = [v for (lo, hi), v in r.items() if 0.5 <= lo and hi <= 1.0]
            top = [(lo, v) for (lo, hi), v in r.items() if lo >= 1.5]
            if low and top:
                hv = max(top)[1]
                falls.setdefault(name, {})[k] = (min(low) - hv, max(low) - hv, max(top)[0])
    print("\n  FALL of D from the bins of 0.5-1 % to the highest bin (points):")
    for name, v in falls.items():
        print(f"    {name:8s} " + "  ".join(f"{k.split()[1]} {a:+.1f} to {b:+.1f} (top bin from {t:g} %)"
                                           for k, (a, b, t) in v.items()))
    for k, (a, b, _) in falls.get("aligned", {}).items():
        print(f"    criterion, {k}: " + ("LEVEL (aligned fall above 1 point)" if a > 1.0 else
                                         "DELAY (aligned fall below 1 point)" if b < 1.0 else "mixed"))

    print(f"\nB. WINDOW MEANS of {WIN_MEAN} s: own PI | r | D unshifted | D shifted by the window's lag")
    for k in X.SESSIONS:
        ref_s, ref_v = hand_S[other[k]], hand_ok[other[k]]
        print(f"  {k}:")
        out = []
        for a in range(0, n - WIN_MEAN + 1, WIN_MEAN):
            w = np.arange(a, a + WIN_MEAN)
            lag = int(np.median(lag_s[k][w]))
            ws = w - lag
            if ws[0] < 0 or ws[-1] >= n or np.isnan(S[k][w]).any():
                continue
            if ref_v[w].mean() < 0.9 or ref_v[ws].mean() < 0.9 or np.nanmedian(C[k][w]) < 0.8:
                continue                                   # r below the library gate: no pulse, R means nothing
            d0 = float(np.mean(S[k][w]) - np.nanmean(ref_s[w]))
            d1 = float(np.mean(S[k][w]) - np.nanmean(ref_s[ws]))
            out.append((float(np.median(P[k][w])), d0, d1))
            print(f"      {a / 60:4.0f}-{(a + WIN_MEAN) / 60:2.0f} min: PI {np.median(P[k][w]):4.2f} | "
                  f"r {np.nanmedian(C[k][w]):.3f} | {d0:+5.2f} | {d1:+5.2f}  (lag {lag:+d} s)")
        if len(out) >= 2:
            o = np.array(sorted(out))
            print(f"      lowest-PI window (PI {o[0, 0]:.2f}) minus highest (PI {o[-1, 0]:.2f}): "
                  f"unshifted {o[0, 1] - o[-1, 1]:+.2f}, shifted {o[0, 2] - o[-1, 2]:+.2f}")


if __name__ == "__main__":
    main()
