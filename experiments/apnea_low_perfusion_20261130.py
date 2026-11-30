"""Adult breath-hold sessions of 2026-11-30 at low perfusion (SUBJ01): are they evaluable for the bend, and does
R depend on the perfusion at the same reference SpO2?

Why this exists
---------------
Repetition of the sessions of 2026-11-29 (docs/apnea_r_slope_20261129.md), asked for because the evidence for the
bend sat in the dips. Alex lowered his perfusion on purpose (Raynaud): PI 0.5-1.5 % against 4-7 % the night
before, same three boards (825C thumb, 87A4 middle, 744C little finger, right hand), same oximeters (Elera H100
on the right index, read by VideoNest; HYLOGY, Healthtree and Wellue on the left hand, in the snapshots), fw
0.34 / lib 0.124b. Two sessions: 13:16 (21 min) and 13:50 (12 min).

Fixed before the session (shown to Alex):
  - the criterion of 2026-11-29 against the combined reference (median of the devices that pass the exclusion
    rule, each shifted by its delay): "it bends" if the 95-99 % band has at least 15 % less slope than the
    90-94 % band on at least two of three boards;
  - the repetition counts as evaluable if, with only the instants where the kept devices agree within 2 points,
    the band below 95 % keeps at least four levels.
Added on seeing the sessions (the saturation hardly went below 95 %) and Alex's remark that the low PI may be an
influence factor: R per reference level on the two days, and whether the difference follows the correlation r of
the R-METHOD-2 regression (a regression slope is attenuated by noise in its regressor; r falls with the PI).

What it does
------------
Snapshots read by eye: every one within 10 s of an Elera reading of 96 % or less, one in five elsewhere (383 of
932). Combined reference as in experiments/apnea_r_slope_20261129.py, on that grid. Our R, PI and r come from the
pairs of tools/spo2_bias_analysis.py (8 s window ending at each Elera reading), interpolated to the instants.

    python experiments/apnea_low_perfusion_20261130.py [--out DIR]

Outputs in --out (default captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261130/, not versioned):
combined_reference.csv; tables on stdout. Slopes as in docs/nomenclature.md 3.1.

Result (2026-11-30)
------
- NOT EVALUABLE for the bend: the combined reference has one level below 95 % with 5 instants at 13:16 and none
  at 13:50 (none in either with the devices in agreement; four were needed). The Elera showed 93-94 % in 20
  readings of 33 min.
- At low perfusion the home oximeters agree less: spread of the kept devices 2.7 points (median) at 13:16 against
  1.7 the night before; pairwise correlations 0.44-0.85 against 0.82-0.93; the delays cannot be estimated (they sit
  at the edge of the search). The combined reference is weaker than on 2026-11-29.
- The slope of the 95-99 % band reproduces at 13:16: 28.5 / 29.4 / 33.4 (825C / 87A4 / 744C), against 28.6 / 30.8 /
  32.5 the night before.
- R is lower at low perfusion at the same combined reference: the shipped line reads 0.4 to 1.7 points higher at
  94-98 % on 825C and 87A4 and 1.5 to 3.5 higher on 744C.
- The difference follows the correlation r of the regression (r against PI: Spearman 0.87-0.95; R against r at a
  fixed Elera level: +0.29 to +0.53). Dividing R by r leaves -0.4 to +0.6 point at 96-98 % on 825C and 87A4, about
  half on 744C and at 94-95 % (14-19 instants). Consistent with the attenuation of a regression slope by noise in
  its regressor (rationale 18 lists it as a candidate, unmeasured until now). Not proven: the references were at
  low perfusion too. The clean test is the simulator at a fixed SpO2 with Pulse Amp swept down.
- Report: docs/apnea_low_perfusion_20261130.md.
"""
import argparse
import csv
import datetime
import glob
import math
import os
import sys
import warnings

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                 # noqa: E402

SUBJ = os.path.join(B.SESSIONS_DIR, "SUBJ01")
SESSIONS = {"13:16": {"825C": "SUBJ01_ERRENIEGA_20261130_131653", "87A4": "SUBJ01_ERRENIEGA_20261130_131656",
                      "744C": "SUBJ01_ERRENIEGA_20261130_131658"},
            "13:50": {"825C": "SUBJ01_ERRENIEGA_20261130_135019", "87A4": "SUBJ01_ERRENIEGA_20261130_135021",
                      "744C": "SUBJ01_ERRENIEGA_20261130_135024"}}
