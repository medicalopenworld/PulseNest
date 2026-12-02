# Board inventory

Every physical board used with PulseNest, with the one thing that identifies it unambiguously:
its **MAC address**. Until 2026-09-10 this list lived only in an assistant memory file outside the
repository, which is why nobody could find it. This file is the authoritative listing.

| MAC | Board rev. | Silkscreen | Build preset | Delivered | Status |
|---|---|---|---|---|---|
| `10:51:DB:50:7F:AC` | V15 | 15.A | `sdkconfig.board.V15` | Feb–Mar 2026 | IN3ATOR, the first board. Possibly damaged, out of use since 2026-09-09 |
| `10:51:DB:50:48:F8` | V16 | 16.A | `sdkconfig.board.V16` | Apr 2026 | **DEAD — 2026-09-11.** Probably incorrect power supply; smoke was seen. Was the main working board until then |
| `10:20:BA:14:75:60` | V17 | 17.A | `sdkconfig.board.V17` | — | Dropped off the WiFi three times on 2026-09-09/10 while still powered; cause not established |
| `10:51:DB:50:88:50` | V18 | 18.A | `sdkconfig.board.V18` | 2026-09-18 | OTA 2026-09-18 to `build=7770c6c`, `elfsha=a60928ae2b710aab`; **OTA 2026-09-20 to fw 0.14, `build=26c4f55`, `elfsha=accaa122c71f6108`** (Ts_us as `%llu`). Previously flashed and verified 2026-09-10; **OTA 2026-09-22 to fw 0.15 / lib 0.94, `build=da3cc94`, `elfsha=0154b6e792e5323f`** ($CFG `cause=hgac` per HGAC RF move; verified by `$CFG?` through the hub); **OTA 2026-09-24 to fw 0.15 / lib 0.95, `build=da3cc94`, `libsha=fb44263`, `elfsha=3dcc20a309ce2666`** (`rsqm_ot_thr` 100 -> 150 ppm; verified by tools/udp_fw_versions.py); **OTA 2026-10-02 to fw 0.16 / lib 0.98, `build=67fa490`, `libsha=2b09cba`, `elfsha=18113976ae581ac9`** (R method / R curve names in `$CFG`; verified by tools/udp_fw_versions.py); **OTA 2026-10-03 to fw 0.16 / lib 0.99, `build=67fa490`, `libsha=aa428f2`, `elfsha=e0b20dc7d6653fc4`** (HR valid range floor 40 -> 30 BPM; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-06 to fw 0.19 / lib 0.101, `build=82ba6d7`, `libsha=4af9188`, `elfsha=872327d10103db1c`** ($M4 field 36 = R_CORR, UDP slot 320 B; PI decoupled, peak-to-peak units, `spo2_pi_max` 20 %; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-07 to fw 0.19 / lib 0.102, `build=82ba6d7`, `libsha=15992be`, `elfsha=ee774dd8676bef7e`** (SpO2 over a true 6 s sliding window, `spo2_window_s`/`pi_window_s` 2–12 s, no `spo2_warmup_s`; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-07 (2) to fw 0.20 / lib 0.102, `build=9270a56`, `libsha=2535d2c`, `elfsha=f325b188ede18fab`** ($SET/$LCFG `spo2_window_s`, `pi_window_s`; round-trip verified on 88:50; same `elfsha` on the three); **OTA 2026-10-08 to fw 0.21 / lib 0.103, `build=f73b10c`, `libsha=b97b945`, `elfsha=5cac9204719dba20`** (SpO2/PI windows in 100 ms blocks instead of the 50 Hz cadence; PI AC² at full rate; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-08 (2) to fw 0.22 / lib 0.104, `build=385ae27`, `libsha=82444cd`, `elfsha=cd1ccf587e65b403`** (`$SET`/`$LCFG` `afe_settle_freeze_enable`, bench switch for the RF tap characterisation; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-16 to fw 0.23 / lib 0.104, `build=c5c7489-dirty`, `libsha=82444cd`, `elfsha=ce7f7be6686307a4`** (WiFi reconnection: a board that loses its network walks `WIFI_NETWORKS[]` again instead of staying mute; `-dirty` = fw 0.23 flashed before its commit; OTA sent over the home network, the boards came back on in3wifi; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-16 (2) to fw 0.23 / lib 0.104, `build=3ccad36`, `libsha=82444cd`, `elfsha=92e7101794e62747`** (the same source, built clean after its commit; first OTA verified BY MAC by `scripts/build.ps1`, whatever address the board comes back on; same `elfsha` on the three); **OTA 2026-10-17 to fw 0.24 / lib 0.105, `build=3ccad36-dirty`, `libsha=82444cd-dirty`, `elfsha=27be758f8fda77ab`** (HGAC half-open under LED-only saturation: slow step-down only, so a finger clipping at a high RF is no longer locked out; `-dirty` = flashed before the lib and PulseNest commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 to fw 0.25 / lib 0.106, `build=7ae84c5`, `libsha=4ff4bf1`, `elfsha=afe4ecddc311c5a5`** ($CFG names the PI definition, `pi_method_id=PI-METHOD-1`; default R curve relabelled `R-CURVE-STS0163-HOSPNAV-20261004`; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 (2) to fw 0.26 / lib 0.107, `build=1b104db`, `libsha=e5a6008`, `elfsha=83e6966a26bbd476`** (`spo2_clamp_margin` 3 -> 10 %: a curve offset at SaO2 100 % no longer withholds SpO2; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 (3) to fw 0.27 / lib 0.108, `build=72fbf49`, `libsha=85b37f6`, `elfsha=2677deb613f9b57a`** (rename: `$CFG`/`$SET` `spo2_r_method2_reg_corr_min`, `$M4` field 36 `R_METHOD2_REG_CORR`, were `spo2_r_corr_min` / `R_CORR`; the boards had taken new hotspot addresses .242/.238/.141, first attempt at the old ones timed out; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-22 to fw 0.28 / lib 0.110, `build=df9d9f2`, `libsha=9cc7ace`, `elfsha=65a47e67e5ff6ad9`** (SpO2 pulse gate `spo2_pulse_gate_enable` on by default, `$M4` field 37 `SPO2_HOLD_REASON`; addresses .143/.77/.93 that day; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **⛔ DEDICATED TO INCUNEST since early November 2026 (Alex, 2026-11-09): runs the IncuNest motherBoard firmware (18.57.0 flashed 2026-11-08 by the IncuNest session) and is wired to a Display_HMI. NOT a PulseNest OTA target: on the hotspot it is host `incunest-1` (.153 on 2026-11-09), it is not in the hub listing and it resets the connection on PulseNest's `/update`. An OTA was attempted by mistake on 2026-11-09 (refused by the board, no harm). Do not flash PulseNest on it unless Alex says so**. **Back to PulseNest 2026-11-30 (Alex: «Sí, flashea»; and: IncuNest was not using this board, IncuNest works on a V19, `74:50`).** The IncuNest firmware turns the native USB off at boot, so the port vanished within a second of plugging in; holding **S2 (BOOT)** while plugging in kept it in download mode on COM9 (MAC read back `10:51:DB:50:88:50`). Flashed by USB, `scripts/build.ps1 V18 -Usb COM9`, to fw 0.34 / lib 0.124b, `build=915630b`, `libsha=88c4156`, **`elfsha=5b69942bcc21e13d`** (hash of the data verified). It stayed in download mode after the flash (see the gotcha below); left with `esptool --before no-reset --after watchdog-reset read-mac`, then joined the hotspot (.190); verified BY MAC by `tools/udp_fw_versions.py`. **Its `elfsha` differs from the other two V18 (`cb5e80d4…`) with the same `build=` and `libsha=`:** only `esp_app_desc.c` was recompiled, and the app description carries the `git describe` of the tree (`…-469-g878aa96-dirty` today, older on 2026-11-25); the measuring code is the same. An OTA of this same image to `87:A4`/`82:5C` would make the three identical. `$CFG` reports `serial=1`: the IncuNest serial number left in NVS (`mb_cfg`/`serial`) survives the flash |
| `10:51:DB:50:87:B8` | V18 | 18.A | `sdkconfig.board.V18` | 2026-09-10 | **RETURNED TO THE WORKSHOP — 2026-09-18.** Not on the bench any more; do not target it for OTA. Flashed and verified 2026-09-10. It was the board carrying the non-default build with the `Serial.print()` guard for the 500 Hz acquisition stall, so that experiment lost its subject when it left |
| `10:51:DB:50:87:A4` | V18 | 18.A | `sdkconfig.board.V18` | not recorded | Third V18, first seen 2026-09-18 on COM19. Flashed and verified that day: `board=incunest_V18`, fw 0.13, lib 0.93, build `6e6d036`. The revision is Alex's reading of the silkscreen, not measured — this firmware cannot tell V16/V17/V18 apart (see below). OTA 2026-09-18 to `build=7770c6c`, `elfsha=a60928ae2b710aab`; **OTA 2026-09-20 to fw 0.14, `build=26c4f55`, `elfsha=accaa122c71f6108`** (Ts_us as `%llu`); **OTA 2026-09-22 to fw 0.15 / lib 0.94, `build=da3cc94`, `elfsha=0154b6e792e5323f`** ($CFG `cause=hgac` per HGAC RF move; verified by `$CFG?` through the hub); **OTA 2026-09-24 to fw 0.15 / lib 0.95, `build=da3cc94`, `libsha=fb44263`, `elfsha=3dcc20a309ce2666`** (`rsqm_ot_thr` 100 -> 150 ppm; verified by tools/udp_fw_versions.py); **OTA 2026-10-02 to fw 0.16 / lib 0.98, `build=67fa490`, `libsha=2b09cba`, `elfsha=18113976ae581ac9`** (R method / R curve names in `$CFG`; verified by tools/udp_fw_versions.py); **OTA 2026-10-03 to fw 0.16 / lib 0.99, `build=67fa490`, `libsha=aa428f2`, `elfsha=e0b20dc7d6653fc4`** (HR valid range floor 40 -> 30 BPM; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-06 to fw 0.19 / lib 0.101, `build=82ba6d7`, `libsha=4af9188`, `elfsha=872327d10103db1c`** ($M4 field 36 = R_CORR, UDP slot 320 B; PI decoupled, peak-to-peak units, `spo2_pi_max` 20 %; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-07 to fw 0.19 / lib 0.102, `build=82ba6d7`, `libsha=15992be`, `elfsha=ee774dd8676bef7e`** (SpO2 over a true 6 s sliding window, `spo2_window_s`/`pi_window_s` 2–12 s, no `spo2_warmup_s`; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-07 (2) to fw 0.20 / lib 0.102, `build=9270a56`, `libsha=2535d2c`, `elfsha=f325b188ede18fab`** ($SET/$LCFG `spo2_window_s`, `pi_window_s`; round-trip verified on 88:50; same `elfsha` on the three); **OTA 2026-10-08 to fw 0.21 / lib 0.103, `build=f73b10c`, `libsha=b97b945`, `elfsha=5cac9204719dba20`** (SpO2/PI windows in 100 ms blocks instead of the 50 Hz cadence; PI AC² at full rate; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-08 (2) to fw 0.22 / lib 0.104, `build=385ae27`, `libsha=82444cd`, `elfsha=cd1ccf587e65b403`** (`$SET`/`$LCFG` `afe_settle_freeze_enable`, bench switch for the RF tap characterisation; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-16 to fw 0.23 / lib 0.104, `build=c5c7489-dirty`, `libsha=82444cd`, `elfsha=ce7f7be6686307a4`** (WiFi reconnection: a board that loses its network walks `WIFI_NETWORKS[]` again instead of staying mute; `-dirty` = fw 0.23 flashed before its commit; OTA sent over the home network, the boards came back on in3wifi; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-16 (2) to fw 0.23 / lib 0.104, `build=3ccad36`, `libsha=82444cd`, `elfsha=92e7101794e62747`** (the same source, built clean after its commit; first OTA verified BY MAC by `scripts/build.ps1`, whatever address the board comes back on; same `elfsha` on the three); **OTA 2026-10-17 to fw 0.24 / lib 0.105, `build=3ccad36-dirty`, `libsha=82444cd-dirty`, `elfsha=27be758f8fda77ab`** (HGAC half-open under LED-only saturation: slow step-down only, so a finger clipping at a high RF is no longer locked out; `-dirty` = flashed before the lib and PulseNest commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 to fw 0.25 / lib 0.106, `build=7ae84c5`, `libsha=4ff4bf1`, `elfsha=afe4ecddc311c5a5`** ($CFG names the PI definition, `pi_method_id=PI-METHOD-1`; default R curve relabelled `R-CURVE-STS0163-HOSPNAV-20261004`; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 (2) to fw 0.26 / lib 0.107, `build=1b104db`, `libsha=e5a6008`, `elfsha=83e6966a26bbd476`** (`spo2_clamp_margin` 3 -> 10 %: a curve offset at SaO2 100 % no longer withholds SpO2; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 (3) to fw 0.27 / lib 0.108, `build=72fbf49`, `libsha=85b37f6`, `elfsha=2677deb613f9b57a`** (rename: `$CFG`/`$SET` `spo2_r_method2_reg_corr_min`, `$M4` field 36 `R_METHOD2_REG_CORR`, were `spo2_r_corr_min` / `R_CORR`; the boards had taken new hotspot addresses .242/.238/.141, first attempt at the old ones timed out; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-22 to fw 0.28 / lib 0.110, `build=df9d9f2`, `libsha=9cc7ace`, `elfsha=65a47e67e5ff6ad9`** (SpO2 pulse gate `spo2_pulse_gate_enable` on by default, `$M4` field 37 `SPO2_HOLD_REASON`; addresses .143/.77/.93 that day; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-28 to fw 0.29 / lib 0.111, `build=df9d9f2-dirty`, `libsha=5fd519d`, `elfsha=6a4a5d1cb25947e0`** (`$CFG` `serial=` from NVS `mb_cfg`/`serial`; reports `serial=none`, no serial provisioned; `-dirty` = flashed before the commit; verified BY MAC by `scripts/build.ps1`); came back on 192.168.50.15, not the hotspot; **OTA 2026-11-01 to fw 0.29 / lib 0.115, `build=da4ef9e`, `libsha=12999a2`, `elfsha=9b4d163a40d4d6c5`** (`rsqm_ot_thr` 150 -> 250 ppm, second real-patient calibration on four HOSPNAV babies; built clean after both commits; verified BY MAC by `scripts/build.ps1`, and `$LCFG` through the hub reports `rsqm_ot_thr=2.5000e-04`; `88:50` was off and keeps lib 0.111); **OTA 2026-11-08 to fw 0.29 / lib 0.117, `build=da4ef9e`, `libsha=e1fc847`, `elfsha=646f0ba1bc6098f4`** (`ppg_disp` display modes NO_NORM / NORM / NORM_PI with the SLEW tracker and the display's own PI thresholds; default NO_NORM, so the stream is unchanged until fw 0.30 exposes the `$SET`/`$LCFG` keys; `build=` unchanged because the pin file is not among the hashed paths; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; `88:50` absent again, still lib 0.111); **OTA 2026-11-08 (2) to fw 0.30 / lib 0.117, `build=da4ef9e-dirty`, `libsha=e1fc847`, `elfsha=122a97576b457035`** (`$SET`/`$LCFG` `ppgdisp_mode` and the six tracker / PI-threshold keys; `-dirty` = flashed before the fw 0.30 commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; round trip through the hub on `82:5C`: `$LCFG?` lists the keys, `$SET ppgdisp_mode=norm` echoes, `headroom=5` is refused and stays 1.15, back to `no_norm`); **OTA 2026-11-08 (3) to fw 0.30 / lib 0.117, `build=b4ff083`, `libsha=e1fc847`, `elfsha=226ff9312d672554`** (the same source, built clean after its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two); **OTA 2026-11-09 to fw 0.30 / lib 0.118, `build=b4ff083`, `libsha=c2a9d5c`, `elfsha=9f926a05d73226a5`** (`ppg_disp` band-pass reset while the probe is not applied: the normalized trace is full size 1.2 s after an application instead of 7–8 s; no fw change, `build=` unchanged because the pin file is not hashed; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .186 / .93 that day); **OTA 2026-11-10 to fw 0.30 / lib 0.119, `build=b4ff083`, `libsha=11ae84d`, `elfsha=00580dc4b12b1502`** (`ppg_disp` steep high side: two low-pass biquads at `f_high` after the band-pass, `f_high` the −3 dB corner of the whole chain; no fw change, `build=` unchanged because the pin file is not hashed; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .52 (`87:A4`) / .254 (`82:5C`) that day); **OTA 2026-11-13 to fw 0.30 / lib 0.120, `build=b4ff083`, `libsha=4f56b1b`, `elfsha=9fdef9c4849fd20f`** (PI-METHOD-2: the median of the overlapping 1 s sub-windows of a 7 s window, so a motion burst up to 2 s no longer moves PI; `pi_window_s` 6 -> 7 s; no fw change, `build=` unchanged because the pin file is not hashed; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .18 (`87:A4`) / .221 (`82:5C`) that day); **OTA 2026-11-14, an experiment and back: `build=b4ff083-dirty`, `libsha=4f56b1b-dirty`, `elfsha=871a480cc25f7098`** (library branch `experiment/hr3-sac` built with `INCUNEST_AFE4490_EXP_HR3_SAC=1` to time HR3_SAC inside Task C with the MS100 applied; that image publishes nothing new; verified BY MAC) **and, minutes later, back to the published fw 0.30 / lib 0.120, `build=b4ff083`, `libsha=4f56b1b`, `elfsha=9fdef9c4849fd20f`** (the very file flashed on 2026-11-13, kept aside before the experiment; verified BY MAC; address .18; `82:5C` was not touched); **OTA 2026-11-15 to fw 0.30 / lib 0.121, `build=b4ff083`, `libsha=f3fd922`, `elfsha=ad270bdd1419ce6f`** (HR2's buffer 8 -> 6 s, `hr2_buf_len` 400 -> 300: the first HR2 2 s sooner after the application; no fw change, `build=` unchanged because the pin file is not hashed; flashed before the v0.121 tag, on its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .12 (`87:A4`) / .149 (`82:5C`) that day); **OTA 2026-11-16 to fw 0.30 / lib 0.122, `build=b4ff083`, `libsha=5c5bb4e`, `elfsha=e7d2a37f3d745d33`** (HR1 reads the common front end of the HR1 methods: LowPass4 15 Hz → 100 Hz → high-pass 0.5 Hz, so HR1 is published more often and ~10 s sooner after the application, PulseNest `docs/hr1_methods_20261116.md`; no fw change, `build=` unchanged because the pin file is not hashed; built clean after the v0.122 tag; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .12 (`87:A4`) / .149 (`82:5C`) that day); **OTA 2026-11-20 to fw 0.32 / lib 0.124b, `build=4aa7d8a`, `libsha=88c4156`, `elfsha=c67de65bf46767f7`** (pin v0.122 -> v0.124b: the data contract of v0.123 and the display quantities of v0.124; SpO2/HR1/HR2/HR3 in the frames are -1 when not finite, no longer when their SQI is 0; built clean after its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two V18; addresses .118 (`87:A4`) / .219 (`82:5C`) that day); **OTA 2026-11-25 to fw 0.34 / lib 0.124b, `build=915630b`, `libsha=88c4156`, `elfsha=cb5e80d448d2e4c1`** (the board sends `$LCFG` itself once the measurement starts, after HGAC is enabled, so a hub that was up before the board booted no longer keeps a stale `hgac_enable=0`; fw 0.33's `$SET gsm_power` is refused on a V18 and `$CFG` reports `gsm_pwr=none`; built clean after its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two V18; the hub stayed up through the reboot and its `$LCFG` reports `hgac_enable=1`; addresses .176 (`87:A4`) / .35 (`82:5C`) that day) |
| `10:51:DB:50:82:5C` | V18 | 18.A | `sdkconfig.board.V18` | 2026-09-18 | Fourth V18, new board flashed 2026-09-18 on COM20. Chip: ESP32-S3 QFN56 rev v0.2, USB-Serial/JTAG. Verified: `board=incunest_V18`, fw 0.13, lib 0.93, build `6e6d036-dirty` (documentation-only changes in the tree, see *Provenance* below). OTA 2026-09-18 to `build=7770c6c`, `elfsha=a60928ae2b710aab`; **OTA 2026-09-20 to fw 0.14, `build=26c4f55`, `elfsha=accaa122c71f6108`** (Ts_us as `%llu`); **OTA 2026-09-22 to fw 0.15 / lib 0.94, `build=da3cc94`, `elfsha=0154b6e792e5323f`** ($CFG `cause=hgac` per HGAC RF move; verified by `$CFG?` through the hub); **OTA 2026-09-24 to fw 0.15 / lib 0.95, `build=da3cc94`, `libsha=fb44263`, `elfsha=3dcc20a309ce2666`** (`rsqm_ot_thr` 100 -> 150 ppm; verified by tools/udp_fw_versions.py); **OTA 2026-10-02 to fw 0.16 / lib 0.98, `build=67fa490`, `libsha=2b09cba`, `elfsha=18113976ae581ac9`** (R method / R curve names in `$CFG`; verified by tools/udp_fw_versions.py); **OTA 2026-10-03 to fw 0.16 / lib 0.99, `build=67fa490`, `libsha=aa428f2`, `elfsha=e0b20dc7d6653fc4`** (HR valid range floor 40 -> 30 BPM; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-06 to fw 0.19 / lib 0.101, `build=82ba6d7`, `libsha=4af9188`, `elfsha=872327d10103db1c`** ($M4 field 36 = R_CORR, UDP slot 320 B; PI decoupled, peak-to-peak units, `spo2_pi_max` 20 %; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-07 to fw 0.19 / lib 0.102, `build=82ba6d7`, `libsha=15992be`, `elfsha=ee774dd8676bef7e`** (SpO2 over a true 6 s sliding window, `spo2_window_s`/`pi_window_s` 2–12 s, no `spo2_warmup_s`; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-07 (2) to fw 0.20 / lib 0.102, `build=9270a56`, `libsha=2535d2c`, `elfsha=f325b188ede18fab`** ($SET/$LCFG `spo2_window_s`, `pi_window_s`; round-trip verified on 88:50; same `elfsha` on the three); **OTA 2026-10-08 to fw 0.21 / lib 0.103, `build=f73b10c`, `libsha=b97b945`, `elfsha=5cac9204719dba20`** (SpO2/PI windows in 100 ms blocks instead of the 50 Hz cadence; PI AC² at full rate; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-08 (2) to fw 0.22 / lib 0.104, `build=385ae27`, `libsha=82444cd`, `elfsha=cd1ccf587e65b403`** (`$SET`/`$LCFG` `afe_settle_freeze_enable`, bench switch for the RF tap characterisation; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-16 to fw 0.23 / lib 0.104, `build=c5c7489-dirty`, `libsha=82444cd`, `elfsha=ce7f7be6686307a4`** (WiFi reconnection: a board that loses its network walks `WIFI_NETWORKS[]` again instead of staying mute; `-dirty` = fw 0.23 flashed before its commit; OTA sent over the home network, the boards came back on in3wifi; verified by tools/udp_fw_versions.py, same `elfsha` on the three); **OTA 2026-10-16 (2) to fw 0.23 / lib 0.104, `build=3ccad36`, `libsha=82444cd`, `elfsha=92e7101794e62747`** (the same source, built clean after its commit; first OTA verified BY MAC by `scripts/build.ps1`, whatever address the board comes back on; same `elfsha` on the three); **OTA 2026-10-17 to fw 0.24 / lib 0.105, `build=3ccad36-dirty`, `libsha=82444cd-dirty`, `elfsha=27be758f8fda77ab`** (HGAC half-open under LED-only saturation: slow step-down only, so a finger clipping at a high RF is no longer locked out; `-dirty` = flashed before the lib and PulseNest commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 to fw 0.25 / lib 0.106, `build=7ae84c5`, `libsha=4ff4bf1`, `elfsha=afe4ecddc311c5a5`** ($CFG names the PI definition, `pi_method_id=PI-METHOD-1`; default R curve relabelled `R-CURVE-STS0163-HOSPNAV-20261004`; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 (2) to fw 0.26 / lib 0.107, `build=1b104db`, `libsha=e5a6008`, `elfsha=83e6966a26bbd476`** (`spo2_clamp_margin` 3 -> 10 %: a curve offset at SaO2 100 % no longer withholds SpO2; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-20 (3) to fw 0.27 / lib 0.108, `build=72fbf49`, `libsha=85b37f6`, `elfsha=2677deb613f9b57a`** (rename: `$CFG`/`$SET` `spo2_r_method2_reg_corr_min`, `$M4` field 36 `R_METHOD2_REG_CORR`, were `spo2_r_corr_min` / `R_CORR`; the boards had taken new hotspot addresses .242/.238/.141, first attempt at the old ones timed out; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-22 to fw 0.28 / lib 0.110, `build=df9d9f2`, `libsha=9cc7ace`, `elfsha=65a47e67e5ff6ad9`** (SpO2 pulse gate `spo2_pulse_gate_enable` on by default, `$M4` field 37 `SPO2_HOLD_REASON`; addresses .143/.77/.93 that day; built clean after both commits; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the three); **OTA 2026-10-28 to fw 0.29 / lib 0.111, `build=df9d9f2-dirty`, `libsha=5fd519d`, `elfsha=6a4a5d1cb25947e0`** (`$CFG` `serial=` from NVS `mb_cfg`/`serial`; reports `serial=none`, no serial provisioned; `-dirty` = flashed before the commit; verified BY MAC by `scripts/build.ps1`); **OTA 2026-11-01 to fw 0.29 / lib 0.115, `build=da4ef9e`, `libsha=12999a2`, `elfsha=9b4d163a40d4d6c5`** (`rsqm_ot_thr` 150 -> 250 ppm, second real-patient calibration on four HOSPNAV babies; built clean after both commits; verified BY MAC by `scripts/build.ps1`, and `$LCFG` through the hub reports `rsqm_ot_thr=2.5000e-04`; `88:50` was off and keeps lib 0.111); **OTA 2026-11-08 to fw 0.29 / lib 0.117, `build=da4ef9e`, `libsha=e1fc847`, `elfsha=646f0ba1bc6098f4`** (`ppg_disp` display modes NO_NORM / NORM / NORM_PI with the SLEW tracker and the display's own PI thresholds; default NO_NORM, so the stream is unchanged until fw 0.30 exposes the `$SET`/`$LCFG` keys; `build=` unchanged because the pin file is not among the hashed paths; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; `88:50` absent again, still lib 0.111); **OTA 2026-11-08 (2) to fw 0.30 / lib 0.117, `build=da4ef9e-dirty`, `libsha=e1fc847`, `elfsha=122a97576b457035`** (`$SET`/`$LCFG` `ppgdisp_mode` and the six tracker / PI-threshold keys; `-dirty` = flashed before the fw 0.30 commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; round trip through the hub on `82:5C`: `$LCFG?` lists the keys, `$SET ppgdisp_mode=norm` echoes, `headroom=5` is refused and stays 1.15, back to `no_norm`); **OTA 2026-11-08 (3) to fw 0.30 / lib 0.117, `build=b4ff083`, `libsha=e1fc847`, `elfsha=226ff9312d672554`** (the same source, built clean after its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two); **OTA 2026-11-09 to fw 0.30 / lib 0.118, `build=b4ff083`, `libsha=c2a9d5c`, `elfsha=9f926a05d73226a5`** (`ppg_disp` band-pass reset while the probe is not applied: the normalized trace is full size 1.2 s after an application instead of 7–8 s; no fw change, `build=` unchanged because the pin file is not hashed; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .186 / .93 that day); **OTA 2026-11-10 to fw 0.30 / lib 0.119, `build=b4ff083`, `libsha=11ae84d`, `elfsha=00580dc4b12b1502`** (`ppg_disp` steep high side: two low-pass biquads at `f_high` after the band-pass, `f_high` the −3 dB corner of the whole chain; no fw change, `build=` unchanged because the pin file is not hashed; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .52 (`87:A4`) / .254 (`82:5C`) that day); **OTA 2026-11-13 to fw 0.30 / lib 0.120, `build=b4ff083`, `libsha=4f56b1b`, `elfsha=9fdef9c4849fd20f`** (PI-METHOD-2: the median of the overlapping 1 s sub-windows of a 7 s window, so a motion burst up to 2 s no longer moves PI; `pi_window_s` 6 -> 7 s; no fw change, `build=` unchanged because the pin file is not hashed; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .18 (`87:A4`) / .221 (`82:5C`) that day); **OTA 2026-11-15 to fw 0.30 / lib 0.121, `build=b4ff083`, `libsha=f3fd922`, `elfsha=ad270bdd1419ce6f`** (HR2's buffer 8 -> 6 s, `hr2_buf_len` 400 -> 300: the first HR2 2 s sooner after the application; no fw change, `build=` unchanged because the pin file is not hashed; flashed before the v0.121 tag, on its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .12 (`87:A4`) / .149 (`82:5C`) that day); **OTA 2026-11-16 to fw 0.30 / lib 0.122, `build=b4ff083`, `libsha=5c5bb4e`, `elfsha=e7d2a37f3d745d33`** (HR1 reads the common front end of the HR1 methods: LowPass4 15 Hz → 100 Hz → high-pass 0.5 Hz, so HR1 is published more often and ~10 s sooner after the application, PulseNest `docs/hr1_methods_20261116.md`; no fw change, `build=` unchanged because the pin file is not hashed; built clean after the v0.122 tag; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two; addresses .12 (`87:A4`) / .149 (`82:5C`) that day); **OTA 2026-11-20 to fw 0.32 / lib 0.124b, `build=4aa7d8a`, `libsha=88c4156`, `elfsha=c67de65bf46767f7`** (pin v0.122 -> v0.124b: the data contract of v0.123 and the display quantities of v0.124; SpO2/HR1/HR2/HR3 in the frames are -1 when not finite, no longer when their SQI is 0; built clean after its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two V18; addresses .118 (`87:A4`) / .219 (`82:5C`) that day); **OTA 2026-11-25 to fw 0.34 / lib 0.124b, `build=915630b`, `libsha=88c4156`, `elfsha=cb5e80d448d2e4c1`** (the board sends `$LCFG` itself once the measurement starts, after HGAC is enabled, so a hub that was up before the board booted no longer keeps a stale `hgac_enable=0`; fw 0.33's `$SET gsm_power` is refused on a V18 and `$CFG` reports `gsm_pwr=none`; built clean after its commit; verified BY MAC by `scripts/build.ps1`, same `elfsha` on the two V18; the hub stayed up through the reboot and its `$LCFG` reports `hgac_enable=1`; addresses .176 (`87:A4`) / .35 (`82:5C`) that day) |
| `10:BD:A3:53:74:4C` | V19 | 19.A (Alex's reading) | `sdkconfig.board.V19` | 2026-11-19 | Second of the two V19.A units (validation batch). Came blank from JLCPCB (ROM looping on `invalid header: 0xffffffff`). **Flashed by USB 2026-11-20 on COM15** through the AIR SENSOR connector (J14), powered from the laptop USB alone, to fw 0.31 / lib 0.122, `build=b4ff083-dirty`, `libsha=5c5bb4e`, `elfsha=e016045b3dc42499` (`-dirty` = flashed before the fw 0.31 commit). After the flash it ran the app (not left in download mode); it joined `ACM-ASUS-RT-B50` (192.168.50.122), not the hotspot, and streams 99.8 datagrams/s to the PC's 192.168.50.88; verified by `tools/udp_fw_versions.py --discover 20`; **OTA 2026-11-20 to fw 0.31 / lib 0.122, `build=c6e99d5`, `libsha=5c5bb4e`, `elfsha=33a2a2e6e54b46e6`** (the same source, built clean after its commit; sent to 192.168.50.122, the board came back on the hotspot at 192.168.137.135, so `scripts/build.ps1` could not verify by IP; verified BY MAC by `tools/udp_fw_versions.py`, 99.9 datagrams/s); **OTA 2026-11-20 (2) to fw 0.32 / lib 0.124b, `build=4aa7d8a`, `libsha=88c4156`, `elfsha=d7538577a4479a1c`** (the same change as the V18 that day; built clean after its commit; verified BY MAC by `scripts/build.ps1`; address .135); **OTA 2026-11-20 (3) to fw 0.33 / lib 0.124b, `build=81f80df`, `libsha=88c4156`, `elfsha=073527bc67c0380f`** (`$SET gsm_power=on|off` and `$CFG gsm_pwr`, for the 2G-burst test; built clean after its commit; verified BY MAC by `scripts/build.ps1`; address .135; the two V18 stayed on fw 0.32, which had nothing new for them, until fw 0.34 on 2026-11-25); **OTA 2026-11-25 to fw 0.34 / lib 0.124b, `build=915630b`, `libsha=88c4156`, `elfsha=700e6ff1c9b887a8`** (the same change as the V18 that day: `$LCFG` sent after HGAC is enabled; built clean after its commit; verified BY MAC by `scripts/build.ps1`; the hub's `$LCFG` reports `hgac_enable=1`; address .140) |
| `10:BD:A3:53:74:50` | V19 | 19.A | — | 2026-11-19 | First V19.A unit: **dedicated to IncuNest** (motherBoard 18.64.0 from IncuNest `dev`, flashed by USB through J14 on 2026-11-19; host `IncuNest-0` on the hotspot). Not a PulseNest target |
| `10:BD:A3:53:74:84` | V19 | 19.A (Alex's word, not read back) | `sdkconfig.board.V19` | 2026-12-02 | Third V19 unit, brought by Alex on 2026-12-02 for the six-finger test. Not known what it carried: plugged in with S2 held, in download mode on COM18 (module with 2 MB PSRAM, as a V19). **Flashed by USB 2026-12-02**, `scripts/build.ps1 V19 -Usb COM18`, to fw 0.34 / lib 0.124b, `build=915630b`, `libsha=88c4156`, **`elfsha=f8817c6309741c5f`** (hash of the data verified). It stayed in download mode after the flash; left with `esptool --before no-reset --after watchdog-reset read-mac`, then joined the hotspot (192.168.137.36, 100.0 datagrams/s); verified BY MAC by `tools/udp_fw_versions.py`, `serial=none`. Its `elfsha` differs from `74:4C`'s (`700e6ff1…`) with the same `build=` and `libsha=` for the reason given for `88:50`: the app description carries the `git describe` of the tree |
| `10:BD:A3:53:73:FC` | V19 | 19.A (Alex's word, not read back) | `sdkconfig.board.V19` | 2026-12-02 | Fourth V19 unit, brought with `74:84` on 2026-12-02. Plugged in with S2 held, in download mode on COM19. **Flashed by USB 2026-12-02**, `scripts/build.ps1 V19 -Usb COM19`, the same image as `74:84`: fw 0.34 / lib 0.124b, `build=915630b`, `libsha=88c4156`, **`elfsha=f8817c6309741c5f`** (hash of the data verified); left download mode with the watchdog reset; joined the hotspot (192.168.137.59, 97.4 datagrams/s); verified BY MAC by `tools/udp_fw_versions.py`, `serial=none` |
| `98:88:E0:11:CC:64` | — | — | — | — | Display HMI. Not a PulseNest target. Its own WiFi client: MQTT, OTA, web, mDNS |

**The silkscreen marks the revision, not the unit.** `18.A` is printed on the board so you can tell
it is a V18, and every V18 board carries it — so it cannot name a unit. The same applies to `15.A`,
`16.A` and `17.A`; those read like unit names in earlier session logs only because there happened to
be one board per revision. **A unit is identified by its MAC.**

Session logs up to 2026-09-11 call the two V18 boards *18.A* and *18.B*; those are Alex's own
suffixes for two units that both read `18.A` on the silkscreen, not markings. Four V18 boards have
existed since 2026-09-18, so the suffixes have run out of usefulness: **use the last three bytes of
the MAC**. On the bench today (2026-12-02): `87:A4`, `82:5C` and `88:50` (V18) and `74:4C`, `74:84` and `73:FC` (V19) for PulseNest; `74:50` (V19) is dedicated to IncuNest. `88:50` carried the IncuNest firmware from early November until 2026-11-30, unused by IncuNest, and is back on PulseNest — `87:B8` went back to the workshop on
2026-09-18. **Rule before any OTA:** a board that `tools/udp_fw_versions.py` does not list is not running PulseNest; do not send it `/update`.

`87:B8` and `87:A4` differ by a single byte and are **different boards, not a typo for each other**.
That still matters now that only one of the two is on the bench: the session log before 2026-09-18
is full of `87:B8`, and reading one of those entries as the board in your hand would attribute its
measurements to the wrong unit.

## Provenance: what `build=` in a capture header really tells you

Every `$CFG` frame carries `build=<git hash>`, and it reaches the header of every capture. A `-dirty`
suffix means the working tree had uncommitted changes when the image was built — but **it does not
say what changed**. On 2026-09-18 the board `87:A4` was flashed as `6e6d036` and, minutes later,
`82:5C` as `6e6d036-dirty`, with identical firmware: in between, only `docs/boards.md` and
`conversation_log.md` had been edited. Same binary, different provenance label.

So `-dirty` was a question, not a verdict.

**Fixed on 2026-09-18 (lab v1.66), and these same three boards are the proof.** Three things
changed:

- `build=` now hashes **only the paths that end up inside the image** (`main/`, the root
  `CMakeLists.txt`, `sdkconfig.defaults`, `sdkconfig.board.*`, this partition CSV), so editing a
  `.md`, the lab script or `tools/` no longer moves it and no longer marks it `-dirty`. The same
  applies to `libsha` against the library's own repository, where the spec sits next to the code.
- The build is reproducible: `CONFIG_APP_REPRODUCIBLE_BUILD=y`, plus the removal of
  `__DATE__`/`__TIME__` from the firmware's startup banner, which a byte-diff proved was the only
  remaining source of non-determinism (68 bytes between two clean builds of identical sources).
  Two builds from scratch now produce byte-identical images.
- `$CFG` carries **`elfsha=`**, the first 8 bytes of the image's own ELF SHA-256, and `idfver=`.

What that buys, and it is the point: after the OTA round of 2026-09-18 the three boards report
`build=7770c6c` **and `elfsha=a60928ae2b710aab`, all three identical**, matching the
`ELF file SHA256` that `esptool image-info build_V18/pulsenest.bin` prints for the file on disk.
`build=` says which commit; `elfsha=` says whether two boards run the same binary — which no
repository hash can, because `build_V18/sdkconfig` is not versioned and `include/wifi_config.h`
is gitignored, and both compile in. Moving the bench to another network edits that header and
produces a different image under an unchanged `build=`; `elfsha` is what notices.

Still worth committing documentation before a flashing session — but now only because a tidy
history is easier to read, not because the label depends on it.

There is also a second per-unit identifier that Alex has seen, whose origin is not yet established
(2026-09-10). One lead, unconfirmed: IncuNest's motherBoard firmware carries a serial number
(`in3.serialNumber`), stored in NVS under `NS_CFG`/`KEY_SERIAL` and described in its own code as
*flasher-provisioned* — written during provisioning at flash time, read back at boot and preserved
across a settings reset, so it is assigned by the flashing process rather than derived from the
hardware. Confirmed in the IncuNest sources (`origin/dev`, `include/config/preferences_keys.h`):
namespace `mb_cfg`, key `serial`, written with `Preferences::putInt` (an NVS int32). Both firmwares
place the `nvs` partition at 0x9000, 0x5000 bytes. **Since fw 0.29 (2026-10-28) PulseNest reads it
at boot and reports it as `serial=` in `$CFG`**, `none` when it is missing. On 2026-10-28 `87:A4`
and `82:5C` both report `serial=none`: never provisioned by the IncuNest flasher, or their NVS was
erased since. Which of the two needs the UART0 console (`# SYS: Serial not found (...)` names the
missing namespace or key). `88:50` was not on the network that day.

## ⚠️ BATTERY connector: the polarity is MIRRORED between V17 and V18

| Revision | Wire at the board's edge (corner) |
|---|---|
| **V17** | **black**, negative |
| **V18** | **red**, positive |

So a battery cable that seats correctly on a V17 is **reversed** if plugged into a V18 the same way
round, and the other way round too. With boards of more than one revision on the same bench this is
a destructive mistake waiting to happen: **check the wire colour against the board's corner every
time, on every board, however many times you have done it before.**

Recorded 2026-09-11, the same day the V16 board died of what looked like incorrect power, with
smoke. The two are not established as connected — the V16's exact cause was not determined — but a
polarity that changes between revisions is one way that kind of failure happens, and it is worth
knowing before it happens again.

## Identifying a board

**Always by MAC, never by IP.** The hotspot's DHCP hands out new addresses constantly — four
different sets in a single day on 2026-09-09. Worse, `arp -a` and `Get-NetNeighbor` list hotspot
clients as `Permanent`, so **an ARP entry does not prove the board is present**: a stale address
stayed listed for hours after the board had moved.

Two reliable ways:

| Over the network | `python tools/udp_fw_versions.py` — lists every board streaming, with `board=`, `mac=`, firmware and library versions, and the git hashes of the build |
|---|---|
| Over USB | the ESP32-S3's native USB reports the **MAC as its USB serial number**, so `serial.tools.list_ports` attributes a COM port to a board *without opening it*. `VID:PID = 303A:1001` is the ESP32-S3 USB-Serial-JTAG |

## What differs between board revisions

For **this** firmware, almost nothing. The AFE4490 pins are defined once in IncuNest's board
dictionary (`motherBoard/include/config/board.h`) **outside every `#if (HW_NUM ...)` branch**:

```
AFE_MISO 37   AFE_MOSI 35   AFE_SCK 36   AFE_ADC_READY 17 (DRDY)   AFE44XX_CS 21
```

So V16, V17 and V18 are electrically identical from the AFE's point of view. Only **V15 differs**,
with DRDY on GPIO 45. What HW18 changes in that dictionary is shunt resistors, the heater current
reference and phototherapy, none of which this firmware touches.

**V19 is the first revision where PulseNest must do more than pick a DRDY pin** (IncuNest
`Hardware/Electronics/Motherboard/CHANGELOG.md`, V19.A; IncuNest `Firmware/docs/hw19.md`):

| Signal | GPIO | Why PulseNest cares |
|---|---|---|
| `AFE_PDN` | 7 | The AFE's PDN finally has a GPIO (R24). Up to V18 the preset pulses GPIO0, which reaches no AFE pin; on V19 GPIO0 is the BOOT button S2 and header J1, so the V19 preset pulses 7 |
| `PWR_5V_EN` | 40 | EN of the 5 V buck, **off at reset** (73k2 pull-down). The 5 V rail feeds the AFE's LED driver and the 3v3_ANA LDO of its receiver, so **without this the AFE never converts**. `board_rails_init()` drives it high at boot |
| `GSM_PWR_EN` | 39 | EN of the SIM800C supply, off at reset. PulseNest drives it low on purpose: no 2G modem idling next to the PPG |

The pins live in `main/Kconfig.projbuild` (`PULSENEST_AFE_PWDN_PIN`, `PULSENEST_PWR_5V_EN_PIN`,
`PULSENEST_GSM_PWR_EN_PIN`; -1 = rail not gated, V15–V18). The module is an ESP32-S3-WROOM-1-**N8R2**
(2 MB quad PSRAM, IO35–37 still free for the AFE's SPI); this firmware does not enable the PSRAM.
Debug UART0 (this firmware's console, 921600) goes to header **J1, which the V19.A batch ships
unpopulated**: 2×3, 2.54 mm, pin 1 `ESP32_EN`, 2 `3v3_dig`, 3 `DEBUG_TX` (IO43), 4 `DGND`, 5
`DEBUG_RX` (IO44), 6 `ESP32_IO0` — the ESP-Prog PROG pinout. Without it, use the network (the lab
needs no UART).

**Then why one build preset per revision?** For **provenance**. `BOARD_VERSION` travels in every
`$CFG` frame and therefore into the header of every capture, so a V18 board flashed with the V17
build would label its captures as V17 for ever. Use the preset that matches the board
(`scripts/build.ps1 V18` → `sdkconfig.board.V18` → `CONFIG_PULSENEST_BOARD_V18`, `main/Kconfig.projbuild`).

## Flashing

The firmware is an **ESP-IDF v6.0.1** project since 2026-09-15 (Arduino/PlatformIO removed after the
port reached parity on the bench). `scripts/build.ps1 <Board>` builds the preset for one revision
into `build_<Board>/`; `-Ota <ip>` flashes it over the air, `-Usb COMxx` over USB.

**Over the air**, for a board already running PulseNest — the normal case:

```powershell
python tools/udp_fw_versions.py             # lists every board streaming: IP, MAC, fw, lib, hashes
.\scripts\build.ps1 V18 -Ota <ip>           # build, POST the raw image to http://<ip>/update, then verify
                                            # (since 2026-10-13) that <ip> comes back reporting the elfsha
                                            # of the image just built; exit code 2 if it does not in ~65 s
```

`-Ota` sends the image as a **raw body** (`curl --data-binary`), which is what the ESP-IDF firmware's
`/update` handler expects. A board still running the **Arduino** firmware (fw ≤ 0.11 built with
PlatformIO) expects a multipart form instead — once, to move it over:

```powershell
curl.exe -sS -m 120 -w "%{http_code}`n" -F update=@build_V18/pulsenest.bin http://<ip>/update
```

**Without any tooling**, from a browser: open `http://<ip>/`, choose `build_V18/pulsenest.bin`, press
*Flash*. The page sends the file the same way (`XMLHttpRequest.send(file)` = raw body) and shows `OK`
or `FAILED`. This is the path to give someone who only has the `.bin`.

The .bin itself is always the same ESP32 application image; what differs is how the HTTP request wraps
it (raw body vs multipart form). Using the wrong wrapping fails safely in both directions: a multipart form to an ESP-IDF board is
rejected on the first chunk (the body starts with the form boundary, not the image magic byte) and
the board answers `FAIL` with the flash untouched; a raw body to an Arduino board finds no `update`
form field and nothing is written either.

The bootloader is not touched by OTA; the Arduino-era bootloader (IDF 4.4) boots the IDF v6 image
without complaint (verified on both V18 boards and the V17, 2026-09-15). The board answers `OK`,
restarts 300 ms later and is back on the WiFi in 15–25 s. `build.ps1 -Ota` waits for that and checks the
`elfsha=` the board reports against the `.bin` it sent (the hub asks `$CFG?` again when a board returns
after 2 s of silence, so the value is fresh, not the cache). `tools/udp_fw_versions.py` reads through the
hub, so it works with `pulsenest_lab.py` open (until 2026-09-16 both wanted UDP port 5005).

Verify the MAC before every OTA. A board was flashed with the wrong build on 2026-06-12 by
targeting an IP without checking.

**Over USB**, for a blank board (native USB port, labelled AIR SENSOR, or a UART0 adapter):

```powershell
.\scripts\build.ps1 V18 -Usb COM15          # idf.py flash: bootloader + partition table + app
```

**A board running another firmware that turns the native USB off** (the IncuNest motherBoard firmware does;
Windows beeps and the COM port is gone within a second): hold **S2 (BOOT)** while plugging the USB in, then
release it. The chip stays in the ROM download mode and the port stays. V18 and V19 both have S2 (on the V18
it was found on 2026-11-30; the blue button is not it). A program that waits for the port and sends esptool's
reset sequence does not catch it in time (tried twice on 2026-11-30). J13 and J14 reach the same native USB.

Building by hand, without the script (from a shell where `export.ps1` has run):

```powershell
idf.py -B build_V18 -DSDKCONFIG=build_V18/sdkconfig -DSDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.board.V18" set-target esp32s3 build
```

### Gotcha: after a USB flash the board can stay in download mode

esptool ends an upload with a reset over the RTS pin, and on these USB-Serial-JTAG boards that can
leave the chip in the **ROM download bootloader** instead of running the application. The symptoms
are silent and misleading: the flash verifies, the COM port is present, and the board never joins
the WiFi and never prints anything. Learned with PlatformIO's esptool 4.5.1 (two board bring-ups on
2026-09-10, the first misdiagnosed as a WiFi problem); not yet re-checked with the esptool that
ESP-IDF v6 ships.

Diagnosing it takes one command — if esptool connects **without** performing a reset, the chip is
sitting in download mode (`esptool` here is the one in the IDF Python environment):

```powershell
esptool --port COM15 --before no_reset read_mac
```

The cure is a reset that does not touch the EN/GPIO0 lines (*"Hard resetting with RTC WDT"*):

```powershell
esptool --port COM15 --after hard_reset read_mac
```

A pyserial RTS pulse is **not** a valid substitute: on these boards it lands the chip in download
mode about as often as not.

### Getting a console on a bare board

The console is **UART0**, the physical pins (`CONFIG_ESP_CONSOLE_UART_DEFAULT`, 921600 baud set by
`console_init()`), exactly where it was under Arduino. On a board with no UART0 wiring there is
therefore no console at all: the native USB port flashes and debugs, but carries no firmware output.
Since fw 0.11 the `$TIMING`/`$TASK` diagnostics also travel over UDP, so the bench needs no console
for them; since fw 0.12 they ride in datagrams of their own, never as slots of a measurement batch
(`# STAT … diag_dropped=` counts the ones that did not fit their queue), and since fw 0.13 `# STAT`
itself takes that queue too — no measurement task calls the network stack.

For a bring-up you can move the console onto the native USB port with a temporary build:
`idf.py -B build_V18 menuconfig` → *Component config → ESP System Settings → Channel for console
output → USB Serial/JTAG*, then rebuild and flash. **Not yet exercised** with this firmware
(2026-09-15); the Arduino-era equivalent (`ARDUINO_USB_CDC_ON_BOOT=1`) worked, with the caveat that
the USB console discards anything written while the host has the port closed — open the port first,
reset the board afterwards. Reflash the standard build when finished.

## Power

The IncuNest board can be powered from the USB connector labelled **AIR SENSOR**, which goes to the
ESP32-S3's native USB — that is where the COM port comes from. A laptop USB port is enough: a board
streams normally on it, at 100 datagrams/s and ~1.07 Mbit/s. Note that it then shares ground with
the PC.

The V17 board (`10:20:BA:14:75:60`) dropped off the WiFi while powered both from 12 V and from
USB, so the supply is not what explains it.

## Bench characterisation of the analog chain (constant light, LEDs covered)

Reference data and report in `docs/rf_taps/` (`rf_tap_report_2026-10-08.md`), produced by
`experiments/rf_tap_bench.py` + `experiments/rf_tap_analyze.py`. Per board, 2026-10-08 (fw 0.22 / lib 0.104,
two light levels):

| Board | `V_TIA` offset (LED phases / ALED phases) | ε of the taps 10K / 25K / 50K / 100K / 250K / 500K / 1M [%] |
|---|---|---|
| `88:50` | −6.4 / −6.3 mV | +0.1 / −0.6 / −0.1 / −1.0 / +1.0 / +0.5 / +0.3 |
| `87:A4` | −4.5 / −4.5 mV | −2.0 / −0.9 / −0.2 / −1.0 / +1.8 / +1.1 / +1.2 |
| `82:5C` | +1.6 / +1.1 mV | −2.9 / −1.0 / −0.2 / −0.6 / +1.9 / +1.3 / +1.5 |

ε = real/nominal − 1 of each feedback resistor, anchored to a zero mean over the taps (10K is
offset-limited, ±2 %). Settling after any RF change: 29 % of the step left after one sample, 1 %
after four, 0.1 % after six, identical on the three chips; the library's 8-sample freeze covers it.
The offset is what makes `V_TIA`-based thresholds board-dependent at low gain; the ε pattern is
what an HGAC move adds to OT as a level step (one tap: −0.5 … +2.9 %, see the report).
