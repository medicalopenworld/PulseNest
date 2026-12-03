"""What changed in the cooled hand: checks on the recording for the causes of the excess after the cold (2026-12-03).

Why this exists
---------------
Block 3 of the six-finger test (2026-12-02; right hand kept warm, left hand warm -> ice -> partly re-warmed): after
the ice the left hand's R is 0.85-0.90 of the right hand's, against 0.95-0.98 before, with r >= 0.98 in both
(docs/low_perfusion_estimator_and_delay_20261201.md, sections 2d and 2f). Alex asked for the list of possible
causes. This script holds the checks that the recording itself allows; the list and the literature are in
section 2g of that report.

What it does (block 3 only)
  1. Per probe and per period (before the ice, ice, after): the light on the photodiode (DC, gain-free, ambient
     subtracted) in red and infrared, the ambient share, the gain and LED current settings, PI, r, and the 5th,
     50th and 95th percentiles of R with r >= 0.98. The 5th percentile is R right after a recovery with full
     breaths, when arterial saturation is 99-100 % whatever the hand: an anchor that needs no second hand.
  2. Every 2 min: left R / right R (pairs of 1 s, the left read later by its delay, r >= 0.98 in both hands)
     beside the left finger's PI, its DC in infrared and red relative to before the ice, and its delay.

    python experiments/after_cold_causes_20261203.py

Cache: captures/sessions/SUBJ01/SUBJ01_BIAS_ANALYSIS/20261202/block3_dc_25hz.npz (not versioned).

Result (2026-12-03; one adult, one session, provisional)
------
- It is the cooled hand that moved, not the reference: the right hand's 5th percentile of R is 0.559 / 0.516 /
  0.548 before and 0.559 / 0.522 / 0.550 after; the left hand's goes from 0.509 / 0.526 / 0.525 to 0.491 / 0.474 /
  0.489.
- Not the instrument's settings: LED currents are 49.8 mA throughout; two of the three left probes (87A4, 744C)
  have the same gains before and after. Ambient light is 1.5 % of the DC at most and is subtracted.
- The finger has not come back after the ice: infrared DC is still 10-15 % above its level before (19-39 % above
  during the ice; red DC within 7 % throughout) and PI is 1.1-1.3 % against 2.1-3.2 %.
- But the instantaneous state does not give the excess: at min 18-20, on the way DOWN (PI 0.9-2.1 %, infrared DC
  +6 to +27 %, delay 29-38 s), left R / right R is 0.94-0.99; at min 40-50, on the way back (PI 1.0-2.0 %,
  infrared DC +0 to +19 %, delay 22-34 s), it is 0.80-0.92. Same PI, same DC, same delay: what differs is what
  the finger went through in between. It does not fade in the 12 min recorded after the ice.
"""
import glob
import os
import re
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from experiments import apnea_to_r_peak_20261203 as AP      # noqa: E402

COLS = ("I_PD_LED1", "I_PD_LED2", "I_PD_ALED1", "I_PD_ALED2", "R", "PI", "R_METHOD2_REG_CORR")   # LED1 = IR, LED2 = red
PERIODS = (("before the ice", 8, 26), ("ice", 28, 38), ("after the ice", 40, 54))             # minutes of block 3
R_MIN = 0.98
WIN, STEP = 240.0, 120.0
FS = AP.FS


def _parse(item):
    name, sess = item
    return name, parse_session(sess, COLS)


def parse_session(sess, COLS):
    """One session at 25 Hz with the columns asked for, and its gain records (time, RF IR, RF red, ILED IR, red)."""
    data = {c: [] for c in COLS}
    ar, at, base, idx, afe = [], [], 0, None, []
    for path in sorted(glob.glob(os.path.join(AP.ROOT, sess, "*_p[0-9][0-9].csv"))):
        n = 0
        with open(path, encoding="utf-8", newline="") as f:
            for line in f:
                if line[0] == "#":
                    if line.startswith("# @row "):
                        row = base + int(line.split()[2])
                        if " clock: " in line:
                            ar.append(row)
                            at.append(int(line.split("host_epoch_us=")[1].split()[0]))
                        elif " afe: " in line and "cause=part" not in line:
                            g = dict(re.findall(r"(\w+)=(\S+)", line))
                            afe.append((row, int(g["afe_rf1_ohm"]), int(g["afe_rf2_ohm"]), int(g["afe_iled1_ua"]),
                                        int(g["afe_iled2_ua"])))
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
    rows = np.arange(n, dtype=float)
    t = np.interp(rows, np.array(ar, float), np.array(at, float)) / 1e6
    m = n // AP.DEC * AP.DEC
    out = {"t": t[:m].reshape(-1, AP.DEC).mean(axis=1)}
    for c in COLS:
        out[c] = np.array(data[c][:m]).reshape(-1, AP.DEC).mean(axis=1)
    out["afe"] = np.array([(np.interp(a[0], rows, t),) + a[1:] for a in afe], dtype=float).reshape(-1, 5)
    return out