PREVIOUS = {"825C": "SUBJ01_ERRENIEGA_20261129_233109", "87A4": "SUBJ01_ERRENIEGA_20261129_233111",
            "744C": "SUBJ01_ERRENIEGA_20261129_233115"}       # the 23:31 session of the night before
BOARDS = ("825C", "87A4", "744C")
DEVICES = ("Elera", "HYLOGY", "Wellue", "Healthtree")
BOGUS_MAX = 86                      # Elera readings at or below this are OCR errors here (R at its baseline)
MISSING_MAX, DISTANCE_MAX, AGREE_RANGE = 0.20, 3.0, 2.0
DEVICE_LAGS = range(-12, 13)
MIN_INSTANTS, MIN_LEVELS_BELOW = 5, 4
LOW, TOP = (89, 94), (95, 99)
LESS_MIN_PCT = 15.0
CORR_LAGS = range(-6, 9)
BANDS_CHECK = ((0, 93), (94, 96), (97, 100))
SHIPPED_A, SHIPPED_B = 123.98, 39.13
DAY0 = datetime.datetime(2026, 11, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=1))).timestamp()


def slope(med, band):
    """Slope b of SpO2 = a - b R in the band, positive; weighted LS of the level medians of R; nan if < 2 levels."""
    lv = [k for k in med if band[0] <= k <= band[1]]
    if len(lv) < 2:
        return math.nan, len(lv)
    x = np.array(lv, float)
    y = np.array([med[k][0] for k in lv])
    w = np.array([med[k][1] for k in lv], float)
    xm, ym = np.average(x, weights=w), np.average(y, weights=w)
    d = float((w * (x - xm) * (y - ym)).sum() / (w * (x - xm) ** 2).sum())
    return (-1.0 / d if d else math.nan), len(lv)


def less_pct(lo, hi):
    return 100.0 * (1.0 - hi / lo) if np.isfinite(lo) and np.isfinite(hi) and lo else math.nan


def load_pairs(path, sessions):
    """session -> arrays t, ref (Elera), r, pi, corr of the usable pairs."""
    out = {s: [] for s in sessions}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["session"] in out and r["usable"] == "1" and r["r_med"] not in ("", "nan"):
                out[r["session"]].append((int(r["t_epoch_us"]) / 1e6, float(r["ref_spo2"]), float(r["r_med"]),
                                          float(r["pi_med"]), float(r["r_method2_reg_corr_med"])))
    res = {}
    for s, v in out.items():
        a = np.array(sorted(v))
        res[s] = {"t": a[:, 0], "ref": a[:, 1], "r": a[:, 2], "pi": a[:, 3], "corr": a[:, 4]}
    return res


def xcorr_lag(a, b):
    cs = []
    for lag in DEVICE_LAGS:
        x, y = (a[lag:], b[:len(b) - lag]) if lag >= 0 else (a[:lag], b[-lag:])
        cs.append(float(np.corrcoef(x, y)[0, 1]))
    k = int(np.argmax(cs))
    return DEVICE_LAGS[k], cs[k], cs[list(DEVICE_LAGS).index(0)]


def read_devices(out_dir, name, elera_session):
    """Instants (phone clock) of the snapshots read by eye inside one session, the four devices at them, and the
    offset laptop - phone."""
    with open(os.path.join(SUBJ, elera_session, "reference_spo2.csv"), encoding="utf-8") as f:
        ocr = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    phone = np.array([int(r["phone_ts"]) for r in ocr]) / 1e3
    laptop = np.array([int(r["t_epoch_us"]) for r in ocr]) / 1e6
    elera = np.array([float(r["spo2"]) for r in ocr])
    elera[elera <= BOGUS_MAX] = np.nan
    snap = {}
    for f in glob.glob(os.path.join(SUBJ, "VideoNest", "Snapshots", "*_20261130_*.jpg")):
        h, ms = os.path.basename(f).split("_")[4], os.path.basename(f).split("_")[5][:3]
        snap[f"{h[:2]}:{h[2:4]}:{h[4:]}"] = DAY0 + int(h[:2]) * 3600 + int(h[2:4]) * 60 + int(h[4:]) + int(ms) / 1e3
    with open(os.path.join(out_dir, "clip_oximeters_eye.csv"), encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if phone[0] <= snap[r["time"]] <= phone[-1]]
    t = np.array([snap[r["time"]] for r in rows])

    def col(c):
        v = np.array([float(r[c]) if r[c].strip().isdigit() else np.nan for r in rows])
        v[(v < 80) | (v > 100)] = np.nan                    # e.g. the Healthtree's "77" while it re-acquires
        return v

    near = np.array([int(np.argmin(np.abs(phone - x))) for x in t])
    dev = {"Elera": elera[near], "HYLOGY": col("hylogy_spo2"), "Wellue": col("wellue_spo2"),
           "Healthtree": col("healthtree_spo2")}
    return t, dev, float(np.median(laptop - phone)), [r["time"] for r in rows]


