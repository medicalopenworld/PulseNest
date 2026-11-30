"""Adult breath-hold sessions of 2026-11-29 (SUBJ01, three boards): does the slope of SpO2 against R change
below 95 %?

Why this exists
---------------
The neonatal data do not bend between 88 and 99 % (docs/r_curve_shape_20261129.md) and the October breath-hold
sessions had two usable levels below 95 %, so the adult could not be evaluated. On 2026-11-29 Alex recorded two
sessions (23:18 and 23:31), three boards each (825C thumb, 87A4 middle, 744C little finger, right hand, three
units of Medle ST-S0163-26), fw 0.34 / lib 0.124b, HGAC on, keeping the reference between 89 and 95 % for
minutes by oscillating instead of single deep holds. Reference: one home oximeter read by VideoNest (Pixel8aACM).

Criterion (the one of the October re-analysis, written before any slope of these sessions was computed; the
time series and the counts per level had been looked at): "it bends like the simulator" if the slope of SpO2
against R in 95-99 % is at least 15 % smaller than in 89-94 %, in both sessions, on at least two of the three
boards, and for every assumed extra delay of the reference from 0 to 6 s.

What it does
------------
Reads the pairs of tools/spo2_bias_analysis.py (one row per reference reading, median R over the 8 s that end
at the reading). The oximeter is slower than our R, so the reading at t is also paired with the R of t - lag
(linear interpolation of the pairs' own R series), lag -6..8 s; the lag that maximises |correlation| is
reported per capture (negative: the oximeter is faster than our 8 s window). Per capture and integer reference level with >= 10 pairs: the median R. Per band, the
change of R per point (weighted least squares, weight = pairs), reported inverted, as points of SpO2 per unit
of R. Readings of 81-82 % in the first session are left out: 57 consecutive readings while R sat at its
baseline (0.56-0.59) and every other device at 98-99 %, i.e. the OCR reading something else.

    python experiments/apnea_r_slope_20261129.py [--pairs FILE] [--out DIR]

Outputs in --out (default next to the pairs): apnea_level_medians.csv; tables on stdout.

Result (2026-11-29)
------
Slopes as in docs/nomenclature.md 3.1: b of SpO2 = a - b R, positive, points of SpO2 per unit of R.
- Filmed Elera alone, NOT SHOWN: at lag 0 the 23:31 session has 7-13 % less slope in 95-99 % (needs 15); at lags 2-6 s
  every capture passes. The correlation peaks at lag 0 to -2 s on the six captures and falls steadily for
  positive lags, so the data do not support the lags at which it passes.
- The direction is the simulator's and it is consistent: at the best alignment the slope is 33-41 points per
  unit of R in 90-94 % and 30-36 in 95-99 % (23:31, five levels on each side), 5-13 % less slope in 95-99 %.
- 23:18 has three levels below 95 % (92-94): its low band is not evaluable, as in October.
- One slope over 89-99 %: 32-38 points per unit of R (babies 36.0, shipped 39.13).
- Added 2026-11-30, the three clip oximeters read by eye off the 257 snapshots of 23:31 (four readers, 20
  tiles re-read: 60 of 60 values equal): with the HYLOGY as the reference there is 8-24 % less slope in 95-99 % and our R
  correlates with it at 0.93-0.97 (the Elera: 0.85-0.91); with the Wellue 21-27 %; the Healthtree reads 4
  points under the Elera below 93 % and its number blinks (not usable). Same sign with every usable reference;
  the size goes from 5 to 27 % with the reference.
- Combined reference (Alex, 2026-11-30; rules in the comment above combined_reference): median of Elera, HYLOGY
  and Wellue, each shifted by its delay (1.7 / 1.3 / 0 s); the Healthtree is left out by the rule (28 % of
  frames without a number, 4.2 points under the others at <= 93 %). Our R correlates with it at 0.91-0.96.
  CRITERION MET on three boards of three, at the best lag and at 0 s: 35-43 points per unit of R in 90-94 %,
  29-33 in 95-99 %, 18-24 % less slope in 95-99 % (23-29 % at 0 s). Caveat: with only the instants where the
  three devices agree within 2 points the 89-94 % band keeps three levels and the difference goes from 11 % less
  slope in 95-99 % to 6 % more.
- Report: docs/apnea_r_slope_20261129.md.
"""
import argparse
import csv
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                 # noqa: E402

