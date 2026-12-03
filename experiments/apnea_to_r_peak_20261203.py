"""Why the peak of R comes two minutes after breathing stops (2026-12-03, asked by Alex).

Why this exists
---------------
Alex, watching R on the fleet viewer with six probes on warm hands (PI 1-2 %): a breath-hold of about 100 s, and
the peak of R about 120 s after he stopped breathing. Question: why so late.

What this script does
  1. Reads block 3 of the six-finger test of 2026-12-02 (22:51-23:46, deep breath-holds throughout; the first
     26 min have both hands warm) at 25 Hz and measures the SHAPE of every breath-hold cycle of R: how long R
     rises, how fast it falls, how far the left hand is behind the right.
  2. Runs a textbook oxygen-store model of a breath-hold (alveolar gas + venous blood, Severinghaus dissociation
     curve, transport delay to the finger, the library's 6 s window) to see what the chain of delays predicts.
     Its parameters are ASSUMED (an 80 kg adult at rest), not measured on the subject.

  3. Reads block 4 (2026-12-03, 13:33-14:00), recorded by Alex to answer what block 3 could not: breathing by
     the clock. Three cycles of 5 min starting at 13:40, 13:45 and 13:55: 2 min without breathing, 2 min with
     one single breath every 30 s, 1 min breathing normally (13:50-13:55: no breath-holds). Both hands cold at
     the start; the right one warms first (PI 1.5-5 % from 13:40), the left one stays cold through the first two
     cycles (PI 0.2-1.1 %) and is warm in the third (PI 2-3 %). The times of the breaths are the clock's, as
     Alex followed it: no key was pressed, so they are good to a few seconds.
  4. Left hand minus right hand against the saturation level (blocks 3 and 4): pairs of 1 s, the left hand read
     later by its own delay, split by the right hand's R. Thresholds chosen on seeing the data.

What blocks 1 to 3 could not do: they carry no mark of when breathing stopped or resumed. The respiratory
modulation of the PPG baseline was tried as a mark (0.16-0.5 Hz, common to the six probes) and is not clean
enough on those recordings to date a breath-hold to the second: quiet runs come out at 45 to 95 s depending on
the threshold. The absolute times of parts 1 and 2 are therefore Alex's (100 s, 120 s).

    python experiments/apnea_to_r_peak_20261203.py

Caches: captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261202/block3_25hz.npz and .../20261203/block4_25hz.npz;
figures in their figs/ folders (apnea_to_r_peak.png, block4_timed_breath_holds.png). None is versioned.

Result (2026-12-03; one adult, provisional)
------
- The peak of R is not a latency: R climbs during the whole breath-hold and turns when blood from the first
  breath reaches the finger. 120 s = the 100 s of the hold + about 20 s (lungs to finger, mixing, half the 6 s
  window). Model: lowest reading 16-17 s after the first breath whatever the hold's length (40 to 120 s).
- Recorded, five full holds with both hands warm: R rises for 66 to 78 s (median 73) before its peak and falls by
  half in 4 to 13 s. With the peak at 120 s, R left its baseline about 45 s after the last breath; the model with
  a deep breath in gives 46 s.
- Depth: peaks of R 0.88 to 1.18 (89 to 78 % on the library curve, extrapolated below 85 %). The model gives 88 %
  after 100 s on full lungs and 62 % on a normal breath: a hold of 100 s is a full-lungs hold.
- Left hand 3 to 16 s later than the right with both warm.
- Report: docs/low_perfusion_estimator_and_delay_20261201.md section 2e.

Result of block 4, breathing by the clock (2026-12-03; three cycles, one adult, provisional)
------
- Right hand (warm), from the last breath: R leaves its lowest value by 0.03 at 47 to 59 s, is half way up at
  96 to 106 s, and turns 21 to 29 s after the first breath (R 0.90 to 1.03 after 2 min). The model of part 2
  said 46 s and 16-17 s.
- Every single breath turns R: 22 to 31 s after the breath in the first two cycles, 16 to 21 s in the third
  (warmer hand). Within the right hand the finger with the lowest PI (1.2-1.5 %) turns 2 to 4 s after the other
  two (2.3 and 4.8 %; 7 s at one breath): the delay belongs to the hand far more than to the finger's PI.
- Left hand: 57 to 69 s from a breath to the turn of R at PI 0.7-1.1 % (38 s behind the right), 31 to 44 s at
  PI 2-3 % (20 s behind). In the first cycle its r is below the 0.8 gate during the hold.
- After breathing normally again R is half way down at 21 to 37 s (right) and 36 to 54 s (left).
- Level: the left hand reads higher than the right, and more so when desaturated. Block 3 before the ice:
  +0.8 to +1.1 points with the right hand's R below 0.62, +0.7 to +1.4 above 0.80. Block 3 after the ice
  (r >= 0.98): +2.2 to +2.9 and +5.0 to +5.7. Block 4, third cycle (left hand cold 15 min before, now PI
  2.5-2.8 %, r 0.997): +1.1 to +2.1 (under 40 s of data) and +2.6 to +3.4.
- Report: section 2f.
"""
import glob
import os
import sys
from multiprocessing import Pool

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                            # noqa: E402
import numpy as np                                         # noqa: E402
from scipy.signal import butter, find_peaks, sosfiltfilt   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import spo2_bias_analysis as B                  # noqa: E402