def combine(t, dev, label):
    """The combined reference on the instants t. Returns the kept devices, their delays, the aligned values,
    the median and the spread."""
    grid = np.arange(t[0], t[-1], 1.0)
    ser = {n: np.interp(grid, t[~np.isnan(v)], v[~np.isnan(v)]) for n, v in dev.items()}
    pair = {}
    print(f"\nCOMBINED REFERENCE, session {label}: {len(t)} instants read")
    print("  pairwise delay (s; positive = the first is later), correlation at it and at 0:")
    for i in range(len(DEVICES)):
        for j in range(i + 1, len(DEVICES)):
            pair[(i, j)] = xcorr_lag(ser[DEVICES[i]], ser[DEVICES[j]])
            print(f"    {DEVICES[i]:10s} - {DEVICES[j]:10s}: {pair[(i, j)][0]:+3d}   {pair[(i, j)][1]:.3f}   "
                  f"{pair[(i, j)][2]:.3f}")

    def delays(use):
        idx = [DEVICES.index(n) for n in use]
        eq, rhs = [], []
        for (i, j), (lag, _c, _c0) in pair.items():
            if i in idx and j in idx:
                row = np.zeros(len(use))
                row[idx.index(i)], row[idx.index(j)] = 1.0, -1.0
                eq.append(row)
                rhs.append(lag)
        eq.append(np.ones(len(use)))
        rhs.append(0.0)
        d, *_ = np.linalg.lstsq(np.array(eq), np.array(rhs), rcond=None)
        return dict(zip(use, d - d.min()))

    def shifted(use, d):
        out = {}
        for n in use:
            ok = ~np.isnan(dev[n])
            v = np.interp(t + d[n], t[ok], dev[n][ok])
            # a device counts at an instant only if it was read within 3 s of it, or the instant lies in a
            # sparsely read stretch (one snapshot in five) and the device was read at that very snapshot
            gap = np.array([np.min(np.abs(t[ok] - (x + d[n]))) for x in t]) > 3.0
            v[gap & ~ok] = np.nan
            out[n] = v
        return out

    d4 = delays(DEVICES)
    al4 = shifted(DEVICES, d4)
    print("  delays, four devices: " + ", ".join(f"{n} {d4[n]:+.1f} s" for n in DEVICES))
    keep = []
    for n in DEVICES:
        miss = float(np.isnan(dev[n]).mean())
        others = np.nanmedian(np.array([al4[m] for m in DEVICES if m != n]), axis=0)
        dist = []
        for lo, hi in BANDS_CHECK:
            m = (others >= lo) & (others <= hi + 0.5) & ~np.isnan(al4[n])
            dist.append(float(np.median(al4[n][m] - others[m])) if m.sum() >= MIN_INSTANTS else math.nan)
        out_rule = miss > MISSING_MAX or np.nanmax(np.abs(dist)) > DISTANCE_MAX
        print(f"    {n:10s}: missing {100 * miss:4.1f} %; distance to the others' median <=93 / 94-96 / >=97: "
              + " / ".join(f"{x:+.1f}" for x in dist) + ("   -> LEFT OUT" if out_rule else ""))
        if not out_rule:
            keep.append(n)
    d = delays(keep)
    al = shifted(keep, d)
    stack = np.array([al[n] for n in keep])
    comp = np.nanmedian(stack, axis=0)
    spread = np.nanmax(stack, axis=0) - np.nanmin(stack, axis=0)
    print("  kept: " + ", ".join(f"{n} (delay {d[n]:+.1f} s)" for n in keep))
    print(f"  spread of the kept devices: median {np.nanmedian(spread):.1f}, within {AGREE_RANGE:.0f} points in "
          f"{100 * np.nanmean(spread <= AGREE_RANGE):.0f} % of the instants")
    return keep, d, al, comp, spread