def load():
    cache = os.path.join(AP.OUT, "block3_dc_25hz.npz")
    if not os.path.exists(cache):
        with Pool(6) as pool:
            res = dict(pool.map(_parse, AP.SESS.items()))
        np.savez(cache, **{f"{k}|{c}": v for k, d in res.items() for c, v in d.items()})
    return np.load(cache)


def settings(afe, t0, a, b):
    """Gain and LED current settings in force between minutes a and b: 'RF IR/RF red kOhm, ILED IR/red mA'."""
    tm = (afe[:, 0] - t0) / 60
    live = [i for i in range(len(afe)) if tm[i] < b and (i + 1 == len(afe) or tm[i + 1] > a)]
    return "; ".join(sorted({f"{afe[i, 1] / 1e3:.0f}/{afe[i, 2] / 1e3:.0f} k, {afe[i, 3] / 1e3:.1f}/{afe[i, 4] / 1e3:.1f} mA"
                             for i in live}))


def main():
    z = load()
    probes = AP.LEFT + AP.RIGHT
    t0 = max(z[f"{k}|t"][0] for k in probes)
    print("1. EACH FINGER BEFORE, DURING AND AFTER THE ICE ON THE LEFT HAND (block 3; DC = light on the photodiode, "
          "ambient subtracted, relative to 'before')")
    ref_dc = {}
    for k in probes:
        t = (z[f"{k}|t"] - t0) / 60
        ir = z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]
        red = z[f"{k}|I_PD_LED2"] - z[f"{k}|I_PD_ALED2"]
        amb = np.abs(z[f"{k}|I_PD_ALED2"]) / red * 100
        R, PI, RC = z[f"{k}|R"], z[f"{k}|PI"], z[f"{k}|R_METHOD2_REG_CORR"]
        print(f"  {k} ({'left' if k in AP.LEFT else 'right'} hand)")
        for nm, a, b in PERIODS:
            m = (t >= a) & (t < b)
            if nm == PERIODS[0][0]:
                ref_dc[k] = (np.median(ir[m]), np.median(red[m]))
            ok = m & (RC >= R_MIN)
            q = np.percentile(R[ok], [5, 50, 95]) if ok.sum() > 60 * FS else (np.nan,) * 3
            print(f"    {nm:14s} | DC IR {np.median(ir[m]) / ref_dc[k][0]:.2f}  red {np.median(red[m]) / ref_dc[k][1]:.2f} | "
                  f"ambient {np.median(amb[m]):.1f} % of red DC | PI {np.nanmedian(PI[m]):.2f} r {np.nanmedian(RC[m]):.3f} | "
                  f"R p05 {q[0]:.3f} p50 {q[1]:.3f} p95 {q[2]:.3f} ({ok.sum() / FS:.0f} s) | {settings(z[f'{k}|afe'], t0, a, b)}")

    print("\n2. LEFT R / RIGHT R EVERY 2 MIN, BESIDE THE STATE OF THE LEFT FINGER (pairs with r >= 0.98 in both hands)")
    G = AP.grid(AP.SESS, os.path.join(AP.OUT, "block3_25hz.npz"))
    g = G["g"]
    ref = np.mean([G["R"][k] for k in AP.RIGHT], axis=0)
    ref_rc = np.min([G["RC"][k] for k in AP.RIGHT], axis=0)
    dc = {k: (np.interp(g, z[f"{k}|t"], z[f"{k}|I_PD_LED1"] - z[f"{k}|I_PD_ALED1"]) / ref_dc[k][0],
              np.interp(g, z[f"{k}|t"], z[f"{k}|I_PD_LED2"] - z[f"{k}|I_PD_ALED2"]) / ref_dc[k][1]) for k in AP.LEFT}
    print("  min | " + " | ".join(f"{k}: ratio (s), PI, DC IR, DC red, delay s" for k in AP.LEFT))
    a = 0.0
    while a + WIN <= g[-1] - g[0] - 95:
        i0, i1 = int(a * FS), int((a + WIN) * FS)
        j0 = i0 + int((WIN - STEP) / 2 * FS)
        j1 = j0 + int(STEP * FS)
        cells = []
        for k in AP.LEFT:
            L, c = AP._lag(ref, G["R"][k], i0, i1, np.arange(-10, 91, 1.0))
            s = int(L * FS)
            u, v = slice(j0, j1, int(FS)), slice(j0 + s, j1 + s, int(FS))
            ok = (G["RC"][k][v] >= R_MIN) & (ref_rc[u] >= R_MIN)
            ratio = G["R"][k][v][ok].mean() / ref[u][ok].mean() if ok.sum() >= 30 and c > 0.5 else np.nan
            cells.append(f"{ratio:5.2f} ({int(ok.sum()):3d}) {np.median(G['PI'][k][v]):4.2f} {np.median(dc[k][0][v]):4.2f} "
                         f"{np.median(dc[k][1][v]):4.2f} {L:3.0f}")
        print(f"  {(a + WIN / 2) / 60:4.0f} | " + " | ".join(cells))
        a += STEP


if __name__ == "__main__":
    main()
