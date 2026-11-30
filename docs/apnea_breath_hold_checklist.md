# Breath-hold test — one-page checklist

An adult volunteer trained in breath-holding, three PulseNest boards and four home fingertip
oximeters, at a bench site. Goal: pairs of our R and a reference SpO2 on as many levels as possible
below 95 % (at least 10 s on each level from 90 to 94 %; lower if it comes without forcing), the same
Medle probe on an adult finger instead of a neonatal foot, the spread between three units of the
same probe lot on the same hand, and the delay of each device. Not a clinical study and not an
accuracy claim: the reference is consumer oximeters (ISO 80601-2-61 Annex JJ: a non-traceable
reference). Session files: `docs/session_configs/subj01_PPG-00{1_825C,2_87A4,3_744C}.toml`.

Revised 2026-11-30 after the sessions of 2026-10-18, 2026-10-23 and 2026-11-29
(`docs/apnea_r_slope_20261129.md`).

## Safety — not negotiable

- [ ] **An observer present the whole time**, who knows what a blackout looks like and what to do.
- [ ] **Seated or lying down.** Never standing.
- [ ] **No hyperventilation** before a hold: it delays the urge to breathe, not the hypoxia.
- [ ] **Submaximal holds.** A nadir of 88–90 % is plenty for us. Stop the series at any symptom.
- [ ] **3–5 min of normal breathing between series.**
- [ ] Remember the lowest finger SpO2 comes **15–30 s after** the first breath (circulation time).

## Before (the day before or one hour before)

- [ ] Boards `87:A4`, `82:5C` (V18) and `74:4C` (V19) on the same firmware and library
      (`python tools/udp_fw_versions.py`; fw 0.34 or later: it reports HGAC correctly). `88:50` is
      IncuNest's, not ours (`docs/boards.md`).
- [ ] Laptop on mains, sleep off, hotspot `in3wifi` up, disk ≥ 2 GB free.
- [ ] Phone charged, cloud photo sync **off**, VideoNest open, **snapshots ON before START**
      (2026-11-29: the first session had none and could not be used for the other oximeters).
- [ ] Fill `age`, `weight_g`, `skin` and the `[ref]` lines in the three `.toml` (same values); write
      in `[ref]` which oximeter VideoNest reads.

## Placement

- [ ] **Our three probes on the same hand**, three units of Medle ST-S0163-26 lot 260521002 (as on
      2026-11-29, right hand: thumb = PPG-001/82:5C, middle = PPG-002/87:A4, little = PPG-003/74:4C):
      same regional circulation (ISO JJ.1).
- [ ] The oximeter VideoNest reads (Elera H100) on the index of that hand; the three clip oximeters
      on the other hand. **All four displays inside the phone frame** for the whole session: the
      reference is the median of them, not one device. Upside down is fine (they are turned when read).
- [ ] The Healthtree is filmed but **not trusted below 94 %** (its number blinks in the dips and it
      reads about 4 points under the others).
- [ ] Hands still, resting on a table at heart level, warm. Room light dim and steady.

## Starting

- [ ] `pythonw .\tools\pulsenest_session.py` → START on the three `subj01_*`.
- [ ] Each recorder window: subject bound, **no red warning**, `HGAC is ON` in the log, ProbeState
      APPLIED on all three. Phone line live in the window that declared it. If `HGAC OFF` shows, stop
      and check `$LCFG?` before going on.
- [ ] CLOCK ANCHOR: photograph the laptop clock with the phone.
- [ ] 2 min of quiet breathing as a baseline before the first series.

## The series

What worked on 2026-11-29: instead of single deep holds, **keep the saturation oscillating between
89 and 95 % for several minutes** (short holds or slow shallow breathing, a breath when the reference
reaches 89–90 %). Slow descents: about 1 point every 5 s or slower.

- [ ] NOTE `series N start` and NOTE `series N end` in the window of **one board only** (each window
      is its own session; the others are aligned by the wall clock).
- [ ] Two or three series of about 5 min, with the rest between them. One session of 8.5 min gave
      13 to 24 instants per level from 90 to 93 %: the more time there, the firmer the result.
- [ ] Do not touch the phone or the oximeters during a series (2026-11-29: the OCR read 81 % for a
      minute while the phone was being handled).

## Closing

- [ ] 2 min of quiet breathing, then STOP in the three windows.
- [ ] Connect the phone by USB (USB debugging on): the snapshots and the VideoNest CSV are copied by
      `adb` from the app's private folder.
- [ ] Note anything unusual (a probe slipped, a sneeze, the observer talked to you) as a NOTE or here.