ROOT = os.path.join(B.SESSIONS_DIR, "SUBJ01")
OUT = os.path.join(ROOT, "SUBJ01_BIAS_ANALYSIS", "20261202")
OUT4 = os.path.join(ROOT, "SUBJ01_BIAS_ANALYSIS", "20261203")
SESS = {"825C": "SUBJ01_ERRENIEGA_20261202_225058", "87A4": "SUBJ01_ERRENIEGA_20261202_225100",
        "744C": "SUBJ01_ERRENIEGA_20261202_225102", "8850": "SUBJ01_ERRENIEGA_20261202_225104",
        "7484": "SUBJ01_ERRENIEGA_20261202_225107", "73FC": "SUBJ01_ERRENIEGA_20261202_225109"}
SESS4 = {"825C": "SUBJ01_ERRENIEGA_20261203_133309", "87A4": "SUBJ01_ERRENIEGA_20261203_133310",
         "744C": "SUBJ01_ERRENIEGA_20261203_133313", "8850": "SUBJ01_ERRENIEGA_20261203_133315",
         "7484": "SUBJ01_ERRENIEGA_20261203_133317", "73FC": "SUBJ01_ERRENIEGA_20261203_133319"}
T0_4 = 1796301600.0               # 2026-12-03 13:40:00 +01:00, the first "last breath" of block 4
HOLDS4 = (0.0, 300.0, 900.0)      # seconds from T0_4: 13:40, 13:45, 13:55
HOLD_S, BREATHS4 = 120.0, (120.0, 150.0, 180.0, 210.0, 240.0)   # single breaths; from 240 s breathing normally
LEFT, RIGHT = ("825C", "87A4", "744C"), ("8850", "7484", "73FC")
COLS = ("LED1_SUB", "LED2_SUB", "R", "PI", "HR3", "PPG", "R_METHOD2_REG_CORR")
DEC, FS = 20, 25.0                # 500 Hz -> 25 Hz
CURVE_A, CURVE_B = 123.98, 39.13
WARM_MIN = 26.0                   # both hands warm up to here (ice on the left hand after)
PROMINENCE, ONSET_STEP = 0.15, 0.03
LEVEL_R_MIN, LEVEL_LO, LEVEL_HI = 0.98, 0.62, 0.80   # part 4: both hands' r, and the right hand's R that splits


# ------------------------------------------------------------------------------------------- recording
def _parse(item):
    name, sess = item
    data = {c: [] for c in COLS}
    ar, at, base, idx = [], [], 0, None
    for path in sorted(glob.glob(os.path.join(ROOT, sess, "*_p[0-9][0-9].csv"))):
        n = 0
        with open(path, encoding="utf-8", newline="") as f:
            for line in f:
                if line[0] == "#":
                    if line.startswith("# @row ") and " clock: " in line:
                        ar.append(base + int(line.split()[2]))
                        at.append(int(line.split("host_epoch_us=")[1].split()[0]))
                    continue
                if line.startswith("LED2,"):
                    h = line.strip().split(",")
                    idx = [h.index(c) for c in COLS]
                    continue
                v = line.split(",")
                try:
                    vals = [float(v[i]) for i in idx]
                except (ValueError, IndexError):
                    continue
                for c, x in zip(COLS, vals):
                    data[c].append(x)
                n += 1
        base += n
    n = len(data["R"])
    t = np.interp(np.arange(n, dtype=float), np.array(ar, float), np.array(at, float)) / 1e6
    m = n // DEC * DEC
    out = {"t": t[:m].reshape(-1, DEC).mean(axis=1)}
    for c in COLS:
        out[c] = np.array(data[c][:m]).reshape(-1, DEC).mean(axis=1)
    return name, out