DAY = "_20261129_"
LOW, TOP = (89, 94), (95, 99)
MIN_PAIRS = 10
BOGUS_MAX = 85                 # reference readings at or below this in these sessions are OCR errors (see above)
LAGS = (-2, -1, 0, 2, 4, 6)
CORR_LAGS = range(-6, 9)
CRITERION_LAGS = (0, 2, 4, 6)
LESS_MIN_PCT = 15.0            # "it bends": the 95-99 % band has at least this much less slope than the 89-94 % one
CURVE_A, CURVE_B = 123.98, -39.13
BOARD = {"231853": "825C", "231855": "87A4", "231858": "744C", "233109": "825C", "233111": "87A4", "233115": "744C"}
GROUP = {"231853": "23:18", "231855": "23:18", "231858": "23:18", "233109": "23:31", "233111": "23:31",
         "233115": "23:31"}


def load(path):
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if DAY not in r["session"] or r["usable"] != "1" or r["r_med"] in ("", "nan"):
                continue
            out.setdefault(r["session"], []).append((int(r["t_epoch_us"]) / 1e6, float(r["ref_spo2"]),
                                                     float(r["r_med"])))
    res = {}
    for s, v in out.items():
        v.sort()
        a = np.array(v)
        res[s] = {"t": a[:, 0], "ref": a[:, 1], "r": a[:, 2]}
    return res


def lagged(d, lag):
    """(ref, R at t - lag) for the readings that are not OCR errors."""
    r = np.interp(d["t"] - lag, d["t"], d["r"])
    ok = (d["ref"] > BOGUS_MAX) & (d["t"] - lag >= d["t"][0]) & (d["t"] - lag <= d["t"][-1])
    return d["ref"][ok], r[ok], d["t"][ok]


def medians(ref, r):
    lv = np.round(ref).astype(int)
    return {int(k): (float(np.median(r[lv == k])), int((lv == k).sum())) for k in np.unique(lv)
            if (lv == k).sum() >= MIN_PAIRS}


def slope(med, band):
    """Slope b of SpO2 = a - b R in the band, points of SpO2 per unit of R, positive (docs/nomenclature.md 3.1);
    from dR per point by weighted LS; nan if < 2 levels."""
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
    """How much less slope the band of higher SpO2 has, in % of the slope of the band of lower SpO2."""
    return 100.0 * (1.0 - hi / lo) if np.isfinite(lo) and np.isfinite(hi) and lo else math.nan


def clip_oximeters(path, data, key):
    """The three clip oximeters read by eye off the 23:31 snapshots (one every 2 s): each against the filmed
    one (Elera H100), and the slope of our R with each of them as the reference."""
    import datetime
    names = (("hylogy_spo2", "HYLOGY"), ("healthtree_spo2", "Healthtree"), ("wellue_spo2", "Wellue"))
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    day = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone(datetime.timedelta(hours=1)))
    t = np.array([day.timestamp() + int(r["time"][:2]) * 3600 + int(r["time"][3:5]) * 60 + int(r["time"][6:])
                  for r in rows], float)
    boards = [s for s in sorted(data) if GROUP[key(s)] == "23:31"]
    el = data[boards[0]]                                   # the Elera readings are the same in the three captures
    print("\nCLIP OXIMETERS, session 23:31, read by eye off %d snapshots (phone clock, not corrected: +0.5 to "
          "+0.8 s):" % len(rows))
    for col, name in names:
        ok = np.array([r[col].strip().isdigit() for r in rows])
        v = np.array([int(r[col]) if r[col].strip().isdigit() else 0 for r in rows], float)
        tt, vv = t[ok], v[ok]
        cs = []
        for lag in range(-10, 11, 2):                      # device(t) against Elera(t - lag)
            e = np.interp(tt - lag, el["t"], el["ref"])
            cs.append(float(np.corrcoef(vv, e)[0, 1]))
        lag_e = range(-10, 11, 2)[int(np.argmax(cs))]
        e = np.interp(tt - lag_e, el["t"], el["ref"])
        diff = vv - e
        low = e <= 93
        print(f"  {name}: {int(ok.sum())} readings, range {int(vv.min())}-{int(vv.max())}; against the Elera: best "
              f"at {lag_e:+d} s (corr {max(cs):.2f}; at 0 s {cs[5]:.2f}); device - Elera median {np.median(diff):+.1f} "
              f"(Elera >= 96: {np.median(diff[e >= 96]):+.1f}; Elera <= 93: {np.median(diff[low]):+.1f}, n {int(low.sum())})")
        for s in boards:
            d = data[s]
            cb = []
            for lag in CORR_LAGS:
                r = np.interp(tt - lag, d["t"], d["r"])
                cb.append(float(np.corrcoef(vv, r)[0, 1]))
            lag_b = CORR_LAGS[int(np.argmin(cb))]
            r = np.interp(tt - lag_b, d["t"], d["r"])
            med = medians(vv, r)
            lo, nlo = slope(med, (LOW[0] - 6, LOW[1]))
            hi, nhi = slope(med, TOP)
            al, _ = slope(med, (LOW[0] - 6, TOP[1]))
            print(f"    our R on {BOARD[key(s)]} with it as reference (lag {lag_b:+d} s, corr {min(cb):.2f}): below 95 % "
                  f"{lo:6.1f} ({nlo} levels) | 95-99 % {hi:6.1f} ({nhi}) | all {al:6.1f} | {less_pct(lo, hi):+5.1f} % less slope in 95-99 % | levels "
                  + " ".join(f"{k}:{med[k][0]:.3f}" for k in sorted(med)))