def level_table(ref, mask, t_lap, pairs, label):
    """Instants per level, and per board the slopes of the two bands at the best lag."""
    lv = np.rint(ref[mask]).astype(int)
    counts = {int(k): int((lv == k).sum()) for k in np.unique(lv)}
    below = [k for k, n in counts.items() if LOW[0] <= k <= LOW[1] and n >= MIN_INSTANTS]
    print(f"  {label}: {int(mask.sum())} instants; per level " + " ".join(f"{k}:{n}" for k, n in counts.items())
          + f"   -> levels below 95 % with {MIN_INSTANTS} instants: {len(below)} {below}")
    res = {}
    for b in BOARDS:
        dd = pairs[b]
        cb = [float(np.corrcoef(ref[mask], np.interp(t_lap[mask] - lag, dd["t"], dd["r"]))[0, 1]) for lag in CORR_LAGS]
        best = CORR_LAGS[int(np.argmin(cb))]
        r = np.interp(t_lap[mask] - best, dd["t"], dd["r"])
        med = {k: (float(np.median(r[lv == k])), n) for k, n in counts.items() if n >= MIN_INSTANTS}
        lo, nlo = slope(med, LOW)
        hi, nhi = slope(med, TOP)
        whole, _ = slope(med, (LOW[0], TOP[1]))
        res[b] = (med, best, less_pct(lo, hi))
        print(f"    {b} (corr {min(cb):.2f} at {best:+d} s): below 95 % {lo:6.1f} ({nlo} levels) | 95-99 % {hi:6.1f} "
              f"({nhi}) | all {whole:6.1f} | {less_pct(lo, hi):+5.1f} % less slope in 95-99 %")
    return res, len(below)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(SUBJ, "SUBJ01_BIAS_ANALYSIS", "20261130"))
    args = ap.parse_args(argv)
    warnings.filterwarnings("ignore", message="All-NaN slice encountered")
    names = [s for g in SESSIONS.values() for s in g.values()] + list(PREVIOUS.values())
    pairs = load_pairs(os.path.join(args.out, "pairs.csv"), names)

    print("SESSIONS OF 2026-11-30 (usable pairs with the Elera; median PI %, median r of the regression):")
    for g, m in SESSIONS.items():
        for b in BOARDS:
            p = pairs[m[b]]
            ok = p["ref"] > BOGUS_MAX
            lv = np.rint(p["ref"][ok]).astype(int)
            print(f"  {g} {b}: {int(ok.sum())} pairs, PI {np.median(p['pi']):.2f}, r {np.median(p['corr']):.3f} | Elera levels "
                  + " ".join(f"{k}:{int((lv == k).sum())}" for k in np.unique(lv)))
    for b in BOARDS:
        p = pairs[PREVIOUS[b]]
        print(f"  29-nov 23:31 {b}: {len(p['t'])} pairs, PI {np.median(p['pi']):.2f}, r {np.median(p['corr']):.3f}")

    # ------------------------------------------------------------------ combined reference, per session
    rows_out, by_session = [], {}
    for g, m in SESSIONS.items():
        t, dev, clock, times = read_devices(args.out, g, m["825C"])
        keep, d, al, comp, spread = combine(t, dev, g)
        t_lap = t + clock
        pg = {b: pairs[m[b]] for b in BOARDS}
        ok = ~np.isnan(comp)
        res, n_below = level_table(comp, ok, t_lap, pg, "every instant")
        res2, n_below2 = level_table(comp, ok & (spread <= AGREE_RANGE), t_lap, pg,
                                     f"devices within {AGREE_RANGE:.0f} points")
        by_session[g] = (t_lap, comp, spread, pg, res, n_below, n_below2)
        for i, tm in enumerate(times):
            rows_out.append([g, f"{t_lap[i]:.3f}", tm, "" if np.isnan(comp[i]) else f"{comp[i]:.1f}",
                             "" if np.isnan(spread[i]) else f"{spread[i]:.1f}"]
                            + [("" if n not in al or np.isnan(al[n][i]) else f"{al[n][i]:.1f}") for n in DEVICES])
    with open(os.path.join(args.out, "combined_reference.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["session", "t_epoch_s", "time_phone", "combined", "spread"] + [f"{n.lower()}_aligned" for n in DEVICES])
        wr.writerows(rows_out)

    print("\nEVALUABLE FOR THE BEND? (needs %d levels below 95 %% with the devices within %.0f points)"
          % (MIN_LEVELS_BELOW, AGREE_RANGE))
    for g, v in by_session.items():
        print(f"  {g}: levels below 95 %: {v[5]} with every instant, {v[6]} with the devices in agreement -> "
              + ("evaluable" if v[6] >= MIN_LEVELS_BELOW else "NOT EVALUABLE"))

    # ------------------------------------------------------------------ R at the same reference, two perfusions
    prev_path = os.path.join(SUBJ, "SUBJ01_BIAS_ANALYSIS", "20261129", "combined_reference.csv")
    with open(prev_path, encoding="utf-8", newline="") as f:
        prev = [(float(r["t_epoch_s"]), float(r["combined"])) for r in csv.DictReader(f) if r["combined"] not in ("", "nan")]
    pt, pc = np.array([x[0] for x in prev]), np.array([x[1] for x in prev])
    t_all = np.concatenate([v[0] for v in by_session.values()])
    c_all = np.concatenate([v[1] for v in by_session.values()])
    print("\nR AT THE SAME COMBINED REFERENCE, 29-nov (PI 4-7 %) against 30-nov (PI 0.5-1.5 %), each at its best lag:")
    print("  level: R 29-nov -> R 30-nov (difference in points of SpO2 on the shipped line) | r 30-nov | R / r 30-nov "
          "(difference left) | instants 29 / 30")
    for b in BOARDS:
        p29 = pairs[PREVIOUS[b]]
        lag29 = CORR_LAGS[int(np.argmin([np.corrcoef(pc, np.interp(pt - lag, p29["t"], p29["r"]))[0, 1] for lag in CORR_LAGS]))]
        r29 = np.interp(pt - lag29, p29["t"], p29["r"])
        k29 = np.interp(pt - lag29, p29["t"], p29["corr"])
        r30, k30, pi30, ok30 = [], [], [], []
        for g, v in by_session.items():
            dd = v[3][b]
            lag = v[4][b][1]
            inside = (v[0] - lag >= dd["t"][0]) & (v[0] - lag <= dd["t"][-1])
            near = np.array([np.min(np.abs(dd["t"] - (x - lag))) for x in v[0]]) <= 3.0   # a usable pair nearby
            r30.append(np.interp(v[0] - lag, dd["t"], dd["r"]))
            k30.append(np.interp(v[0] - lag, dd["t"], dd["corr"]))
            pi30.append(np.interp(v[0] - lag, dd["t"], dd["pi"]))
            ok30.append(inside & near)
        r30, k30, pi30, ok30 = (np.concatenate(x) for x in (r30, k30, pi30, ok30))
        print(f"  {b}:")
        for lv in range(93, 100):
            m29 = np.rint(pc) == lv
            m30 = (np.rint(c_all) == lv) & ok30
            if m29.sum() < MIN_INSTANTS or m30.sum() < MIN_INSTANTS:
                continue
            a, c = float(np.median(r29[m29])), float(np.median(r30[m30]))
            a_r, c_r = float(np.median(r29[m29] / k29[m29])), float(np.median(r30[m30] / k30[m30]))
            print(f"    {lv}: {a:.3f} -> {c:.3f} ({SHIPPED_B * (a - c):+.1f}) | r {np.median(k30[m30]):.3f}, PI "
                  f"{np.median(pi30[m30]):.1f} | {c_r:.3f} ({SHIPPED_B * (a_r - c_r):+.1f}) | {int(m29.sum())} / {int(m30.sum())}")

    print("\nWITHIN 30-nov, at a fixed Elera level (all usable pairs): Spearman of R with r, of R with PI, of R/r "
          "with PI, of r with PI")

    def sp(x, y):
        return float(np.corrcoef(np.argsort(np.argsort(x)), np.argsort(np.argsort(y)))[0, 1])

    for b in BOARDS:
        cat = {k: np.concatenate([pairs[SESSIONS[g][b]][k] for g in SESSIONS]) for k in ("ref", "r", "pi", "corr")}
        for lv in (97, 98, 99):
            m = np.rint(cat["ref"]) == lv
            r, k, pi = cat["r"][m], cat["corr"][m], cat["pi"][m]
            print(f"  {b} level {lv} (n {int(m.sum())}): {sp(r, k):+.2f}  {sp(r, pi):+.2f}  {sp(r / k, pi):+.2f}  {sp(k, pi):+.2f}")


if __name__ == "__main__":
    main()