def grid(sess, cache):
    """The six probes on one 25 Hz time base: epoch seconds g, and per probe R (low-passed at 0.5 Hz), PI and r."""
    if not os.path.exists(cache):
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with Pool(6) as pool:
            res = dict(pool.map(_parse, sess.items()))
        np.savez(cache, **{f"{k}|{c}": v for k, d in res.items() for c, v in d.items()})
    z = np.load(cache)
    g = np.arange(max(z[f"{k}|t"][0] for k in sess), min(z[f"{k}|t"][-1] for k in sess), 1 / FS)
    lp = butter(2, 0.5, "low", fs=FS, output="sos")

    def col(k, c):
        v = z[f"{k}|{c}"]
        ok = np.isfinite(v)
        return np.interp(g, z[f"{k}|t"][ok], v[ok])
    return dict(g=g, R={k: sosfiltfilt(lp, col(k, "R")) for k in sess}, PI={k: col(k, "PI") for k in sess},
                RC={k: col(k, "R_METHOD2_REG_CORR") for k in sess})


def load():
    G = grid(SESS, os.path.join(OUT, "block3_25hz.npz"))
    return G["g"] - G["g"][0], np.mean([G["R"][k] for k in RIGHT], axis=0), np.mean([G["R"][k] for k in LEFT], axis=0)


def cycles(ts, Rr, Rl):
    """One row per peak of the right hand's R with a prominence of PROMINENCE, both hands warm."""
    pk, _ = find_peaks(Rr, prominence=PROMINENCE, distance=int(15 * FS))
    pk = [p for p in pk if ts[p] < WARM_MIN * 60]
    rows = []
    for n, p in enumerate(pk):
        lo = pk[n - 1] if n else 0
        lo = max(lo, p - int(200 * FS))
        b = lo + int(np.argmin(Rr[lo:p]))                      # the trough before the peak
        above = np.nonzero(Rr[b:p] < Rr[b] + ONSET_STEP)[0]
        onset = b + (above[-1] if len(above) else 0)           # last time R was within the step of the trough
        hi = pk[n + 1] if n + 1 < len(pk) else min(len(Rr) - 1, p + int(120 * FS))
        tr = p + int(np.argmin(Rr[p:hi]))                      # the trough after the peak
        half = Rr[p] - 0.5 * (Rr[p] - Rr[tr])
        t_half = np.nonzero(Rr[p:tr + 1] <= half)[0]
        seg = Rl[p - int(5 * FS):p + int(70 * FS)]
        rows.append(dict(t_peak=ts[p], base=Rr[b], peak=Rr[p], first=(Rr[b] < 0.62),
                         rise=ts[p] - ts[onset], trough_to_peak=ts[p] - ts[b],
                         fall_half=(t_half[0] / FS if len(t_half) else np.nan), fall=ts[tr] - ts[p],
                         drop=Rr[p] - Rr[tr], left_lag=np.argmax(seg) / FS - 5.0,
                         slope=float(np.max(np.gradient(Rr[onset:p + 1], 1 / FS))) if p > onset else np.nan))
    return rows


# ------------------------------------------------------------------------- block 4: breathing by the clock
def _lag(a, b, i0, i1, lags):
    """Seconds by which b follows a over samples i0..i1 (best correlation), and that correlation."""
    best = (-9.0, 0.0)
    for L in lags:
        s = int(L * FS)
        if i0 + s < 0:
            continue
        if i1 + s >= len(b):
            break
        c = np.corrcoef(a[i0:i1], b[i0 + s:i1 + s])[0, 1]
        if c > best[0]:
            best = (c, L)
    return best[1], best[0]