# ----------------------------------------------------------------------------- combined reference (2026-11-30)
# Alex, 2026-11-30: none of the four home oximeters is a reference on its own; combine them. Rules fixed before
# any slope was computed with the result (the devices' mutual delays had been looked at, never against our R):
#   - grid = the snapshots of 23:31 (one every 2 s); the filmed Elera from its OCR reading nearest in phone time;
#   - delays between devices from their pairwise cross-correlation (1 s steps), least squares; our R takes no part;
#   - a device is left out if its number is missing in more than 20 % of the frames, or if its median distance to
#     the median of the other three exceeds 3 points in some band of the reference;
#   - reference = median of the remaining devices, each shifted to the fastest one's clock; offsets not removed;
#   - per instant, the spread of the devices; the analysis is run on every instant and on those within 2 points;
#   - same criterion as above (top slope at least 15 % smaller, on at least two of three boards).
COMBINED_SESSION = "SUBJ01_ERRENIEGA_20261129_233109"      # its reference_spo2.csv carries the Elera readings
MISSING_MAX, DISTANCE_MAX, AGREE_RANGE = 0.20, 3.0, 2.0
DEVICE_LAGS = range(-12, 13)
MIN_INSTANTS = 5                                           # 10 s at a level, as MIN_PAIRS at one reading per second
BANDS_CHECK = ((0, 93), (94, 96), (97, 100))


def _xcorr_lag(a, b):
    """Lag (s) at which a(t) best matches b(t - lag) on a 1 s grid, and the correlations at that lag and at 0."""
    cs = []
    for lag in DEVICE_LAGS:
        x, y = (a[lag:], b[:len(b) - lag]) if lag >= 0 else (a[:lag], b[-lag:])
        cs.append(float(np.corrcoef(x, y)[0, 1]))
    k = int(np.argmax(cs))
    return DEVICE_LAGS[k], cs[k], cs[list(DEVICE_LAGS).index(0)]


def combined_reference(out_dir, data, key):
    import datetime
    import glob
    sess = os.path.join(B.SESSIONS_DIR, "SUBJ01", COMBINED_SESSION, "reference_spo2.csv")
    with open(sess, encoding="utf-8") as f:
        ocr = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    phone = np.array([int(r["phone_ts"]) for r in ocr]) / 1e3
    laptop = np.array([int(r["t_epoch_us"]) for r in ocr]) / 1e6
    elera = np.array([float(r["spo2"]) for r in ocr])
    clock = float(np.median(laptop - phone))               # laptop = phone + clock (transit included)
    day = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone(datetime.timedelta(hours=1))).timestamp()
    snap = {}
    for f in glob.glob(os.path.join(B.SESSIONS_DIR, "SUBJ01", "VideoNest", "Snapshots", "*_20261129_*.jpg")):
        h, ms = os.path.basename(f).split("_")[4], os.path.basename(f).split("_")[5][:3]
        snap[f"{h[:2]}:{h[2:4]}:{h[4:]}"] = day + int(h[:2]) * 3600 + int(h[2:4]) * 60 + int(h[4:]) + int(ms) / 1e3
    with open(os.path.join(out_dir, "clip_oximeters_eye.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    t = np.array([snap[r["time"]] for r in rows])          # phone clock

    def col(c):
        return np.array([float(r[c]) if r[c].strip().isdigit() else np.nan for r in rows])

    dev = {"Elera": elera[[int(np.argmin(np.abs(phone - x))) for x in t]], "HYLOGY": col("hylogy_spo2"),
           "Wellue": col("wellue_spo2"), "Healthtree": col("healthtree_spo2")}
    names = list(dev)
    grid = np.arange(t[0], t[-1], 1.0)
    ser = {n: np.interp(grid, t[~np.isnan(v)], v[~np.isnan(v)]) for n, v in dev.items()}

    print("\nCOMBINED REFERENCE, session 23:31, %d snapshots; laptop clock = phone clock %+.2f s" % (len(t), clock))
    print("  pairwise delay (s; positive = the first is later), correlation at it and at 0:")
    pair = {}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            pair[(i, j)] = _xcorr_lag(ser[names[i]], ser[names[j]])
            print(f"    {names[i]:10s} - {names[j]:10s}: {pair[(i, j)][0]:+3d}   {pair[(i, j)][1]:.3f}   {pair[(i, j)][2]:.3f}")

    def delays(use):
        idx = [names.index(n) for n in use]
        eq, rhs = [], []
        for (i, j), (lag, _c, _c0) in pair.items():
            if i in idx and j in idx:
                row = np.zeros(len(use))
                row[idx.index(i)], row[idx.index(j)] = 1.0, -1.0
                eq.append(row)
                rhs.append(lag)
        eq.append(np.ones(len(use)))                       # gauge: delays sum to zero, re-referenced below
        rhs.append(0.0)
        d, *_ = np.linalg.lstsq(np.array(eq), np.array(rhs), rcond=None)
        d = d - d.min()                                    # the fastest device is the clock
        return dict(zip(use, d))

    def shifted(use, d):
        """Each device at the instants t on the fastest device's clock: value_i(t + d_i)."""
        out = {}
        for n in use:
            ok = ~np.isnan(dev[n])
            v = np.interp(t + d[n], t[ok], dev[n][ok])
            gap = np.array([np.min(np.abs(t[ok] - (x + d[n]))) for x in t]) > 3.0   # no reading within 3 s
            v[gap] = np.nan
            out[n] = v
        return out

    d4 = delays(names)
    al4 = shifted(names, d4)
    print("  delays, four devices: " + ", ".join(f"{n} {d4[n]:+.1f} s" for n in names))
    print("  exclusion rule (missing > %.0f %% of frames, or median distance to the median of the other three > %.0f "
          "points in a band):" % (100 * MISSING_MAX, DISTANCE_MAX))
    keep = []
    for n in names:
        miss = float(np.isnan(dev[n]).mean())
        others = np.nanmedian(np.array([al4[m] for m in names if m != n]), axis=0)
        dist = []
        for lo, hi in BANDS_CHECK:
            m = (others >= lo) & (others <= hi + 0.5) & ~np.isnan(al4[n])
            dist.append(float(np.median(al4[n][m] - others[m])) if m.sum() >= MIN_INSTANTS else math.nan)
        out_rule = miss > MISSING_MAX or np.nanmax(np.abs(dist)) > DISTANCE_MAX
        print(f"    {n:10s}: missing {100 * miss:4.1f} %; distance <=93 / 94-96 / >=97: "
              + " / ".join(f"{x:+.1f}" for x in dist) + ("   -> LEFT OUT" if out_rule else ""))
        if not out_rule:
            keep.append(n)

    d = delays(keep)
    al = shifted(keep, d)
    stack = np.array([al[n] for n in keep])
    comp = np.nanmedian(stack, axis=0)
    spread = np.nanmax(stack, axis=0) - np.nanmin(stack, axis=0)
    comp4 = np.nanmedian(np.array([al4[n] for n in names]), axis=0)
    print("  kept: " + ", ".join(f"{n} (delay {d[n]:+.1f} s)" for n in keep))
    print(f"  spread of the kept devices per instant: median {np.median(spread):.1f}, within {AGREE_RANGE:.0f} points in "
          f"{100 * (spread <= AGREE_RANGE).mean():.0f} % of the instants, beyond 3 in {100 * (spread > 3).mean():.0f} %")
    for n in keep:
        print(f"    {n:10s} - combined: median {np.nanmedian(al[n] - comp):+.1f}, mean |.| "
              f"{np.nanmean(np.abs(al[n] - comp)):.2f}")
    t_lap = t + clock
    with open(os.path.join(out_dir, "combined_reference.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["t_epoch_s", "time_phone", "combined", "spread"] + [f"{n.lower()}_aligned" for n in keep]
                    + ["combined_four"])
        for i, r in enumerate(rows):
            wr.writerow([f"{t_lap[i]:.3f}", r["time"], f"{comp[i]:.1f}", f"{spread[i]:.1f}"]
                        + [("" if np.isnan(al[n][i]) else f"{al[n][i]:.1f}") for n in keep] + [f"{comp4[i]:.1f}"])

    boards = [s for s in sorted(data) if GROUP[key(s)] == "23:31"]

    def table(ref, mask, label):
        lv_all = np.rint(ref[mask]).astype(int)
        print(f"  {label}: {int(mask.sum())} instants; per level "
              + " ".join(f"{k}:{int((lv_all == k).sum())}" for k in np.unique(lv_all)))
        rats = {}
        for s in boards:
            dd = data[s]
            cb = [float(np.corrcoef(ref[mask], np.interp(t_lap[mask] - lag, dd["t"], dd["r"]))[0, 1])
                  for lag in CORR_LAGS]
            best = CORR_LAGS[int(np.argmin(cb))]
            line, lev = [], ""
            for tag, lag in (("best", best), (0, 0), (2, 2), (4, 4)):
                r = np.interp(t_lap[mask] - lag, dd["t"], dd["r"])
                med = {int(k): (float(np.median(r[lv_all == k])), int((lv_all == k).sum())) for k in np.unique(lv_all)
                       if (lv_all == k).sum() >= MIN_INSTANTS}
                lo, nlo = slope(med, LOW)
                hi, nhi = slope(med, TOP)
                whole, _ = slope(med, (LOW[0], TOP[1]))
                rats[(s, tag)] = less_pct(lo, hi)
                line.append(f"lag {lag:+d}: {lo:6.1f} ({nlo}) | {hi:6.1f} ({nhi}) | {whole:6.1f} | {less_pct(lo, hi):+5.1f} %")
                if tag == "best":
                    lev = " ".join(f"{k}:{med[k][0]:.3f}({CURVE_A + CURVE_B * med[k][0] - k:+.1f})" for k in sorted(med))
            print(f"    {BOARD[key(s)]} (corr {min(cb):.2f} at {best:+d} s)  " + "  ||  ".join(line))
            print(f"         levels at the best lag, median R (error of the shipped line): {lev}")
        return rats

    print(f"  slope of SpO2 against R, points per unit of R: {LOW[0]}-{LOW[1]} % (levels) | {TOP[0]}-{TOP[1]} % | all | "
          f"% less slope in {TOP[0]}-{TOP[1]} %; a level needs {MIN_INSTANTS} instants")
    ok = ~np.isnan(comp)
    r_all = table(comp, ok, "combined reference, every instant")
    table(comp, ok & (spread <= AGREE_RANGE), f"combined reference, devices within {AGREE_RANGE:.0f} points")
    table(comp4, ~np.isnan(comp4), "check: median of the four devices")
    n_best = sum(1 for s in boards if r_all[(s, "best")] >= LESS_MIN_PCT)
    n_zero = sum(1 for s in boards if r_all[(s, 0)] >= LESS_MIN_PCT)
    print(f"  CRITERION on the combined reference (>= {LESS_MIN_PCT:.0f} % less slope in {TOP[0]}-{TOP[1]} % on >= 2 of 3 boards): best lag {n_best} of 3, "
          f"lag 0: {n_zero} of 3 -> " + ("IT BENDS like the simulator" if min(n_best, n_zero) >= 2 else
                                         "NOT SHOWN" if max(n_best, n_zero) < 2 else "DEPENDS ON THE LAG"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pairs", default=os.path.join(B.SESSIONS_DIR, "SUBJ01", "SUBJ01_BIAS_ANALYSIS", "20261129",
                                                    "pairs.csv"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    out_dir = args.out or os.path.dirname(args.pairs)
    data = load(args.pairs)
    key = lambda s: s.rsplit("_", 1)[1]                    # noqa: E731

    print("Pairs per reference level (usable, OCR errors <= %d left out), lag 0:" % BOGUS_MAX)
    for s in sorted(data):
        ref, r, _ = lagged(data[s], 0)
        lv = np.round(ref).astype(int)
        bogus = int((data[s]["ref"] <= BOGUS_MAX).sum())
        print(f"  {GROUP[key(s)]} {BOARD[key(s)]}: " + "  ".join(f"{k}:{int((lv == k).sum())}" for k in np.unique(lv))
              + f"   (left out: {bogus})")

    print("\nCorrelation of the reference with R(t - lag), lag %d..%d s; the oximeter's extra delay is where "
          "|corr| peaks (negative: it is faster than our 8 s window):" % (CORR_LAGS[0], CORR_LAGS[-1]))
    best = {}
    for s in sorted(data):
        cs = []
        for lag in CORR_LAGS:
            ref, r, _ = lagged(data[s], lag)
            cs.append(float(np.corrcoef(ref, r)[0, 1]))
        best[s] = CORR_LAGS[int(np.argmin(cs))]
        print(f"  {GROUP[key(s)]} {BOARD[key(s)]}: " + " ".join(f"{c:+.2f}" for c in cs) + f"   best lag {best[s]:+d} s")

    rows = []
    print(f"\nSlope of SpO2 against R, points per unit of R: {LOW[0]}-{LOW[1]} % | {TOP[0]}-{TOP[1]} % | "
          f"{LOW[0]}-{TOP[1]} % | % less slope in {TOP[0]}-{TOP[1]} % (bends like the simulator if >= {LESS_MIN_PCT:.0f})")
    verdict = {}
    for lag in LAGS:
        print(f"  lag {lag} s")
        for s in sorted(data):
            ref, r, _ = lagged(data[s], lag)
            med = medians(ref, r)
            lo, nlo = slope(med, LOW)
            hi, nhi = slope(med, TOP)
            al, _ = slope(med, (LOW[0], TOP[1]))
            rat = less_pct(lo, hi)
            verdict[(lag, s)] = rat
            print(f"    {GROUP[key(s)]} {BOARD[key(s)]}: {lo:7.1f} ({nlo} levels) | {hi:7.1f} ({nhi}) | {al:7.1f} | "
                  f"{rat:+5.1f} %")
            for k in sorted(med):
                rows.append([GROUP[key(s)], BOARD[key(s)], lag, k, med[k][1], round(med[k][0], 5),
                             round(CURVE_A + CURVE_B * med[k][0] - k, 3)])

    print("\nCRITERION (>= %.0f %% less slope in 95-99 %% in both sessions, on >= 2 of 3 boards, at every lag %s):"
          % (LESS_MIN_PCT, list(CRITERION_LAGS)))
    ok_all = True
    for lag in CRITERION_LAGS:
        per = {}
        for s in sorted(data):
            per.setdefault(GROUP[key(s)], []).append(verdict[(lag, s)] >= LESS_MIN_PCT)
        line = {g: sum(v) for g, v in per.items()}
        ok = all(n >= 2 for n in line.values())
        ok_all &= ok
        print(f"  lag {lag} s: boards that bend " + ", ".join(f"{g}: {n} of 3" for g, n in line.items())
              + f" -> {'yes' if ok else 'no'}")
    print("  -> " + ("IT BENDS like the simulator" if ok_all else "NOT SHOWN"))

    print("\nMedian R and error of the shipped line (not clamped) per level, at each capture's best lag:")
    for s in sorted(data):
        ref, r, _ = lagged(data[s], best[s])
        med = medians(ref, r)
        print(f"  {GROUP[key(s)]} {BOARD[key(s)]} (lag {best[s]} s): "
              + "  ".join(f"{k}: {med[k][0]:.3f} ({CURVE_A + CURVE_B * med[k][0] - k:+.1f})" for k in sorted(med)))

    clips = os.path.join(out_dir, "clip_oximeters_eye.csv")
    if os.path.exists(clips):
        clip_oximeters(clips, data, key)
        combined_reference(out_dir, data, key)

    with open(os.path.join(out_dir, "apnea_level_medians.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["session", "board", "lag_s", "ref_level", "pairs", "r_median", "shipped_line_error"])
        wr.writerows(rows)


if __name__ == "__main__":
    main()