def _first_peak(ts, x, lo, hi):
    """Time of the first local maximum of x between lo and hi (prominence 0.02), or NaN."""
    a, e = int(np.searchsorted(ts, lo - 15)), int(np.searchsorted(ts, hi + 15))
    pk, _ = find_peaks(x[a:e], prominence=0.02, distance=int(8 * FS))
    t = [ts[a + p] for p in pk if lo <= ts[a + p] < hi]
    return t[0] if t else float("nan")


def timed(G):
    """One row per cycle and per probe or hand (median of its three probes). Times in seconds."""
    ts = G["g"] - T0_4
    R = dict(G["R"])
    R["RIGHT"] = np.median([G["R"][k] for k in RIGHT], axis=0)
    R["LEFT"] = np.median([G["R"][k] for k in LEFT], axis=0)

    def ix(a):
        return int(np.searchsorted(ts, a))
    rows = []
    for b in HOLDS4:
        end = min(b + 330, ts[-1] - 1)
        hand_lag, hand_corr = _lag(R["RIGHT"], R["LEFT"], ix(b), ix(end - 90 if end - 90 > b + 200 else end - 5),
                                   np.arange(-20, 91, 1.0))
        for name, x in R.items():
            lo = ix(b - 10) + int(np.argmin(x[ix(b - 10):ix(b + 90)]))          # lowest R around the last breath
            pk = ix(b + 100) + int(np.argmax(x[ix(b + 100):ix(b + 175)]))       # the peak that ends the hold
            onset = lo + np.nonzero(x[lo:pk] < x[lo] + ONSET_STEP)[0][-1]
            half = lo + np.nonzero(x[lo:pk] < x[lo] + 0.5 * (x[pk] - x[lo]))[0][-1]
            a = ix(b + 240)                                                     # breathing normally from here
            hi = a + int(np.argmax(x[a:ix(b + 280)]))
            tr = hi + int(np.argmin(x[hi:ix(end)]))
            dn = np.nonzero(x[hi:tr + 1] <= x[tr] + 0.5 * (x[hi] - x[tr]))[0]
            shift = 0.0 if name in RIGHT or name == "RIGHT" else hand_lag
            turns = [_first_peak(ts, x, b + br + 10 + shift, b + br + 40 + shift) - b - br for br in BREATHS4]
            row = dict(hold=b, name=name, base=x[lo], onset=ts[onset] - b, half=ts[half] - b, peak=x[pk],
                       t_peak=ts[pk] - b, turns=turns, fall_half=(ts[hi + dn[0]] - b - 240 if len(dn) else np.nan),
                       hand_lag=hand_lag, hand_corr=hand_corr)
            if name in G["PI"]:
                for tag, (u, v) in (("hold", (b, b + HOLD_S)), ("singles", (b + HOLD_S, b + 240))):
                    row["pi_" + tag] = float(np.median(G["PI"][name][ix(u):ix(v)]))
                    row["r_" + tag] = float(np.median(G["RC"][name][ix(u):ix(v)]))
            rows.append(row)
    return ts, R, rows


# ------------------------------------------------- left hand minus right hand against the saturation level
def aligned(G, t_lo, t_hi, win=240.0, step=120.0):
    """Pairs of 1 s: mean R of the right hand at t and R of each left probe at t + its delay (cross-correlation
    over 'win' seconds; the central 'step' seconds of each window are kept). t_lo, t_hi from the grid's start.
    Columns: right R, left R, left PI, left r, lowest r of the right hand, delay."""
    ref = np.mean([G["R"][k] for k in RIGHT], axis=0)
    ref_rc = np.min([G["RC"][k] for k in RIGHT], axis=0)
    out = {k: [] for k in LEFT}
    a = t_lo
    while a + win <= t_hi + 1:
        i0, i1 = int(a * FS), int((a + win) * FS)
        j0 = i0 + int((win - step) / 2 * FS)
        j1 = j0 + int(step * FS)
        for k in LEFT:
            L, c = _lag(ref, G["R"][k], i0, i1, np.arange(-10, 91, 1.0))
            s = int(L * FS)
            if c > 0.5 and j1 + s < len(ref):
                u, v = slice(j0, j1, int(FS)), slice(j0 + s, j1 + s, int(FS))
                out[k].append(np.c_[ref[u], G["R"][k][v], G["PI"][k][v], G["RC"][k][v], ref_rc[u],
                                    np.full(len(ref[u]), L)])
        a += step
    return {k: (np.vstack(v) if v else np.empty((0, 6))) for k, v in out.items()}


def level_table(title, G, t_lo, t_hi, **kw):
    print(f"  {title}")
    for k, v in aligned(G, t_lo, t_hi, **kw).items():
        v = v[(v[:, 3] >= LEVEL_R_MIN) & (v[:, 4] >= LEVEL_R_MIN)] if len(v) else v
        if len(v) < 60:
            print(f"    {k}: {len(v)} s with r >= {LEVEL_R_MIN} in both hands, not enough")
            continue
        d = -CURVE_B * (v[:, 1] - v[:, 0])                        # left minus right, points of SpO2

        def part(m):                                              # points, and left R as a fraction of right R
            if m.sum() < 20:
                return f"  nan ({m.sum()} s)"
            return f"{d[m].mean():+.1f}, left R = {v[m, 1].mean() / v[m, 0].mean():.2f} of right ({m.sum()} s)"
        print(f"    {k}: {len(v):4d} s | all {d.mean():+.1f} | right R < {LEVEL_LO}: {part(v[:, 0] < LEVEL_LO)} | "
              f"right R > {LEVEL_HI}: {part(v[:, 0] > LEVEL_HI)} | PI {np.median(v[:, 2]):.2f} "
              f"r {np.median(v[:, 3]):.3f} delay {np.median(v[:, 5]):.0f} s")


# ----------------------------------------------------------------------------------------------- model
def sat(p):
    """Severinghaus: fractional saturation of haemoglobin at PO2 = p mmHg (pH 7.40, 37 C)."""
    p = np.maximum(p, 1e-3)
    return 1.0 / (1.0 + 23400.0 / (p ** 3 + 150.0 * p))


def model(v_lung, pao2_0, dur_s=100.0, total_s=200.0, vo2=0.28, q=5.5, v_ven=3.5, shunt=0.05, transit_s=15.0,
          mix_s=5.0, window_s=6.0, dt=0.05):
    """Breath-hold of dur_s starting with v_lung litres of alveolar gas at pao2_0 mmHg, then air again.

    Alveolar gas and a mixed venous pool exchange oxygen through the lung capillaries; the tissues take vo2
    (L/min, STPD) from the blood at cardiac output q (L/min). Returns t, SaO2 leaving the lungs, SaO2 at the
    finger (pure delay transit_s, then first-order mixing mix_s) and what a 6 s window shows of it (all in %)."""
    k = (713.0 / 760.0) * (273.0 / 310.0)                    # litres STPD per litre BTPS
    cap = 201.0                                              # ml O2 per litre of blood at 100 % (Hb 15 g/dL)

    def content(p, shift):
        return cap * sat(p * shift) + 0.03 * p

    n = int(total_s / dt)
    t = np.arange(n) * dt
    f = pao2_0 / 713.0
    n_o2 = f * v_lung * k * 1000.0                           # ml STPD of oxygen in the lung
    ca0 = content(pao2_0, 1.0)
    cv = ca0 - vo2 * 1000.0 / q                              # steady state before the breath-hold
    v = v_lung
    pa_end = pao2_0
    sa = np.empty(n)
    for i in range(n):
        if t[i] < dur_s:
            paco2 = 40.0 + 6.0 * (1 - np.exp(-t[i] / 10.0)) + 3.5 * t[i] / 60.0
            pa = n_o2 / (v * k * 1000.0) * 713.0
        else:                                                # breathing air again: alveolar gas restored in ~2 breaths
            paco2 = 40.0
            pa = pao2_0 + (pa_end - pao2_0) * np.exp(-(t[i] - dur_s) / 4.0)
        shift = 10 ** (0.48 * (-0.008 * (paco2 - 40.0)))     # Bohr: CO2 moves the curve to the right
        cc = content(pa, shift)
        ca = (1 - shunt) * cc + shunt * cv
        up = q * (1 - shunt) * (cc - cv) / 60.0              # ml/s leaving the alveolar gas
        if t[i] < dur_s:
            n_o2 = max(n_o2 - up * dt, 1.0)
            v = max(v - 0.85 * up * dt / (k * 1000.0), 0.5)
            pa_end = pa
        cv += (q * (ca - cv) / 60.0 - vo2 * 1000.0 / 60.0) / v_ven * dt
        # arterial saturation from the content, ignoring the dissolved part
        sa[i] = 100.0 * min(1.0, ca / (cap + 0.03 * pa))
    d = int(transit_s / dt)
    delayed = np.concatenate([np.full(d, sa[0]), sa[:-d]])
    finger = np.empty(n)
    finger[0] = delayed[0]
    a = dt / mix_s
    for i in range(1, n):
        finger[i] = finger[i - 1] + a * (delayed[i] - finger[i - 1])
    w = int(window_s / dt)
    shown = np.convolve(np.concatenate([np.full(w - 1, finger[0]), finger]), np.ones(w) / w, "valid")
    return t, sa, finger, shown


def first_below(t, y, level):
    i = np.nonzero(y <= level)[0]
    return t[i[0]] if len(i) else float("nan")


SCENARIOS = (("held after breathing out (3.0 L, PAO2 100)", 3.0, 100.0),
             ("held after a normal breath in (3.6 L, PAO2 105)", 3.6, 105.0),
             ("held after a deep breath in (6.0 L, PAO2 115)", 6.0, 115.0))


# ---------------------------------------------------------------------------------------------- figure
SURF, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#9c9c9c"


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


def figure(ts, Rr, Rl, rows):
    fig, axs = plt.subplots(2, 1, figsize=(11, 9.5))
    ax = axs[0]
    m = (ts >= 9.3 * 60) & (ts <= 18.2 * 60)
    ax.plot(ts[m] / 60, Rr[m], color=BLUE, lw=2, label="right hand (PI 3-7 %)")
    ax.plot(ts[m] / 60, Rl[m], color=ORANGE, lw=2, label="left hand (PI 2-5 %)")
    for r in rows:
        if 9.3 * 60 <= r["t_peak"] <= 18.2 * 60 and r["first"]:
            ax.annotate(f"rises for {r['rise']:.0f} s", ((r["t_peak"] - r["rise"]) / 60 - 0.05, r["base"] + 0.1),
                        ha="right", color=INK2, fontsize=9)
            ax.annotate(f"falls by half in {r['fall_half']:.0f} s", (r["t_peak"] / 60 + 0.08, r["peak"]),
                        ha="left", va="center", color=INK2, fontsize=9)
    ax.legend(frameon=False, fontsize=9, labelcolor=INK2, loc="upper right")
    _style(ax, "Recorded (block 3, 2026-12-02): R climbs for over a minute and falls in seconds",
           "minutes from the start of the block", "R (mean of the three probes)")
    ax = axs[1]
    name, v, p = SCENARIOS[2]
    t, sa, finger, shown = model(v, p)
    ax.axvspan(0, 100, color=GREY, alpha=0.13, lw=0)
    ax.text(50, 100.4, "not breathing (100 s)", color=INK2, fontsize=9, ha="center")
    ax.plot(t, sa, color=GREY, lw=2, label="blood leaving the lungs")
    ax.plot(t, finger, color=AQUA, lw=2, label="blood at the finger (15 s later, mixed)")
    ax.plot(t, shown, color=BLUE, lw=2, label="what the 6 s window shows")
    i = int(np.argmin(shown))
    ax.annotate(f"lowest shown at {t[i]:.0f} s", (t[i], shown[i]), textcoords="offset points", xytext=(10, -4),
                color=INK2, fontsize=9)
    ax.set_xlim(-5, 200)
    ax.set_ylim(min(shown.min(), sa.min()) - 2, 101.5)
    ax.legend(frameon=False, fontsize=9, labelcolor=INK2, loc="lower left")
    _style(ax, "Model (assumed adult at rest, deep breath in): the lowest reading marks the END of the hold",
           "seconds from the last breath", "arterial saturation, %")
    d = os.path.join(OUT, "figs")
    os.makedirs(d, exist_ok=True)
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    fig.savefig(os.path.join(d, "apnea_to_r_peak.png"), dpi=130)
    plt.close(fig)
    print("wrote", os.path.join(d, "apnea_to_r_peak.png"))


def figure_timed(G, ts, R, rows):
    fig, axs = plt.subplots(3, 1, figsize=(11, 11.5), sharex=True)
    rc_left = np.median([G["RC"][k] for k in LEFT], axis=0)
    for ax, b in zip(axs, HOLDS4):
        m = (ts >= b - 20) & (ts <= min(b + 325, ts[-1]))
        x = ts[m] - b
        ax.axvspan(0, HOLD_S, color=GREY, alpha=0.13, lw=0)
        for br in BREATHS4[:-1]:
            ax.axvline(br, color=INK2, lw=0.8, ls=":")
        ax.axvline(BREATHS4[-1], color=INK2, lw=0.8)
        ax.plot(x, R["RIGHT"][m], color=BLUE, lw=2, label="right hand")
        ax.plot(x, R["LEFT"][m], color=ORANGE, lw=1.2, alpha=0.4)
        ax.plot(x, np.where(rc_left[m] >= 0.8, R["LEFT"][m], np.nan), color=ORANGE, lw=2,
                label="left hand (thin where its r is below 0.8)")
        by = {r["name"]: r for r in rows if r["hold"] == b}
        pi_l = [by[k]["pi_singles"] for k in LEFT]
        pi_r = [by[k]["pi_singles"] for k in RIGHT]
        hh = int(13 * 60 + 40 + b // 60)
        _style(ax, f"{hh // 60}:{hh % 60:02d}   left hand PI {min(pi_l):.1f}-{max(pi_l):.1f} %, "
               f"{by['LEFT']['hand_lag']:.0f} s behind the right (PI {min(pi_r):.1f}-{max(pi_r):.1f} %)", "",
               "R (median of the three probes)")
        ax.set_ylim(0.2, 1.15)
        ax.set_xlim(-20, 325)
    axs[0].text(60, 1.08, "not breathing", color=INK2, fontsize=9, ha="center")
    axs[0].text(180, 1.08, "one breath every 30 s", color=INK2, fontsize=9, ha="center")
    axs[0].text(282, 1.08, "breathing normally", color=INK2, fontsize=9, ha="center")
    axs[0].legend(frameon=False, fontsize=9, labelcolor=INK2, loc="lower right")
    axs[2].set_xlabel("seconds from the last breath (by the clock)", color=INK2, fontsize=10)
    d = os.path.join(OUT4, "figs")
    os.makedirs(d, exist_ok=True)
    fig.patch.set_facecolor(SURF)
    fig.tight_layout()
    fig.savefig(os.path.join(d, "block4_timed_breath_holds.png"), dpi=130)
    plt.close(fig)
    print("wrote", os.path.join(d, "block4_timed_breath_holds.png"))


def main_timed():
    G4 = grid(SESS4, os.path.join(OUT4, "block4_25hz.npz"))
    ts, R, rows = timed(G4)
    print("\nBLOCK 4 (2026-12-03), breathing by the clock. Seconds from the last breath unless said otherwise")
    for b in HOLDS4:
        hh = int(13 * 60 + 40 + b // 60)
        sel = [r for r in rows if r["hold"] == b]
        print(f"  hold at {hh // 60}:{hh % 60:02d}; left hand behind the right by {sel[0]['hand_lag']:.0f} s "
              f"(corr {sel[0]['hand_corr']:.2f})\n    probe | PI, r in the hold | PI, r with single breaths | lowest R | "
              "+0.03 at | half way up at | peak R at | from each breath to the turn of R (120, 150, 180, 210, 240 s) "
              "| half way down after breathing normally")
        for r in sel:
            q = (f"{r['pi_hold']:4.2f} {r['r_hold']:.3f} | {r['pi_singles']:4.2f} {r['r_singles']:.3f}"
                 if "pi_hold" in r else " " * 23)
            print(f"    {r['name']:5s} | {q} | {r['base']:.2f} | {r['onset']:4.0f} | {r['half']:4.0f} | "
                  f"{r['peak']:.2f} at {r['t_peak']:4.0f} | " + " ".join(f"{t:3.0f}" for t in r["turns"])
                  + f" | {r['fall_half']:4.0f}")
    rest = (ts >= 750) & (ts < 900)                              # 13:52:30-13:55:00, no breath-holds
    print(f"  right hand, breathing normally without breath-holds (13:52:30-13:55:00): R median "
          f"{np.median(R['RIGHT'][rest]):.2f} ({CURVE_A - CURVE_B * np.median(R['RIGHT'][rest]):.1f} % on the curve, "
          "not clamped); lowest R after each recovery: see 'lowest R' above")
    figure_timed(G4, ts, R, rows)

    print(f"\nLEFT MINUS RIGHT AGAINST THE LEVEL (points of SpO2 on the library curve; r >= {LEVEL_R_MIN} in both hands)")
    G3 = grid(SESS, os.path.join(OUT, "block3_25hz.npz"))
    dur = G3["g"][-1] - G3["g"][0]
    level_table("block 3, 0-26 min, both hands warm, before the ice", G3, 0.0, WARM_MIN * 60)
    level_table("block 3, 26-38 min, ice on the left hand", G3, WARM_MIN * 60, 38 * 60.0)
    level_table("block 3, 38 min to the end, after the ice", G3, 38 * 60.0, dur - 100)
    off = T0_4 - G4["g"][0]
    level_table("block 4, 13:45 cycle, left hand cold", G4, off + 300, off + 620, win=320.0, step=220.0)
    level_table("block 4, 13:55 cycle, left hand warm again", G4, off + 880, off + 1210, win=330.0, step=230.0)


def main():
    ts, Rr, Rl = load()
    rows = cycles(ts, Rr, Rl)
    print("CYCLES OF R, right hand (both hands warm, first 26 min). 'first' = the peak that ends a breath-hold begun "
          "from baseline\n  peak min | from R | to R (SpO2 on the curve) | rise s | trough to peak s | max slope R/min "
          "| falls by half in s | fall s | fall of R | left hand later by s")
    for r in rows:
        print(f"  {r['t_peak'] / 60:6.2f} {'first' if r['first'] else '     '} | {r['base']:.2f} | {r['peak']:.2f} "
              f"({CURVE_A - CURVE_B * r['peak']:5.1f}) | {r['rise']:5.0f} | {r['trough_to_peak']:5.0f} | "
              f"{r['slope'] * 60:5.2f} | {r['fall_half']:4.1f} | {r['fall']:4.0f} | {r['drop']:.2f} | {r['left_lag']:+5.1f}")
    f = [r for r in rows if r["first"]]
    print(f"  first peaks ({len(f)}): rise median {np.median([r['rise'] for r in f]):.0f} s "
          f"({min(r['rise'] for r in f):.0f} to {max(r['rise'] for r in f):.0f}); falls by half in "
          f"{np.median([r['fall_half'] for r in rows]):.1f} s (all peaks, median)")

    print("\nMODEL (assumed: VO2 0.28 L/min, cardiac output 5.5 L/min, venous pool 3.5 L, shunt 5 %, transit 15 s + "
          "mixing 5 s, window 6 s; breath-hold of 100 s)")
    print("  scenario | SaO2 at the lungs falls 1 point at s | reaches 95 % | 90 % | lowest at the lungs (s) | "
          "shown: leaves baseline by 1 point at s | lowest shown % at s")
    for name, v, p in SCENARIOS:
        t, sa, finger, shown = model(v, p)
        print(f"  {name}: {first_below(t, sa, sa[0] - 1):4.0f} | {first_below(t, sa, 95):4.0f} | "
              f"{first_below(t, sa, 90):4.0f} | {sa.min():5.1f} ({t[int(np.argmin(sa))]:.0f}) | "
              f"{first_below(t, shown, shown[0] - 1):4.0f} | {shown.min():5.1f} at {t[int(np.argmin(shown))]:.0f}")
    print("  the lowest shown value against the breath-hold's length (normal breath in):")
    for dur in (40, 60, 80, 100, 120):
        t, sa, finger, shown = model(3.6, 105.0, dur_s=dur, total_s=dur + 100)
        print(f"    {dur:3d} s held -> lowest shown at {t[int(np.argmin(shown))]:.0f} s ({shown.min():.1f} %): "
              f"{t[int(np.argmin(shown))] - dur:.0f} s after the first breath")
    figure(ts, Rr, Rl, rows)
    main_timed()


if __name__ == "__main__":
    main()
