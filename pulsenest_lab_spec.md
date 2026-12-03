# pulsenest_lab — Specification v1.116

Python desktop application for real-time visualization, analysis, algorithm verification
and data capture of PPG/SpO2 signals from the AFE4490 via the `incunest_afe4490` firmware.

Part of the **PulseNest** project — Medical Open World.

---

## 1. Purpose and role

`pulsenest_lab.py` is the PC-side companion to the PulseNest firmware. It is not a utility
script — it is a first-class project deliverable with its own spec and versioning.

Responsibilities:
- Display real-time PPG/SpO2/HR signals received over USB serial or WiFi/UDP from the ESP32-S3.
- Run Python replicas of the firmware SpO2 and HR algorithms for independent verification.
- Provide tunable algorithm windows to explore parameter sensitivity.
- Support SpO2 probe calibration (R-ratio regression).
- Capture and export data to CSV for offline analysis.
- Display FreeRTOS timing stats (CPU budget per algorithm).
- Remote-control AFE4490 hardware parameters in real time ($SET/$CFG protocol).
- Execute parametric AFE sweeps and log results to CSV (AFE SWEEP TEST window).

---

## 2. Dependencies

| Package | Purpose |
|---------|---------|
| `PyQt5` | UI framework (widgets, layouts, signals/slots) |
| `pyqtgraph` | Fast real-time plotting (OpenGL-accelerated) |
| `numpy` | Signal buffers, FFT, autocorrelation |
| `scipy` | Butterworth filter design (`scipy.signal`), peak finding |
| `pyserial` | Serial port access |

Python ≥ 3.9. No PlatformIO or hardware required to run the script.

---

## 2.1 Crash diagnostics

The script is normally launched via `pythonw` (no console), so any unhandled error is
otherwise invisible. Two independent, complementary handlers are installed at the very
top of the module, before any other import:

| Handler | Catches | Output file |
|---------|---------|-------------|
| `sys.excepthook = _crash_handler` | Unhandled **Python** exceptions (any thread reachable by the interpreter) | `crash.log` (appended, timestamped) |
| `faulthandler.enable(file=..., all_threads=True)` | **Native-level** crashes (segfault, Qt/pyqtgraph C++ abort) that bypass `sys.excepthook` entirely | `faulthandler.log` (appended; file handle kept open for the process lifetime, never closed) |

Both log files live next to `pulsenest_lab.py` and are not cleared between runs. If the
process disappears with no visible cause, check `faulthandler.log` first — an empty
`crash.log` combined with a populated `faulthandler.log` indicates a native crash (e.g.
triggered by pyqtgraph axis autorange on extreme-scale data), not a Python-level bug.

---

## 3. Configuration constants

Defined at module level, after imports.

| Constant | Value | Meaning |
|----------|-------|---------|
| `PORT` | `'COM15'` | Default serial port (overridable via UI combo) |
| `BAUD` | `921600` | Serial baud rate — must match firmware |
| `UDP_DATA_PORT` | `5005` | UDP port the host listens on (boards → host). Imported from `pulsenest/net.py`, the host-side source of truth since v1.59; the firmware mirror is `include/wifi_config.h` (`UDP_TARGET_PORT`), gitignored, and `python pulsenest/net.py` checks they agree |
| `UDP_CMD_PORT` | `5006` | UDP port each board listens on (host → board). Same module |
| `SETTINGS_FILE` | `pulsenest_lab.ini` (same dir) | Qt QSettings persistence file |
| `CAPTURES_DIR` | `captures/` (same dir) | Output directory for all CSV captures; created at startup |
| `WINDOW_SIZE` | `500` | Rolling display buffer length (10 s @ 50 Hz) |
| `PPG_WINDOW_SIZE` | `500` | Same as WINDOW_SIZE (kept separate for clarity) |
| `SPO2_CAL_BUFSIZE` | `3000` | SpO2 calibration rolling buffer (60 s @ 50 Hz) |
| `SPO2_RECEIVED_FS` | `50.0` Hz | Effective sample rate after decimation (500 Hz / 10) |

---

## 4. Protocols

### 4.1 Transport layer

Two transports operate in parallel:

| Transport | Direction | Role |
|-----------|-----------|------|
| USB serial (921600 baud) | bidirectional | Data frames + command I/O; always used |
| UDP WiFi (default port 5005) | ESP32 → PC | High-speed data frames; toggled independently |

Only the **active transport** feeds the algorithm/display pipeline. Serial stays open
in both cases to receive `$CFG`/`$DIAG`/`$ERR` responses and to send `$SET`/`$CFG?`/`$DIAG?` commands.

**UDP first-packet activation:** `_active_transport` is NOT switched to `"udp"` when `_connect_udp()` is
called. It switches only when the first UDP datagram arrives (`_on_udp_active()` slot, main thread).
Until then the button shows `UDP WiFi ● LISTEN` and serial remains the active transport.
This prevents the app from appearing frozen when WiFi is not reachable but USB is connected.

| `btn_udp` state | `_active_transport` |
|---|---|
| OFF | `"serial"` |
| LISTEN (UDP thread running; no datagrams yet, **or the user picked SERIAL as source**) | `"serial"` |
| ON (the active board feeds the pipeline) | `"udp"` |
| LOST (v1.45: the active board has been silent for `UDP_LOST_TIMEOUT_S`; not replaced) | `"udp"` |
| READ-ONLY (v1.61: another program holds the hub's control, spec §4.11) | `"udp"` |

The five states are painted by `_set_udp_button(state)`. **READ-ONLY (amber, not red)** is the
one that is NOT about the board: data flows and the algorithms run exactly as in ON, but this
lab instance is not the hub's controller, so every command it sends (`$SET`, `$MODE`, `$CFG?`)
is refused. In practice this means a second lab instance is open — the hub grants control to
whichever subscriber asks first and refuses it to the rest, by name and since when
(`control refused to ... : held by pulsenest_lab since 08:27:01`, logged once per change, not
on every retry). It clears on its own when the holder closes: `HubClient` re-claims the control
every `CTRL_RETRY_S` (5 s) while it wants it and does not have it — found while writing the test
for this: without the retry, a refused instance stayed read-only until restarted, because it had
only ever asked once, at connect(). Verified by `test_pulsenest/udp_multiboard_test.py` phase 11: a rival
subscriber takes the control, the lab still receives and feeds the pipeline, its button reads
READ-ONLY, its `$SET` is not sent, and control returns on its own when the rival leaves.

Since v1.45 the **SOURCE** combo under the
button (§4.8, F2) is where the user picks what feeds the pipeline: `SERIAL COMx` or any board seen on
the UDP port. The buttons only start and stop the transports.

Each transport has its own reader thread: `_serial_reader` and `_udp_reader`.
Both threads enqueue raw bytes into `_serial_queue` or `_udp_queue`. The processing loop
in `_process_frames_tick()` drains the **active** queue only.

Several boards may stream to the data port at the same time. `_udp_reader` demultiplexes
them by source IP and forwards the **active board** only — see §4.8. Commands (`send_cmd`)
always go to the active board's IP on `UDP_CMD_PORT`.

### 4.2 Data frames ($M1–$M4)

All frames are ASCII lines terminated with `\r\n`. Fields are comma-separated.
Every frame ends with `*XX` where `XX` is the XOR checksum of the bytes between `$` and `*`.
Frames with bad checksum are silently discarded.

Frame mode is selected with the `$MODE,Mx` command (no checksum — see §4.3):

| Mode | Content | Firmware boot | pulsenest_lab default |
|------|---------|---------------|-----------------------|
| `$M1` | `$M1,<SmpCnt>,<Ts_us>,<PPG_DISP>*XX` — minimal | | |
| `$M2` | `$M2,<SmpCnt>,<Ts_us>,<PPG_DISP>,<SpO2>,<SpO2_SQI>,<HR3>,<HR3_SQI>,<RSQI>,<DiagCode>,<ProbeState>*XX` | | |
| `$M3` | Full `AFE4490Data` (22 fields, table below) | | |
| `$M4` | M3 + analog debug: `V_TIA`×4, `I_PD`×4, `OT_LED1`, `OT_LED2`, `CH_MASKS`, `RF1`, `RF2` | ✔ | ✔ |

**The two defaults now agree: the firmware boots in `$M4`** (`main.cpp`
`g_incunest_frame_mode`, v1.47 / 2026-09-10), which is the mode the bench actually uses. Until then
it booted in `$M3` while the script requested `$M4`, and closing that gap took a mode persisted in
the .ini, a re-assertion after every detected restart, and a watchdog re-sending `$MODE` every
200 ms. All of that is gone; see §4.9.

Measured cost of the new default, over 40 real frames: `$M4` is 265 bytes against `$M3`'s 140, so
1.07 against 0.57 Mbit/s and 15 against 8 ms of air per second per board at 72 Mbit/s. It also
leaves 22 bytes of margin in the firmware's 288-byte queue slot from boot instead of 147.

`$MODE` still carries no checksum and is not acknowledged, so a mode the script *asked for* is
still never evidence of the mode in force. **Field 0 of every data frame remains the only ground
truth**, and the script treats it as such: see §6.5.1.

#### $M3 — Full data frame

```
$M3,<SmpCnt>,<Ts_us>,<LED2>,<LED1>,<ALED2>,<ALED1>,<LED2_SUB>,<LED1_SUB>,
    <PPG_DISP>,<SpO2>,<SpO2_SQI>,<R>,<PI>,<HR1>,<HR1_SQI>,<HR2>,<HR2_SQI>,
    <HR3>,<HR3_SQI>,<RSQI>,<DiagCode>,<ProbeState>*XX
```

| Field | Type | Description |
|-------|------|-------------|
| `SmpCnt` | int | Sample counter (firmware, rolls over) |
| `Ts_us` | int | ESP32 timestamp in µs (`micros()`) |
| `LED2` | int32 | LED2VAL — RED raw ADC [counts] |
| `LED1` | int32 | LED1VAL — IR raw ADC [counts] |
| `ALED2` | int32 | ALED2VAL — ambient after RED LED [counts] |
| `ALED1` | int32 | ALED1VAL — ambient after IR LED [counts] |
| `LED2_SUB` | int32 | LED2 − ALED2 — RED ambient-corrected [counts] |
| `LED1_SUB` | int32 | LED1 − ALED1 — IR ambient-corrected [counts] |
| `PPG_DISP` | float | Display PPG, OT domain (lib v0.69): BPF(OT_LED1/OT_LED2) → negated (display only). NOT normalized — a candidate `ppg_disp_norm` (PI-weighted [0..1]) is backlog. [A/A, tiny magnitude ~1e-5..1e-6] |
| `SpO2` | float | SpO2 [%] |
| `SpO2_SQI` | float | SpO2 Signal Quality Index [0–1] |
| `R` | float | Modulation ratio: (AC_red/DC_red)/(AC_ir/DC_ir) [dimensionless] |
| `PI` | float | Perfusion Index: AC_ir/DC_ir × 100 [%] |
| `HR1` | float | HR via peak detection [bpm] |
| `HR1_SQI` | float | HR1 SQI [0–1] |
| `HR2` | float | HR via autocorrelation [bpm] |
| `HR2_SQI` | float | HR2 SQI [0–1] |
| `HR3` | float | HR via FFT+HPS [bpm] |
| `HR3_SQI` | float | HR3 SQI [0–1] |
| `RSQI` | uint8 | Raw Signal Quality Index: 0=invalid, 1=valid |
| `DiagCode` | uint32 | Diagnostic bitmask (AFE hardware faults + RSQM flags) |
| `ProbeState` | int | 0=DISCONNECTED, 1=OT_HIGH, 2=APPLIED, 3=AMB_SATURATING, 4=ONLY_LED_SATURATING (lib v0.90 names; until v0.89: 1=NOT_APPLIED, 3=SATURATING — same values, so old CSVs still read) |

#### $M4 — Debug frame (default)

`$M4` = the 22 `$M3` fields followed by 11 analog debug fields from
`AFE4490DebugData::analog` (`AFE4490AnalogState`, lib ≥ v0.35), plus 2 RF fields
(lib ≥ v0.37) and, since fw 0.19, `R_METHOD2_REG_CORR` — 14 fields total:

```
...,<V_TIA_LED1>,<V_TIA_LED2>,<V_TIA_ALED1>,<V_TIA_ALED2>,
    <I_PD_LED1>,<I_PD_LED2>,<I_PD_ALED1>,<I_PD_ALED2>,
    <OT_LED1>,<OT_LED2>,<CH_MASKS>,
    <RF1>,<RF2>,<R_METHOD2_REG_CORR>*XX
```

| Field | Format | Description |
|-------|--------|-------------|
| `V_TIA_*` | `%.4e` | TIA differential output voltage per channel [V] |
| `I_PD_*` | `%.4e` | Photodiode current per channel [A] |
| `OT_LED1`, `OT_LED2` | `%.6e` | Optical transmittance `(I_PD_LEDx − I_PD_ALEDx) / I_LEDx` [A/A], firmware-computed in `_compute_analog_state()` (7 significant figures, v0.17+) |
| `CH_MASKS` | `%04X` hex | Validity masks packed in 4 nibbles: bits[3:0]=`adc_sat_pos`, [7:4]=`adc_sat_neg`, [11:8]=`tia_over_fs`, [15:12]=`tia_over_lin`. Within each nibble, bit = channel per `AFE4490Ch`: LED1=0, ALED1=1, LED2=2, ALED2=3. `0000` = all channels CLEAN |
| `RF1`, `RF2` | string | Actual TIA feedback resistor in use for LED1/LED2 at this sample (e.g. `"500K"`, via `afeRFToStr()`) — the live config value, whoever set it (manual `$SET` or HGAC Phase 1 descent), so it is not a static config value. Renamed from `HGAC_RF1`/`HGAC_RF2` in lib v0.81/spec v1.29 — the old name wrongly implied HGAC always computed it |

| `R_METHOD2_REG_CORR` | `%.4f` | Field 36 (fw 0.19, lib v0.100; `R_CORR` until fw 0.26 / lab v1.92): the correlation r of R-METHOD-2's regression, the fit's own quality (SpO2 is withheld below `spo2_r_method2_reg_corr_min`); `nan` under R-METHOD-1, during warm-up and when the probe is not applied. Recorded as `R_METHOD2_REG_CORR` in P1 captures. Parsed into `PPGMonitor.data_r_method2_reg_corr` (NaN = no value) and shown since v1.91: `r:` in the SpO2 title of PPG Plots and ALGO RESULTS, and `r fw` in SPO2TEST (plot 4 and the value table). |
| `SPO2_HOLD_REASON` | `%u` | Field 37 (fw 0.28, lib v0.110): why SpO2 is withheld — `SpO2HoldReason` 0 none (published), 1 probe, 2 window, 3 eps, 4 reg_corr, 5 PI, 6 range, 7 pulse gate (HR3 has not identified a pulse); the first failing gate. Parsed into `PPGMonitor.data_spo2_hold_reason` (NaN with older firmware); shown as `hold: <name>` in the SpO2 title of PPG Plots / ALGO RESULTS while SpO2 is withheld, as a SIGNAL STATS row, and in SPO2TEST (value table row, fw vs mirror). Recorded as `SPO2_HOLD_REASON` in P1 captures. |

The script requires ≥ 34 fields to accept the `$M4` analog block (frames from
firmware older than lib v0.35+`CH_MASKS` are parsed as `$M3` with zeroed analog data).
OT values are **not** computed locally anymore — they are read from the frame.

### 4.3 Diagnostic and control frames

All sent by the script over **serial** (regardless of active transport).

#### $CFG? — Request current configuration

```
$CFG?*XX
```

Firmware responds with a `$CFG` frame (see §4.5).

#### $SET — Set a hardware parameter

```
$SET,<key>,<value>*XX
```

Firmware applies the change and responds with an updated `$CFG` frame to confirm.
On error the firmware responds with `$ERR,<reason>*XX`.

Parameters accepted by `$SET`:

| Key | Values | Description |
|-----|--------|-------------|
| `led1` | 0–255 | LED1 (IR) drive DAC code |
| `led2` | 0–255 | LED2 (RED) drive DAC code |
| `ledrange` | 75, 150 | LED current full-scale range (mA) |
| `ensepgain` | 0, 1 | Enable separate gain for LED1/LED2 TIA |
| `tiagain1` | 0–6 | LED1 TIA feedback resistor index (RF1) |
| `tiacf1` | 0–31 | LED1 TIA feedback capacitor code (CF1) — `CF_LED[4:0]`, 32 steps 5–250 pF |
| `stg21` | 0–4 | LED1 stage-2 gain index (RG1) |
| `stage2en1` | 0, 1 | Enable stage-2 for LED1 |
| `tiagain2` | 0–6 | LED2 TIA feedback resistor index (RF2) |
| `tiacf2` | 0–31 | LED2 TIA feedback capacitor code (CF2) — `CF_LED[4:0]`, 32 steps 5–250 pF |
| `stg22` | 0–4 | LED2 stage-2 gain index (RG2) |
| `stage2en2` | 0, 1 | Enable stage-2 for LED2 |
| `ambdac` | 0–10 | Ambient cancellation current (µA, 2 µA/step) |
| `sr` | timing | Sample rate register |
| `numav` | int | Number of averages |
| `t1`–`t28` | int | Raw AFE4490 timing registers |

#### $DIAG? — Request hardware diagnostic

```
$DIAG?*XX
```

Firmware runs the AFE4490 internal diagnostic test and responds with `$DIAG`.

### 4.4 Firmware response frames

All emitted by the firmware asynchronously.

#### $CFG — Configuration report

```
$CFG,led1=<v>,led2=<v>,range=<v>,tia1=<v>,cf1=<v>,stg21=<v>,stage2en1=<v>,
     tia2=<v>,cf2=<v>,stg22=<v>,stage2en2=<v>,ambdac=<v>,sr=<v>,numav=<v>,
     ensepgain=<v>,...,board=<v>,mac=<v>,serial=<v>,fw=<v>,lib=<v>,build=<v>,libsha=<v>,
     elfsha=<v>,idfver=<v>,cause=<v>,ts_us=<v>,hgac_rf_changes=<v>*XX
```

Emitted after `$SET` (`cause=set`), in response to `$CFG?` (`cause=query`) and — **fw 0.15,
2026-09-22** — whenever HGAC has moved RF (`cause=hgac`): the library counts and timestamps
each move (`hgacRfChangeCount()`, lib v0.94), and `Cmd_Task` turns every new count into a
`$CFG` within its 50 ms tick, because no measurement task may call the network. `ts_us` is the
instant the configuration became what the frame says (for `hgac`, the move itself, on the same
`esp_timer` clock as the rows' `Ts_us`; otherwise the emission); `hgac_rf_changes` is the running
count since boot — a jump of two between frames means two moves landed in one tick. Every
consumer parses `$CFG` as `key=value` pairs and ignores unknown keys, so the three new keys
break nothing. **`serial` (fw 0.29, 2026-10-28)** is the board serial number the firmware reads
at boot from NVS (namespace `mb_cfg`, key `serial`, int32), where the IncuNest motherBoard
firmware stores it when a board is provisioned; `none` when the namespace or key is missing, so
an absent serial is never read as serial 0. Older firmware does not send it (the lab shows `?`).
Parsed by
`_on_cfg_frame_received()` → populates `_last_cfg` dict and updates `HWConfigWindow`.

**Provenance fields (firmware change, 2026-09-05/06).** `fw` = PulseNest firmware version
(`PULSENEST_FW_VERSION`, promoted from a literal inside the startup banner), `lib` =
`INCUNEST_AFE4490_VERSION`, and **two** git hashes, because the firmware is built from two
repositories and a change in one does not move the other's hash:

| Field | What it identifies | Source |
|---|---|---|
| `build` | the commit this project was built from | `PULSENEST_GIT_HASH` |
| `libsha` | the commit of `incunest_afe4490` | `INCUNEST_GIT_HASH` |
| `elfsha` (v1.66) | **the image itself** — first 8 bytes of its ELF SHA-256, 16 hex | `esp_app_get_description()->app_elf_sha256` |
| `idfver` (v1.66) | the toolchain | `esp_app_get_description()->idf_ver` |

**Why a fourth field, and why the first two were not enough (measured 2026-09-18).** Three boards
on the bench reported three different `build=` — `cccf6ee`, `6e6d036`, `6e6d036-dirty` — **while
running the same firmware**: between the first two there are 25 commits and not one touches
`main/`; the `-dirty` came from two `.md` files edited between one flash and the next. A repository
hash answers "what did the working tree look like", and this repository holds the lab script, the
hub, `tools/` and the documentation, none of which reach the chip. That produces two errors, and
the second is the dangerous one: *the same `build=` on different binaries* (the `sdkconfig` of each
board is not versioned, `include/wifi_config.h` is gitignored — both compile in), and *a different
`build=` on the same binary*, which invites hunting for a firmware difference that does not exist
and discarding captures that were comparable.

Three changes, in the order they must be applied:

1. **`scripts/gen_build_version.py` hashes only what enters the image** (`main/`, the root
   `CMakeLists.txt`, `sdkconfig.defaults`, `sdkconfig.board.*`, the partition CSV; for the library,
   exactly what its `idf_component_register()` compiles, so editing the spec — mandatory on every
   design change — no longer moves `libsha`). Verified: the scoped hash is `364ad3a` from `HEAD`,
   from `cccf6ee` and from `6e6d036` — one answer for the three boards, matching their common
   `fw=0.13` — and a spec-only commit in the library (`d81fadc`) correctly reports `74f8070`.
   An allow-list, not "everything except docs": anything new can only reach the image through a
   file already on the list (`main/CMakeLists.txt` registers sources, the root one components,
   `sdkconfig.*` the options), so nothing slips in silently.
2. **`CONFIG_APP_REPRODUCIBLE_BUILD=y`** (`sdkconfig.defaults`), without which the compile
   timestamp travels inside the image and any fingerprint of it distinguishes *compilations*
   rather than *codes*. It was not sufficient on its own: two clean builds of identical sources
   still differed in exactly **68 bytes**, and the diff located the cause in **our own startup
   banner** (`__DATE__ " " __TIME__`) — the other 65 bytes were its consequences, the app
   descriptor's SHA and the image checksum. With the banner's timestamp removed (nothing is lost:
   `build`/`libsha` say which commit, `elfsha` which image, `idfver` which toolchain), two
   independent builds from scratch now produce **byte-identical images**.
3. **`elfsha`/`idfver` in `$CFG`**, which is what finally answers "do these two boards run the
   same binary" and covers what git cannot see: a pass through `menuconfig`, a toolchain change,
   an OTA that answered `OK` without taking, and above all `include/wifi_config.h` — gitignored
   because it carries WiFi credentials, yet holding the SSIDs, the target PC address per network
   and the UDP ports, all compiled in. Moving the bench to another network (a hospital, say)
   means a different binary that no repository hash can distinguish.

Frame budget, measured on the bench rather than estimated: the real `$CFG` is **447–453 B** on the
three boards (the code comment claiming ~560 was an overestimate), the two fields add 38, and
`snprintf` may use 714 of the 720-byte buffer — **223 B of margin**.

They matter because the `FW_*` columns of a CSV become uninterpretable as soon as the algorithms
change, and a version number alone does not identify a build — during development most builds are
uncommitted work on top of the same version, which is what the hash pins down. A **`-dirty`
suffix** marks a working tree with uncommitted changes, i.e. a build that matches no commit and
cannot be reproduced from the hash alone. That is the normal case while developing, so staying
silent about it would be misleading.

`scripts/gen_build_version.py` produces both, run by a CMake custom target on **every** build and
written to `build_<Board>/build_version.h` (`PULSENEST_GIT_HASH`, `INCUNEST_GIT_HASH`); the header
is only rewritten when a hash changes, so an unchanged tree does not recompile. Until fw 0.10 the
PlatformIO pre-build script `scripts/pre_build_hash.py` injected the same two values as `-D` flags
(after an episode where it looked for the library only under `.pio/libdeps/` and the hash fell
back to `unknown` in the captures); it left with PlatformIO on 2026-09-15.

The firmware-side buffer was raised 600 → 720 bytes at the same time, **with an explicit truncation
guard**: `snprintf` was already truncating silently at the limit and the checksum was appended
afterwards regardless, so an over-long frame would have arrived as well-formed but incomplete. It
now emits `$ERR,CFG,frame too long (...)` instead. Since firmware 0.10 the same guard
(`frame_finish()`) closes **every** `$` frame — `$M1..$M4`, `$TCFG`, `$LCFG`, `$DIAG` — see §4.4.

#### $LCFG — Library/algorithm parameter report

```
$LCFG,rsqm_ot_thr=<v>,rsqm_disconn_led_sub_thr=<v>,rsqm_disconn_i_pd_thr=<v>,
      rsqm_probe_state_min_s=<v>,
      hgac_enable=<0|1>,hgac_v_tia_high2=<v>,hgac_v_tia_high1=<v>,hgac_v_tia_low1=<v>,
      hgac_ema_fast_tau_s=<v>,hgac_ema_slow_tau_s=<v>,hgac_ema_ambient_tau_s=<v>,
      spo2_r_method=<1|2>,spo2_r_method2_reg_corr_min=<v>,spo2_pulse_gate_enable=<0|1>,
      spo2_window_s=<v>,pi_window_s=<v>,afe_settle_freeze_enable=<0|1>,
      ppgdisp_mode=<no_norm|norm|norm_pi>,ppgdisp_norm_rise_per_s=<v>,ppgdisp_norm_win_s=<v>,
      ppgdisp_norm_tau_s=<v>,ppgdisp_norm_headroom=<v>,ppgdisp_norm_pi_lo=<v>,ppgdisp_norm_pi_hi=<v>*XX
```

(`ppgdisp_*` since fw 0.30 / lib v0.117: the display mode of `ppg_disp` (library spec §5.9) and the
parameters of its SLEW tracker and PI mapping. `$SET,ppgdisp_mode,<no_norm|norm|norm_pi>` takes the
name, not a number; a tracker or PI key sends its siblings unchanged, and the echo is the value in
force, so a value the library rejects shows up as unchanged in LIB CONFIG. `_on_lcfg_frame_received()`
keeps `ppgdisp_mode` and pushes it to the PPG plots (§7.1, §7.2) and to PPGDISPLAB (§7.22).)

(`spo2_r_method` and `spo2_r_method2_reg_corr_min` since fw 0.18 / lib v0.100; `$SET,spo2_r_method,<1|2>` also
re-emits `$CFG`, whose `spo2_r_method_id` names the method in force (and, since fw 0.25 / lib v0.106, `pi_method_id` names the PI definition; the `$CFG` notes print it, `? (fw < 0.25)` for older firmware). `spo2_window_s` and
`pi_window_s` since fw 0.20 / lib v0.102: the averaging windows in seconds, clamped 2–12 by the
library, so the echo is the value in force.) Emitted after a library
`$SET` command and in response to `$LCFG?`. Parsed by
`_on_lcfg_frame_received()` → updates `LIBConfigWindow`.

#### $TCFG — Raw timing registers

```
$TCFG,t1=<v>,...,t28=<v>*XX
```

Emitted alongside `$CFG` for timing-register changes. Parsed by `_on_tcfg_frame_received()`.

#### $DIAG — Diagnostic result

```
$DIAG,<raw_hex>*XX
```

32-bit diagnostic register. Parsed by `_on_diag_frame_received()` → updates `DiagnosticsWindow`.

#### $TIMING — Algorithm timing stats

```
$TIMING,<hr1_mean_us>,<hr1_max_us>,<hr2fp_mean_us>,<hr2fp_max_us>,
        <hr3fp_mean_us>,<hr3fp_max_us>,<spo2_mean_us>,<spo2_max_us>,
        <cycle_mean_us>,<cycle_max_us>,
        <hr2cmp_mean_us>,<hr2cmp_max_us>,<hr3cmp_mean_us>,<hr3cmp_max_us>,
        <stack_free>,<spi_mean_us>,<spi_max_us>*XX
```

Emitted every ~5 s. Requires `INCUNEST_TIMING_STATS=1`. `spi_*` (lib ≥ v0.92, appended last) is
the cost of the six 4-byte SPI frames that read one sample; the parser accepts both the 15- and
the 17-value frame. Since fw 0.11 the frame also arrives on the UDP data stream (the firmware
tees the library's console lines into it), so the window no longer needs a UART; with several
boards only the ACTIVE one updates it (v1.51).

#### $TASK — FreeRTOS task info

```
$TASK,<name>,<cpu_pct_x10>,<stack_words>*XX
```

One frame per task, after `$TIMING`. Sequence terminated by `$TASKS_END`.

#### $ERR — Error response

```
$ERR,<reason>*XX
```

Firmware rejected a `$SET` command. Logged to Serial Console and shown in `HWConfigWindow` status bar.

**Frame-length guard (firmware 0.10).** Every `$` frame the firmware emits is closed by one
function, `frame_finish()`, which checks the `snprintf` return **before** appending `*XX\r\n`. If
the payload did not fit its buffer the frame is **dropped, never truncated** — `n` would be what
`snprintf` *would have written*, and using it as an index reads past the buffer and underflows
`sizeof(buf) - n` (stack corruption). Until 0.10 only `$CFG` had this guard; the data frames
did not, and the `%f` fields of `$M3`/`$M4` cannot be bounded by the format
(`experiments/frame_size_bounds.py`: worst case 727 B against a 512 B buffer). A second guard in
`udp_send()` drops a frame longer than the 288 B queue slot instead of `strlcpy`-truncating it
(a truncated frame was glued to the next one in the batch → two BAD CHK, no cause visible).

Both guards count into one firmware counter, reported in the periodic `# STAT` line
(`frame_dropped=`) and announced with a **rate-limited** error — on the first drop and then
every 500 — so a persistent overflow cannot stall the 500 Hz task with serial output:

```
$ERR,<TAG>,frame too long (<n> bytes, buffer <size>), dropped x<count>
$ERR,<M?>,frame too long for UDP slot (<len> bytes, slot 288), dropped x<count>
```

`<TAG>` is `M1`..`M4`, `CFG`, `TCFG`, `LCFG` or `DIAG`. The script treats these like any `$ERR`:
logged as `⚠ FIRMWARE ERROR` and shown in the config windows' status bars. Neither guard
*guarantees* the budget — that needs the field clamping / frame trimming of the open task — but
they turn a memory corruption into a lost, counted, visible frame.

#### # lines — System messages

Lines starting with `#` are human-readable status messages from the firmware:
- `# SYS: ...` — startup info (chip, flash, heap)
- `# STAT n=<samples> tx_dropped=<k> frame_dropped=<k>` — every 5000 samples (~10 s at 500 Hz):
  frames skipped because the serial TX buffer was full, and frames dropped by the length guards
  (§4.4 `$ERR`). Both should read 0 on a healthy bench.
- `# incunest_afe4490 started` — library started
- `# frame mode ...` — frame mode change
- `# RESET_REASON: <reason>` — sent once over UDP after every boot (WiFi reconnect);
  logged as `[RESET] ESP32 rebooted — reason: <reason>`. Reasons: POWERON, SW_RESET,
  PANIC, INT_WDT, TASK_WDT, BROWNOUT, etc. Used to diagnose sporadic firmware resets.

Any other `#` line is appended to the Serial Console window (if open) but not logged.

### 4.5 Checksum

XOR of all bytes between `$` and `*` (exclusive). Validated on every data frame.
Frames with bad checksum are silently discarded.

### 4.6 Per-frame integrity check: RED_Sub / IR_Sub

When parsing live M1 frames, the script verifies:
```
RED_Sub == RED − RED_Amb
IR_Sub  == IR  − IR_Amb
```
If a mismatch is found, it is logged to the Serial Console as `[CHK] SUB MISMATCH #N`.
First 5 mismatches are always logged; thereafter one every 100. Counter: `_sub_mismatch_count`.

### 4.7 Data flow

```
ESP32 SERIAL (921600 baud)          ESP32 UDP WiFi (port 5005)
      │                                        │
      ▼                                        ▼
_serial_reader thread                   _udp_reader thread
  readline() loop                         recvfrom() loop
  → _serial_queue (Queue)                 demux by source IP, board registry (§4.8)
                                          → _udp_queue (Queue) — active board only
      │                                        │
      └──────────────┬─────────────────────────┘
                     ▼  active transport only
            _process_frames_tick()  (QTimer ~20ms)
              drain queue
              parse frames → update deque buffers
              update algorithms (HR1TEST, HR2TEST, etc.)
                     │
                     ▼
            _render_timer tick (QTimer ~50ms)
              render plots in open subwindows
```

Two separate timers decouple data ingestion from rendering:
- `_process_frames_tick()`: runs at ~20 ms, drains the queue, updates all deque buffers,
  runs Python algorithm replicas (`HR1TestCalc`, `HR2TestCalc`, etc.).
- `_render_timer` tick: runs at ~50 ms, refreshes plots in all open subwindows using current buffers.

`_reader_thread` / `_udp_reader` run in daemon threads. They only read bytes and enqueue lines
— no parsing, no UI calls. This ensures no frames are dropped during slow rendering.

### 4.8 Multi-board UDP reception (v1.44)

Several boards can stream to the same data port at once — the bench with 16.A and 17.A, and
later IncuNest units emitting PulseNest frames. Before v1.44 `_udp_reader` had one implicit
source: a change of source IP was only logged and `_esp32_ip` overwritten, so two boards
interleaved their frames in the pipeline, the gap detector fired continuously and commands went
to whichever board had spoken last (precedent 2026-06-11). Design decisions D1–D9 are recorded in
`conversation_log.md`, session 2026-09-08 (night); this section is what v1.44 implements (phase F1:
reception only, no UI).

**Principles**

1. **Demultiplex by source IP, identify by MAC.** Every datagram is attributed to its source IP.
   The stable identity is the `mac=` field of the board's `$CFG` frame (§4.4), together with
   `board=`, `fw=`, `lib=`, `build=`, `libsha=`.
2. **One active board feeds the pipeline.** The first source to speak becomes the active board
   (`_esp32_ip`). Only its lines enter `_udp_queue`; everything downstream (§4.7) is unchanged.
   Other boards are registered, identified, counted and **dropped in the reader thread** — no line
   of theirs reaches `_process_frames_tick()`, so HW CONFIG, LIB CONFIG, the quick RF combos and
   the LabCapture notes can never be fed by another board's `$CFG`/`$LCFG`.
3. **Never switch automatically.** A board silent for `UDP_LOST_TIMEOUT_S` (2 s) is flagged
   **LOST** and logged once; the active binding stays. Changing the active board is a user
   decision (phase F2 selector). A LOST board that speaks again is logged as back.
4. **Follow the MAC across a DHCP change.** A non-active board whose `$CFG` carries the active
   board's MAC is the same hardware after a reboot into a new lease: the active binding moves to
   the new IP, the stale entry is removed, and data and commands follow the hardware. The frames
   that arrived before its `$CFG` reply (typically ≤ 3 datagrams, ≈ 30 ms) are dropped — negligible
   against the reboot itself.

**Registry.** `PPGMonitor._udp_boards` maps source IP → `UdpBoard` (module-level class), under
`_udp_boards_lock`. The reader thread is the only writer, except `bad_chk`, which the drain
increments under the same lock via `_udp_note_bad_chk()`. The main thread reads copies with
`udp_boards_snapshot()` (list of dicts, oldest first). `_connect_udp()` and `_disconnect_udp()`
clear it.

| `UdpBoard` field | Meaning |
|---|---|
| `ip`, `mac`, `board`, `fw`, `lib`, `build`, `libsha`, `elfsha`, `idfver` | identity; all but `ip` come from `$CFG` (`None` until it arrives) |
| `state(active_ip)` | `ACTIVE` (feeds the pipeline), `PRESENT` (seen, dropped), `LOST` (silent > `UDP_LOST_TIMEOUT_S`) |
| `first_seen`, `last_seen` | `time.perf_counter()` |
| `datagrams`, `bytes` | datagrams and payload bytes received, of every kind |
| `data_datagrams` | datagrams carrying at least one data frame — the denominator of `frm/dgram` (v1.54). With firmware 0.12 the diagnostic burst is a datagram of its own, so `datagrams − data_datagrams` = diagnostic datagrams |
| `frames` | `$M1`–`$M4` data frames |
| `other_lines` | `$CFG`, `$LCFG`, `$TCFG`, `$ERR`, `#` comments… |
| `partial_datagrams` | datagrams with at least one data frame and **fewer than `UDP_BATCH_SIZE` lines in total**: the firmware closed the batch before filling it, i.e. a frame did not arrive within its 12 ms timeout. Counted on data frames alone until v1.53, which made the library's diagnostic lines look like stuttering — see below |
| `max_line_len` | longest data frame seen, bytes — the watch for the 288-byte firmware slot (`UDP_QUEUE_FRAME_SIZE`) |
| `gaps_air` | lost samples whose gap is a whole multiple of `UDP_BATCH_SIZE`: the datagram never arrived |
| `gaps_queue` | lost samples with a remainder: frames dropped in the ESP32 UDP queue before batching |
| `bad_chk` | checksum failures — active board only (validated by the drain, §4.5) |
| `not_active` | lines received while the board was **not** the active source, hence not forwarded to the algorithm pipeline (they still feed MULTI CAPTURE). Deliberate (decision D2) and cumulative since registration — **not a loss counter**. Named `dropped` until v1.48; renamed because on the bench it read like packet loss |
| `cfg_requests` | `$CFG?` identity requests sent by the reader thread |

**Identity acquisition.** The active board is asked through the normal path: `_on_udp_active()`
schedules `request_chip_config(notify_lab_capture=False)` 300 ms after activation, so the reply
also refreshes HW CONFIG and is parsed by the reader on its way to the queue. Non-active boards
are queried by the reader itself with `$CFG?` on `UDP_CMD_PORT` from a dedicated socket
(`id_query`), on registration and then every `UDP_CFG_RETRY_S` (3 s) while unidentified, at most
`UDP_CFG_MAX_REQUESTS` (3) times. Their reply is parsed in the reader (`identity_from_cfg()`) and
dropped.

**Gap detection (Punto B) is per board**, each with its own `last_cnt`, so counters of different
boards never corrupt each other's gap arithmetic. Only the active board updates `_gaps_B` (PYTHON TIMING
"Ingestion") and emits the `[GAP B/UDP]` log line; the others only accumulate `gaps_air` /
`gaps_queue`. The classification uses the batching invariant of `UDP_Task` (§4.2): frames travel
`UDP_BATCH_SIZE` = 5 per datagram, so a gap of 5, 10, 15… is a datagram lost on the air and any
other gap is the ESP32 discarding frames from its own queue.

**What the shared counter actually did (measured 2026-09-09, `experiments/udp_gap_algo_compare.py`).**
Both detectors were replayed over the *same* recorded arrival sequence of the two live boards,
20 015 data frames in 4 007 datagrams over 20 s, so the only variable is the algorithm. Frames
travel in runs of `UDP_BATCH_SIZE`, so **19.4 %** of consecutive deltas cross a board boundary and
are meaningless to a shared counter. What happens to them depends on how far apart the two sample
counters are, and the 0 < gap ≤ 5000 plausibility window decides which way it fails:

| Counter difference between boards | Old shared-counter detector |
|---|---|
| Below 5000 samples (boards booted within ~10 s of each other) | boundary deltas land inside the window and are counted: a storm of **false** gaps (the 2026-06-11 precedent) |
| Above 5000 samples (the normal case; 2.14 M samples apart in this measurement) | boundary deltas are rejected as implausible and **silently discarded — the detector goes blind** |

The blindness is the worse failure and it was demonstrated: with one whole datagram of the active
board removed from the recording, the per-board detector reports 5 samples lost on the air, while
the shared-counter detector reports **nothing at all** — a lost datagram manifests exactly at a run
boundary. Replaying either board on its own, both detectors agree (5 samples, 1 event), which is
also what confirms the live 0 is a genuinely clean link and not an artifact of the new code.

**Observability.** Main-log lines: first datagram (active board), new board registered, board
identified (`ip board mac — fw lib build`), LOST / back, MAC follow. Every `UDP_NET_SUMMARY_S`
(10 s) the reader posts one host-generated line per board to UDP COM (§7.5) through
`_sig_udpcom_line` — it never enters the queue, so it cannot be mistaken for firmware output:

```
# NET 192.168.137.142 incunest_V16 10:51:DB:50:48:F8 ACTIVE | 100.5 dgram/s 4.99 frm/dgram 1068 kbit/s | maxlen 265 partial 0 | gaps air 0 queue 0 | bad_chk 0 | not_active 0 | q 25
```

Rates are over the interval since the previous line; `q` is `_udp_queue.qsize()` at that moment
(frames waiting for the next drain tick). Every counter is cumulative since the board was
registered, not a rate.

**v1.53 — what counts as a partial batch.** The library emits five diagnostic lines every 5 s
(`$TIMING` + one `$TASK` per task + `$TASKS_END`) and, since firmware 0.11, the console tee puts
them on the **same queue as the data frames**, so they take slots in two otherwise full datagrams.
Counting data frames alone therefore reported ~4 partial batches per 10 s on an idle, healthy link.
Measured 2026-09-15 over 25 s of three boards (2507 datagrams each): 8 / 8 / 10 such datagrams,
**every one of them carrying the full five lines**, and not a single genuinely short batch. The
rule is now `n_data > 0 and n_lines < UDP_BATCH_SIZE`, which reports 0 on that same recording and
still catches a batch closed by the 12 ms timeout. A datagram with no data frame at all (the
firmware's immediate `udp_send_line()` replies: `# STAT`, `$CFG`, `$ERR`) never counted and still
does not.

**Firmware 0.12 / v1.54 — the invariant.** Alex did not want measurements and diagnostics mixed
at all, so the firmware now keeps **two queues**: `g_udp_data_queue` for `$M1..$M4` and
`g_udp_diag_queue` for the console tee (`$TIMING`, `$TASK`, `$TASKS_END`). `UDP_Task` sends the data
batch and then drains the diagnostic queue into a datagram of its own (at most `UDP_BATCH_SIZE`
lines, same MTU guard). Consequences the host can rely on:
- **A data datagram carries exactly `UDP_BATCH_SIZE` frames**, with a single exception: the
  firmware closed the batch because the next frame did not arrive within 12 ms. That is a real
  stutter and it is what `partial` counts — there are no benign partial batches any more.
- The classification of a lost datagram in `note_gap()` (multiple of 5 = lost in the air, remainder =
  dropped in the ESP32 queue) is exact, not a heuristic.
- A diagnostic burst can only lose itself: it no longer competes with the measurements for the 64
  data slots. Its own drops are counted in `# STAT … diag_dropped=`.
- **Firmware 0.13:** `# STAT` and the frame-too-long `$ERR` take the diagnostic queue too
  (`diag_printf()`), so no measurement task ever calls the network stack — before, both went out
  through a synchronous `sendto()` from the task that formats the measurements. For the host nothing
  changes: `# STAT` is still a `#` line, now inside a diagnostic datagram.
- `frm/dgram` in `# NET` divides by `data_datagrams`, so a perfect link reads **5.00** (4.99 when
  every datagram counted). Cost of the change on the wire: one ~210 B datagram every 5 s, +0.2 %.
Verified on the bench 2026-09-15 (see conversation_log) with a raw-datagram recording of the three
boards: zero mixed datagrams. `test_pulsenest/udp_multiboard_test.py`: `FakeBoard` emits the burst in its
own datagram every 100 data datagrams; phase 1 checks `frames == 5 × data_datagrams` and
`datagrams == data_datagrams + bursts`.

**Constants** (§3): `UDP_BATCH_SIZE` = 5 (must match `main/pulsenest_main.cpp`), `UDP_LOST_TIMEOUT_S` = 2.0,
`UDP_NET_SUMMARY_S` = 10.0, `UDP_CFG_RETRY_S` = 3.0, `UDP_CFG_MAX_REQUESTS` = 3.

**Verification (2026-09-09).** Live, 16.A alone in `$M4`: 100.5 datagrams/s, 4.99 frames per
datagram, 1068 kbit/s, longest frame 265 bytes, 0 gaps, 0 bad checksums, 12 505 frames in 25 s
with nothing dropped and exactly one `$CFG` reaching the main thread. Live, **both boards at once**
(17.A and 16.A, the case F1 exists for): 2 boards registered, one ACTIVE one PRESENT, both
identified by MAC, the PRESENT one dropped in full, 0 gaps on either board, longest frame 264 / 265
bytes, and the source switch verified in both directions (§4.8 F2). Loopback,
`test_pulsenest/udp_multiboard_test.py` (simulated boards on 127.0.0.1/.2/.3, real `$M4` template, ports
15005/15006 so the bench does not interfere): 21 checks — A active, B present and identified by
query, B fully dropped, no cross-board gaps, A LOST without switching, A back from a new IP with
the same MAC followed, stale entry removed.

**Bench utility.** `tools/udp_fw_versions.py` reports, without the GUI, every board streaming to :5005 with its rate and the identity fields of its `$CFG` (board, MAC, serial, fw, lib, build, libsha, elfsha, idfver). Since v1.60 it is a hub subscriber and runs next to the lab.

#### F2 — Source selector (v1.45)

The sidebar gains a **SOURCE** combo under the UDP button, rebuilt at 1 Hz by
`_refresh_source_combo()` from `udp_boards_snapshot()` — only when its content or the active
source changed, so an open dropdown does not flicker.

| Item | Meaning |
|---|---|
| `SERIAL COMx` (gold) | the COM port selected above feeds the pipeline (`_active_transport = "serial"`); the UDP receiver keeps registering boards |
| `UDP <board> <MAC tail> <IP tail> · ACTIVE` (blue) | this board feeds the pipeline (`_esp32_ip`) |
| `UDP … · PRESENT` (grey) | seen on the port, ignored |
| `UDP … · LOST` (red) | silent for `UDP_LOST_TIMEOUT_S`; still selectable |

Rules added to §4.8:

5. **Switching is a user action.** Picking a board calls `_select_udp_source(ip, by_user=True)`:
   the active binding moves under `_udp_boards_lock`, lines of the previous board still queued are
   discarded (they would be parsed as the new one's), `request_chip_config(notify_lab_capture=False)`
   refreshes HW CONFIG 300 ms later, and the UDP button goes ON (or LOST if the chosen board is
   silent — the user may pick a LOST board and wait for it). Picking SERIAL calls
   `_select_serial_source()`: pipeline from the COM port, UDP button LISTEN; the active board's
   lines still reach the UDP COM console (the drain empties both queues and feeds the algorithms
   from the active transport only, as before v1.44). The algorithm buffers
   are **not** reset on a switch — the discontinuity is the same as a board reconnect and the
   pipeline already tolerates it; a capture in progress records the switch through the `$CFG`
   that follows.
6. **The choice is remembered by MAC** (`PPGMonitor/udp_preferred_mac`, §9). On a later start the
   first board to speak is still the provisional active one; when a board identifies itself with
   the preferred MAC and the user has not picked anything by hand in this session
   (`_udp_source_user_chosen`), the reader promotes it (`_udp_auto_promote()`, log "Preferred
   board … identified"), and the main thread refreshes HW CONFIG through `_sig_udp_source_changed`.
   This is the only automatic switch besides the DHCP follow (rule 4); a LOST board is never
   replaced by a *different* one. Without a stored preference, behaviour is exactly v1.44.
7. **LOST is visible.** The UDP button mirrors the active board: `UDP WiFi ● LOST` in red while it
   is silent, back to ON when data resumes (`_refresh_source_combo()` handles the ON ↔ LOST pair;
   OFF and LISTEN are set by the connect paths and by the SERIAL choice).

Verification: `test_pulsenest/udp_multiboard_test.py` phases 4–7 (pick B → B active and A' dropped,
preference stored; pick SERIAL → both dropped, button LISTEN; active silent → button LOST, no
promotion; fresh connection with B preferred → A' speaks first, B promoted on identification).

#### F3 — Simultaneous capture of several boards (v1.46)

`LabCaptureWriter` (module level) is one capture CSV: header, rows, notes and counters for one
board. It was extracted from `PPGMonitor._write_lab_capture_row` and the `_lab_capture_*`
attributes so that the single capture and the multi-board capture share the column indexing —
the part that silently produces a *well-formed row of garbage* when it is wrong — instead of
holding two copies of it. It owns no Qt object: the caller reads `count` / `target` and decides
what to display and when to stop.

| Member | Role |
|---|---|
| `open(pre_notes)` | opens the file (cp1252, line-buffered), writes the `#` pre-notes then the header |
| `format_row(raw_line, host_t_us)` | the pure part: raw frame → list of CSV values, or `None` if it is not an `$M1`–`$M4` frame |
| `write_row(...)` | writes one row; returns True on the row that reaches `target` |
| `close(post_notes)` | writes the `#` post-notes, closes, returns the row count |
| `header()`, `count`, `skipped`, `active`, `label` | as named; `skipped` counts lines handed in that were not data frames |

`PPGMonitor.is_lab_capturing` is a **read-only property** over `_lab_capture`, so there is no
second copy of the state to fall out of step.

**Fix that came with the extraction: a capture asked for N samples wrote N + 5.** The only brake
was the caller's auto-stop, deferred with `singleShot(0)`, so the drain wrote out the frames
already queued — measured at exactly 605 rows for a target of 600, on three runs of the version
before the refactor and three of the version after, i.e. it was not a regression but a defect the
differential test exposed. `write_row()` is now self-limiting: once `target` rows exist nothing
more is accepted, and the count is exact. This is also what makes the multi-board case possible,
where N writers cannot depend on one caller's stop timing.

**Routing.** A board being captured gets a bounded queue, `UdpBoard.capture_q`
(`UDP_CAPTURE_QUEUE_MAX` = 25 000 frames = 50 s at 500 Hz). The reader thread puts each data
frame into it together with the arrival time of its datagram, and never blocks: an overflow is
counted in `capture_overflow`, reported in the log at stop and shown in red in the window,
because it means the Qt thread stopped keeping up. `PPGMonitor._drain_multi_capture()`, called at
the head of every `_process_frames_tick()` before the algorithms, empties every queue and writes
the rows — so **all writers run on the main thread and none of them needs a lock**.

Consequences of routing through the reader rather than the pipeline:
- the **ACTIVE board is not special**: a board that is merely PRESENT is recorded identically, and
  a capture is unaffected by a source switch mid-run;
- the rows are the fields off the wire, with no algorithm replica involved and no decimation.

**Checksum.** The drain's inline validation only covers the active board's queue, so
`frame_xor_ok(line)` (module level) validates every frame on the multi-board path. A frame with a
wrong, malformed or missing `*XX` is counted per board and skipped, never written: a capture CSV
is the input of the regression set, so a missing row is better than an unvalidated one. The
rejected count is reported per board when the capture stops. Verified by a simulated board that
corrupts one frame in twenty: its CSV shows the corresponding holes in `FW_SmpCnt` and the other
board's shows none.

**`HOST_T_US`** (D6) is the first column of every multi-board CSV: the arrival time of the
datagram on this PC in microseconds, from `time.perf_counter()` — monotonic, arbitrary origin,
so it aligns boards **within one session** and means nothing across sessions. Resolution is the
datagram, not the sample: the five frames of a batch share one stamp, ~10 ms of granularity at
100 datagrams/s. Measured: 180 distinct stamps in 900 rows, exactly one per datagram.

**Frame mode.** Starting a capture sends the requested frame mode to **each** selected board
through `send_cmd_to_ip(ip, ...)`. The firmware boots in `$M4` since v1.47 (§4.9), so on a
freshly flashed bench this is a no-op; it stays because a board may have been moved to another
mode by any host during the session, or may still run a build older than v1.47 (which booted in
`$M3`) — and outside `$M4` the 13 analog columns of that board would be written as `-1`, a
well-formed CSV of missing data. `$MODE` is not acknowledged (§4.2), so the mode in force is
still only evidenced by field 0 of the frames themselves.

**Not in this phase.** The firmware still learns the PC's IP from `wifi_config.h` (D10 candidate);
motherBoard does not emit PulseNest frames yet (F4).

### 4.9 What the script does when a board restarts (v1.47)

**It reads. It writes nothing.** Decision of 2026-09-10: the frame mode and the HGAC enable are
properties of the board, so the host does not impose them.

On the `# incunest_afe4490 started` banner — which marks a restart *detected*, from any cause: the
RESET button, `$RESET`, an OTA flash, a power cycle, a crash or a brownout — the script sends only
two queries:

| | |
|---|---|
| `$CFG?` after 300 ms | hardware configuration, feeds HW CONFIG and the quick RF combos |
| `$LCFG?` after 400 ms | library parameters. **Unconditional since v1.47**, not just when LIB CONFIG is open: `hgac_enable` drives the header HGAC combo and whether the RF combos are editable, and it is no longer forced to a known value, so the only way to display the truth is to ask |

Two automatic writes were removed:

- **the frame-mode restore.** The board boots in `$M4` (§4.2), so there is nothing to restore.
- **`$SET,hgac_enable,1`.** The PulseNest firmware now enables HGAC itself at boot
  (`main.cpp start_incunest`). Note this is set in **PulseNest's** firmware and *not* by changing
  the library default: `hgac_enable = false` in `incunest_afe4490.h` is deliberate and shared with
  the IncuNest motherBoard, the clinical firmware, which is unaffected.

**The frame-mode watchdog is now bounded by a user action.** §6.5.1's re-send fires only while a
mode *the user asked for in this session* is unconfirmed on the wire, and stops as soon as field 0
agrees or the retry cap is reached. Before v1.47 it chased the value restored from the .ini for as
long as the disagreement lasted. That was a host write with no user action behind it, and with two
host instances wanting different modes it was an **unbounded** ping-pong, because the retry counter
resets whenever the wire matches — so the 5-retry cap never engaged.

Why it matters beyond tidiness: these were the only writes the script performed without a user
action, so removing them makes it read-only except on explicit user commands. That is the
precondition a second, strictly read-only instance needed (the shared-port proposal), and the HGAC
one could silently invalidate data — a restart under a capture deliberately run with HGAC off would
have had it switched back on, and `$CFG` does not carry `hgac_enable`.

**Still open:** a capture's notes are built from `$CFG` only, so the HGAC state is not recorded in
the CSV. While the script forced it on that was harmless; now that the board owns it, a capture
should record what it actually was.

---

### 4.10 Stream discontinuities: restart, power cycle, source change (v1.50)

The plots and every LAB window accumulate samples, time and filter state. That state is only
meaningful while the incoming stream is **continuous** with it. Three things break the
continuity — a board restart (RESET button, `$RESET`, an OTA flash, a power cycle, a crash), a
change of active source (another UDP board, or the serial port), and, for the LAB windows, a
counter that does not carry on from the last one seen.

**Before v1.50 nothing reacted.** The consequences were the "plots go crazy at the start" of
Alex's note (2026-09-15), and they were three different faults with one cause:

- the LAB/TEST windows (`SpO2Lab`, `SpO2Test`, `HR1Test`, `HR2Test`, `HR3Test`) take "new sample"
  to mean *counter above the last one seen* — after a restart (counter from 0) they **froze**
  until the new counter overtook the old one, minutes; after a switch to a board with a higher
  counter they **re-processed the whole 10 s buffer** with the other board's samples and counted
  it as a gap;
- **PI LAB** fixes its time origin on the first `Ts_us` it sees; after a restart the time went
  **negative** and the X axis jumped;
- the restart itself was **not detectable over UDP**: the `# incunest_afe4490 started` banner is
  printed before WiFi is up, so it never reaches the host; `# RESET_REASON` does, but was only
  logged; the per-board gap detector discards a counter going back as implausible; and a source
  change told nobody. `SIGNALS`/`SIGNALS2` did detect a counter going back and cleared
  themselves — then re-seeded from the monitor's buffers, which still held the splice.

**One event, one place, every consumer.** `PPGMonitor._on_stream_discontinuity(reason)`:

| Trigger | Where | Note |
|---|---|---|
| Data-frame counter goes back by more than `_STREAM_CNT_BACK_MIN` (5000 samples = 10 s) | drain tick, on every `$M*` line of the active source, **before decimation** | Needs no `#` line: covers a power cycle whose banner never reached UDP. UDP reordering moves a counter back by < 5 frames and does not qualify |
| `# incunest_afe4490 started` banner of the active source | drain tick | Serial, or UDP if WiFi was already up |
| `# RESET_REASON: …` of the active source | drain tick | Sent once by the firmware after WiFi reconnects |
| `_select_udp_source()` to a different board, `_on_udp_source_changed()` (DHCP follow, preferred-board promotion), `_select_serial_source()` from UDP | source selectors | |

Events closer than `_STREAM_DISC_SUPPRESS_S` (2 s) are one event: a restart is typically
announced by the counter, then the banner, then `RESET_REASON`.

What the event does, in order:

1. `_stream_last_cnt = None`, `_decim_counter = 0`.
2. **Refills the monitor's 34 rolling buffers in place** (`_init_stream_buffers()`, the same
   table `__init__` uses: `0`, `-1.0` or `"?"` per buffer). In place, because the LAB windows
   receive the deques as arguments and `SIGNALS2` reads them through `main_monitor`: the objects
   stay, the content restarts. The plots therefore show 10 s of "no data" and then the new stream
   — the splice is visible as a restart, not as a signal.
3. If a LAB CAPTURE is running, records `# event @row N: stream discontinuity: <reason>` — written
   with the post-notes, not inline, so the CSV body stays rows only and a reader of the regression
   set knows where the splice is (`LabCaptureWriter.add_event()`).
4. Calls `on_stream_discontinuity()` on every open window that implements it, each guarded so one
   failure cannot stop the others: `SpO2Lab`, `SpO2Test`, `HR1Test`, `HR2Test`, `HR3Test`
   (buffers cleared, calculator reset, `_last_sample_cnt = 0` — **0, not −1**, so the refilled
   monitor buffers, which carry counter 0, are not taken for 500 new samples; parameters and
   spinboxes untouched; windows in offline/CSV mode ignore the event), `PI LAB` (new time origin,
   estimators reset, buffers cleared — what GO LIVE does minus the buttons), `HR1 LAB` (new
   recording, as when resuming from PAUSE; a paused window keeps its frozen view), `HR3 LAB`
   (v1.112: front end, current window and history start over; a paused window keeps its frozen
   picture), `HR2 LAB`
   (v1.113: as HR3 LAB), `SIGNALS`/`SIGNALS2` (re-seed from scratch).
5. Logs `[STREAM] discontinuity: <reason> — plot and algorithm buffers restarted`.

What the event deliberately does **not** touch: user parameters (spinboxes, combos, presets),
`_frame_mode_live` (the wire is still the truth), the gap counters (`_gaps_B`, the `# NET` ones —
a restart is not a lost datagram), HW CONFIG / LIB CONFIG (their `$CFG?`/`$LCFG?` re-queries
already run on the banner, §4.9), and MULTI CAPTURE writers (they follow their own board, not the
active source; a per-board restart marker for them is an open item).

The signal itself is not "reset": after a restart the board's HGAC re-converges from its default
gain for a few seconds and SpO2 goes through its 18 s warm-up. That is the instrument settling and
it stays visible — the point of v1.50 is that the host no longer adds a splice on top of it.

Verified by `test_pulsenest/udp_multiboard_test.py` phase 9: the active simulated board restarts its counter
→ one event, reason names the counter, no old counter left in the buffers, logged; the user picks
the other board → a second event, reason names the source.

### 4.11 The hub: one owner of the data port, any number of read-only subscribers (v1.60)

**The problem it removes.** A UDP unicast datagram is delivered to exactly one socket, and every
board sends to the one IP compiled into `wifi_config.h`. So only one program on the bench PC could
ever read the stream: every bench tool (`udp_fw_versions.py`, `tia_linearity_sweep.py`,
`udp_cmd_latency.py`) had to be run with the lab closed, a second lab instance was impossible
(measured 2026-09-10: with `SO_REUSEADDR` both binds succeed and one socket receives nothing, in
silence), and nothing could be watched from another PC. Alex's request (2026-09-16): let other
processes and scripts read what the boards send, most of them without the right to send commands.

**The design.** `pulsenest_hub.py` (`tools/pulsenest_hub.py` since 2026-10-13; `AUX_PREFIXES` moved to `pulsenest/net.py` the same day so the fleet tools do not import the hub program) is the one program that binds `UDP_DATA_PORT`. It re-sends
every datagram, byte for byte, to whoever subscribed, with one line in front naming the board it
came from. Nothing on the air changes: the boards keep sending one stream to one IP; the copies
travel over loopback or over the wired/LAN side of the PC, which is free. Two things follow from
the bench topology — boards on the Windows Mobile Hotspot (8 clients maximum, a NAT'd
`192.168.137.0/24`), the bench PC also on the lab LAN: the hub sits exactly on the frontier between
the two networks, which is the only place from which a second PC can be served without spending
hotspot air; and multicast/broadcast were ruled out because on WiFi they go at the basic rate with
no retransmission (each board would climb from 2–4 % to ~18 % of the channel, measured 2026-09-10).

**What the hub deliberately is not.** No GUI, no third-party dependency (stdlib only), one thread,
one `select()` loop. It does **not** interpret frames: it looks at the first byte, prepends the
origin, forwards. Nothing in it converts a number, so a malformed frame cannot raise. The one
exception is a **configuration cache**: the last `$CFG`/`$TCFG`/`$LCFG` line of each board, kept
as text by prefix match, so that a late subscriber learns the identities without a byte on the
air. It is meant to be the most boring process on the machine — the lab has known spontaneous
closures (pyqtgraph painting, §project memory), and a process that paints nothing cannot die of
that.

**Two planes on one socket, told apart by the first byte.** `$`/`#`… is the board plane,
untouched. `@` is the hub plane: one message per datagram, ASCII, first line = verb + arguments,
the rest of the datagram = payload.

| subscriber → hub | hub → subscriber |
|---|---|
| `@SUB <name>` | `@OK SUB`, then the cache replay (below) |
| `@CTRL <name>` | `@OK CTRL` · `@REFUSED CTRL <holder> <since>` · `@REFUSED CTRL remote-control-disabled` |
| `@PING` (every 2 s) | `@PONG boards=<n> subs=<n> ctrl=<name\|-> up=<s>` · `@REFUSED PING not-subscribed` |
| `@TO <ip>\r\n<payload>` | payload → `<ip>:UDP_CMD_PORT` (controller only) · `@REFUSED TO not-controller` |
| `@STATUS` | `@STATUS` + one line per board and per subscriber |
| `@RELEASE` · `@UNSUB` | `@OK RELEASE` · (nothing) |
| `@STOP` (v1.67) | `@OK STOP` · `@REFUSED STOP local-only` |
| | **`@FROM <ip>\r\n<original datagram, verbatim>`** — the data plane |

The subscriber is known by the source address of its own messages and the hub answers **there**,
from its single socket: no well-known port on the subscriber side, and a remote PC's firewall
sees plain UDP replies to its own outbound traffic (the periodic `@PING` keeps that state alive).
Datagram boundaries are preserved — what the board sent as one datagram, the subscriber gets as one
datagram plus the `@FROM` line — which is what the lab's batching invariant (§4.8, five lines per
datagram) depends on. The controller addresses one board per command; with several boards there
is no other honest way.

**Rules.**
1. **One controller at a time.** `@TO` is forwarded for the controller alone; everyone else is
   read-only *by construction*, not by convention. Control is granted to whoever asks when nobody
   holds it or the holder has expired, and refused otherwise with the holder's name and time — no
   silent fights. It is granted **only to a local address** unless the hub runs with
   `--allow-remote-control`: writing to a medical device from another machine must be a deliberate
   choice, never the default. This also settles the blocker of the old two-instances idea (§6.5.1):
   the lab's automatic writes (`$MODE` watchdog, HGAC state) come from one controller only.
2. **The hub sends exactly one thing to a board**: a single `$CFG?` when it first sees a board IP,
   and once more each time that board returns after `BOARD_LOST_S` (2 s) of silence — a board
   that went away may have rebooted into a new build, and an OTA is routine on this bench. Nothing
   else, ever.
3. **Cache replay, live boards only.** On `@SUB`/`@CTRL` the subscriber receives the cached lines
   of every board seen within the last 2 s, wrapped exactly like live traffic, so its normal parser
   learns the identities with no special case. A LOST board is left out on purpose: handing a
   newcomer the identity of a board that is not there would let it pick a dead board as its
   source. When that board speaks again its cache is replayed to everyone, and rule 2 refreshes it.
4. **Liveness is ping/pong, never the data.** A subscriber declares the hub dead after three
   unanswered pings (6 s). Boards falling silent is a bench event; the hub dying is a host event;
   using the data stream as a sign of life would confuse the two.
5. **A silent subscriber is forgotten after 10 s** (and loses the control if it held it). A slow
   subscriber cannot stall the hub: UDP `sendto()` never blocks, and the ICMP port-unreachable
   that Windows raises on the socket when a subscriber is gone is caught and ignored.
6. **No `SO_REUSEADDR`.** A second hub on the port must fail its bind loudly; two hubs "coexisting"
   with one of them receiving nothing is exactly the failure measured on 2026-09-10.

**`pulsenest/hub_client.py`** is the shared client every host-side program uses: `HubClient(name,
control=False)` → `connect()`, `recv(timeout)` → `(board_ip, datagram)` or `None`,
`send_to_board(ip, data)` (controller only), `request_status()`, `close()`. Pings, pongs and
reconnection happen inside `recv()`; `recv()` belongs to one thread, `send_to_board()` may be
called from any. **Auto-start:** when the hub address is loopback and nothing answers, the client
launches `pulsenest_hub.py` **detached, with `python.exe`** — not `pythonw.exe` — so the usual
`taskkill /F /IM pythonw.exe` that restarts the lab leaves the hub alive, and the hub outlives
whoever started it. Never for a remote hub address (a hub on the wrong PC would be useless, the
boards send to the bench PC). If two programs race, the second hub fails its bind and exits; both
talk to the one that won. The hub logs to `pulsenest_hub.log` (rotating, gitignored).

**What changed in the lab (v1.60).** `_udp_reader` no longer binds the data port: it takes
`(board_ip, datagram)` from a `HubClient(script_name(__file__), control=True)` and everything downstream
— `UdpBoard`, gap detection, the active-board rules of §4.8, multi-board capture — is unchanged.
Every UDP command (`send_cmd`, `send_cmd_to_ip`, the reader's own `$CFG?` to unidentified boards)
goes through `_hub_send()`, which forwards only while the lab holds the control and otherwise logs
once per refusal streak; `_is_cmd_ready()` is true over UDP only while the lab is the controller,
so the UI's "no command channel" messages tell the truth. One fix the hub forced into the open: an
unsolicited `$CFG` used to be pasted into the Lab Capture pre-notes, because the notify flag
defaulted to on and was reset to on after every frame. It now defaults to off and is opted in per
request (`request_chip_config(notify_lab_capture=True)`: the capture state machine and the manual
buttons). Otherwise every connect would have pasted the cache replay into the notes.

**Tools.** `tools/udp_fw_versions.py` is a read-only subscriber: identities from the cache replay,
rates from the stream, nothing sent — it runs next to the lab now. `tools/udp_cmd_latency.py` and
`experiments/tia_linearity_sweep.py` send commands, so they claim the control and stop with a message naming
the holder if the lab has it (close the lab; the hub may stay up). `tools/fleet_monitor.py` is the
first purpose-built subscriber: one console line per board — identity, build, dgram/s, frame mode,
gaps, probe state, RSQI, DiagCode, SpO2, HR1, RF, `$ERR` count, last seen — plus the hub's `@STATUS`;
it cannot touch a board, and runs on the bench PC or on another one with `--hub <bench-pc-ip>`.
**Auxiliary sources (2026-09-20).** A source whose first datagram starts with a prefix in `pulsenest_hub.AUX_PREFIXES` — today `$VN1`, VideoNest's on-device OCR of the commercial monitor — is not a board: the hub forwards it like any other source but never asks it `$CFG?` (it has no configuration and does not listen on the command port), counts it apart in `@PONG` and shows it as `aux <kind>` in `@STATUS`; both fleet tools read the same table. Without this a phone appeared as a board with empty columns and took three `$CFG?` queries it could not answer. `fleet_ppg_viewer.py` gives it no band — a phone has no waveform. `fleet_monitor.py` gives it no row in the board table but a **`SOURCES (non-board)` block of its own** below it: kind, IP, rate, the SpO2 and confidence it is reading off the commercial monitor, its sequence number, its **`ID`** (the label the phone declares in the trailing field of `$VN1`, `-` when a frame carries none) and how long since it spoke; and it reaches the red alert line when it goes quiet. Excluding it from the board table was right (no MAC, no firmware, no RF: a row of dashes); excluding it from the screen was not — this tool answers *is everything alive?*, and a phone is the source most likely to stop. `source` is the word the rest of the project already uses: `pulsenest_recorder.py`'s `Source` class, `session.json`'s `sources` list.

`tools/pulsenest_recorder.py` (2026-09-20) is the hospital recorder: a read-only subscriber with
no Qt at all that appends every datagram, byte for byte and stamped with both host clocks, to one
`.pnraw` stream per board, named by MAC; its own specification is `pulsenest_recorder_spec.md`.
Every numeric cell goes through `fit()`, which **guarantees** the column width (v1.68): a value
too long drops decimals rather than shifting every column to its right, and one that still does
not fit shows `#####` rather than a truncated digit string, which would be a different number.

**`tools/pulsenest_session.py` (2026-10-14)** is the campaign launcher — the cots (one `.toml` each),
the boards on the air with their firmware, the phones heard, disk and clock, and a START per cot that
runs the runbook's own recorder command line as a detached process. Specified in
`pulsenest_recorder_spec.md` §14. The lab has a **SESSION** button in the sidebar that starts it as a
process of its own and nothing more: the lab is the controller and has crashed in pyqtgraph, so nothing
a session depends on is embedded here.

**`tools/fleet_ppg_viewer.py` (v1.69, statistics panel v1.71, numbers panel v1.72)** is the second purpose-built
subscriber and the first with
a GUI: one live `PPG_DISP` band per board, stacked, for the question the numbers answer slowly —
*has a probe moved?* Read-only like the monitor, and deliberately narrow: no capture, no commands,
no algorithms, no configuration. One Y axis per band (amplitudes differ by orders of magnitude
between boards, a shared axis would flatten all but the largest); a common X in **seconds-ago from
the arrival time at this PC**, the only clock comparable across boards, so a board that stops
leaves a growing gap at the right edge; decimated 1-in-10 to ~50 Hz; identity by MAC so a new DHCP
lease keeps its band; title and colour by `ProbeState` (green `APPLIED`, red otherwise, `LOST`
after 2 s). Single-threaded — a 20 ms drain timer and a 100 ms redraw — because all it does per
datagram is decimate and append, so there are no locks and no cross-thread Qt calls.

**It is also the controlled experiment `project_signals2_crash_investigation_task` has been
waiting for since 2026-09-10.** The lab sets `useOpenGL=True`, the one untested suspect in its 28
paint segfaults; this viewer starts with OpenGL **off**, takes `--opengl` to turn it on for
comparison, and writes its own `fleet_ppg_viewer_faulthandler.log`. Being a separate process off
the hub, it can crash as often as it likes without costing a capture — which is exactly what makes
it usable as the test vehicle.

**The bedside numbers beside each band (v1.72).** SpO2 in cyan and the rate in green, each
as **a small unit line over large digits** — `% SpO2` and `bpm HR3`, the unit carrying the
identity so that no third line is needed (with a separate label as well the panel ran out of
vertical room and pushed the rows out of line). The unit sits **above** its digits, where it
reads as their heading. A small red **heart** (U+2665 at 18 pt, not the U+2764 that Windows
paints as a colour emoji and would ignore the CSS) sits to the left of the rate, as on the
machines this borrows from, riding at the **top** of the digits rather than on their
baseline. That lift is why the rate line is a one-row **table** and not a span: Qt accepts
`vertical-align:top` into the character format — it really does become
`QTextCharFormat::AlignTop` — and then paints the glyph on the baseline anyway, which the
document cannot tell you and only a pixel measurement can. A table **cell's** `valign` it does
honour. The table is floated with `align='right'` because `text-align` cannot move a table;
the alternative, a full-width spacer cell, narrows the digit cell until the rate wraps at three
digits. Measured on the real font backend: heart 13 px above the top of the digits, panel height
368 px at two digits, at three and at `--`, right edge on the same column as the SpO2 block.
It follows the same colour code as the digits — bright when the
SQI clears 0.9, dimmed below it, grey when the reading is `--` — so it never beats beside a
number that is not there. Both lines are `<nobr>` and the heart's separating space lives inside
its own `<span>`: outside it the space renders at 44 pt, which is wider than `panel_width()`
measures and makes the rate wrap at three digits, adding a line and breaking the alignment of
every row. **The height of this panel must not depend on the value it is showing**, and the test
holds it to that at two digits, at three and at `--`.

**A statistics panel on the right of each band (v1.71)** — the same table SIGNAL STATS shows in
the lab, down to its font family: per signal, **mean, SD, min and max** over the last second,
always the four, with no mode to choose. Its colours start from SIGNAL STATS's and were then
tuned on the bench (all four in one block of constants): the body text a step dimmer so a wall
of 24 rows does not compete with the two large numbers beside it, alternate rows lifted off pure
black so the eye can follow one across four columns, and the header bold on a brighter ground so
it reads as a heading and not as the first row of data. The background is set on every **cell**,
not on the row: Qt's rich text paints a row background only where a cell asks for one, so a
stripe set on the `<tr>` alone comes out dotted. 26 signals of the `$M4` frame are always in the
panel, **in struct `AFE4490Data` order and then `AFE4490AnalogState`** (v1.94, the same order as
SIGNAL STATS: raw codes, ambient-subtracted, PPG, SpO2, SpO2 SQI, R, `r reg corr` = field 36,
`SpO2 hold` = field 37 (v1.102), PI, HR1–HR3 with their SQIs, RSQI, then `V_TIA`, `I_PD`, OT); `nan` samples of field 36 are not
counted. Until v1.93 the order was "how often a row answers the question in front of you", raw
codes last so a short band lost them first; now a short band shows the raw codes and **scrolls**
to the rest. The panel is as tall as its band.
**Boxed cells (v1.95).** A left click on any cell of a panel draws a yellow box around it
(`STATS_HILITE` #FFD700, SIGNAL STATS's gold) and a second click removes it; per board, header and
label column included. The set lives on the board's `BoardTrace.highlighted` as (row label, column),
so it survives the 1 s rewrite of the HTML and `merge_by_mac`. **Saved per board MAC** in
`tools/fleet_ppg_viewer.ini` (group `stats_highlighted`, key = MAC without colons, value
`<label>=<col>;…`) at every click, like SIGNAL STATS in the lab; restored on the next run when the
board's `$CFG` names its MAC (a box made before that is kept and merged); labels that no longer
exist are dropped. The click is an event
filter on the panel's viewport (it stays `NoTextInteraction`); `fleet_widgets.stats_cell_at()` asks
the document which table cell is under the point. Every cell carries a 2 px border in its own
background colour with `cellpadding` 0 instead of 2: measured, the same document size and the same
pixels as before with nothing boxed, and a box changes only its 2 px ring. The recorder GUI renders
the same HTML, so it is pixel-identical there and has no click.

It is a read-only `QTextEdit` in a `QGraphicsProxyWidget`, not a drawn label, for three reasons
that were each learned on the bench. A widget brings a real scrollbar, which is how the rows
that do not fit stay reachable instead of being dropped with a notice. It clips itself, so no
part of it can be painted outside the window. And with its minimum *and preferred* heights at
zero, its content has no say in how tall the band is — when it did, the bands stopped being
equal (measured: 497/497/445 px for three identical boards, because the layout satisfies
preferred heights in order and the last row takes what is left; at zero, 480/480/480). Every
band row also carries the same stretch factor.

The panel is an HTML **table**, never padded text, and that follows from the font: SIGNAL STATS
asks for `monospace`, which Qt resolves here to a **proportional** face (MS Shell Dlg 2). In the
lab that is invisible because a `QTableWidget` aligns by cells; a panel that aligned by spaces
would have come apart. Column widths are measured once from the real font metrics of the widest
cell any row can print (a signed 24-bit ADC code), and every value goes through the monitor's
`fit()` so it cannot exceed that.

Three more properties are deliberate:

- **The averaging window is 1 s and is NOT the redraw period.** The panel repaints ten times a
  second; a mean over 100 ms is 50 samples and reads as noise. How often a statistic is *judged*
  and how often it is *shown* are different questions, and tying them together is exactly what
  makes SIGNAL STATS, the fleet monitor and this viewer disagree about the same board (the big
  numbers' SQI dimming still reads a single sample — open, 2026-09-19).
- **Every sample counts, before the decimation gate.** The curve is decimated 1-in-10 for the
  eye; the statistics describe the 500 Hz signal, not the 50 Hz picture of it. SD is the
  population one (÷n), as SIGNAL STATS computes it, by Welford rather than sum-of-squares —
  the raw ADC rows run to ~2·10⁶ and squaring them spends the precision where the SD is small.
- **Nothing may claim room the window does not have.** The panel columns are fixed width, and a
  `QGraphicsGridLayout` that cannot meet its minimum does not shrink — it overflows past the edge
  of the view, where what does not fit is simply not drawn. That is how the first version of this
  panel reached the bench: the table was off the right edge and all three bands read as *empty*
  (a `QScrollArea` around it only moved the table behind a horizontal bar, which is the same
  invisibility with a handle). Three things make the state unreachable rather than detectable:
  the **window** carries a minimum width of panels + 300 px; every item in a band row carries an
  explicit minimum, so the grid's minimum is one the window is known to satisfy; and the panel
  widget carries the very `QFont` its column widths were measured with — naming a family in CSS
  let Qt resolve a different one and render wider than measured, which was the root cause.
- **The table is rewritten once a second, not ten times.** The redraw runs at 100 ms, but the
  statistics only change when the averaging window closes, and rewriting the document at the
  redraw rate would cost ten times the work for the same table *and* fight the reader's
  scrollbar. The scroll position is preserved across the rewrite.

`fit()` is imported, not copied, so the rule that was argued out in the monitor cannot drift
here (since 2026-10-13 it lives in `pulsenest/fleet_trace.py`, with `BoardTrace`, the statistics
rows and the panel constants; the Qt-measured widgets in `pulsenest/fleet_widgets.py`; both the
viewer and the recorder GUI import from there, so neither imports the other program). On the bench display (≈190 dpi effective) the panel is 523 px wide at 8 pt, leaving
a 1200 px window about 370 px of waveform with three boards — widen the window and the waveform
takes everything that is added.

**Reordering the bands (2026-12-02).** Two buttons, up and down, in a fourth column (26 px) at the right
end of each band swap it with its neighbour; the whole row moves (waveform, numbers, statistics,
buttons). `Viewer.move_band()` rewrites the saved order and `_apply_order()` hands the same layout rows
out in the new order, so no row is ever occupied twice. **Saved by MAC** in `tools/fleet_ppg_viewer.ini`
(key `band_order`, MACs without colons joined by `;`) at every move; a board not in the saved order goes
below those that are, by first appearance; a board that is off keeps its place in the file. A move needs
both boards to have named their MAC. The SECONDS ON SCREEN selector gains 600 s.

**Any number of bands fits (2026-12-02).** With six boards the sixth band was left below the edge: the
numbers panel (a `LabelItem`) will not be shorter than its text, 188 px at full size, so five rows took
that and the last its 60 px minimum. `BoardTrace.numbers_html(now, scale)` now scales every font of the
panel, and `Viewer._numbers_scale()` lowers the scale until the panel, measured with the label's own
font and width, fits the height one band has (window height over the number of boards); cached per
band height. The plot and the numbers label have a preferred height of 0, like the statistics panel,
so the rows share the window by their equal stretch.

**PI on the right axis (2026-12-02).** Each band also draws the PI the board publishes (`$M4` field 13,
%), in orange, against a Y axis of its own on the right. `BoardTrace.pi` holds it beside `y`, one value
per kept sample; a frame without it or with a negative value is a NaN, drawn as a gap. In the viewer it
is a second `ViewBox` (pyqtgraph's MultiplePlotAxes pattern) with X linked to the plot, kept over the
plot's view by `sigResized` and placed below the layout (z −10), so the wheel and drag on the plot area
act on the waveform's view (and on X for both) and the wheel and drag on the right axis act on the PI
alone. Both Y axes auto-range until the user zooms.

**R on a second right axis (2026-12-03, Alex).** Each band also draws the R the board publishes (`$M4`
field 12), in green (`R_COLOUR`), against a Y axis of its own to the right of the PI's. `BoardTrace.r`
holds it beside `y`; a frame without it, or R = 0 (no R yet), is a NaN, drawn as a gap. A third `ViewBox`,
built like the PI's; a `PlotItem` has one right axis only, so R's is an `AxisItem` of its own in column 3
of the plot's inner grid. Two axes and not one because PI (0.2 to 10 %) and R (0.4 to 1.2) do not share a
scale. The wheel and drag on the green axis act on R alone; it auto-ranges until the user zooms.

**The WAVEFORM selector: PPG_DISP, or OT IR + OT RED (2026-12-03, Alex).** A combo box in the toolbar,
one choice for every band, saved as `waveform=ppg|ot` (`Viewer.view`, `set_view()`). `ppg` is the view the
window always had. `ot` draws the optical transmission of each LED as the board publishes it (`$M4` fields
31 and 32, `OT_LED1` infrared and `OT_LED2` red), in ppm: `BoardTrace.ot_ir` and `ot_red` hold them beside
`y`, already in ppm, NaN where the frame is short of them. **Both on the plot's own left axis and one
scale** (Alex, the same day; a first version gave the red a left axis of its own): infrared on the plot's
curve, red on a second curve in the same view (`Viewer.ot_curves`), hidden and emptied in the `ppg` view.
The axis label is the legend, each name in its curve's colour. One axis so that the two levels and the two
pulses read in the same ppm. Why a selector and not a replacement: PPG_DISP has the level filtered out, and
the level (how much light crosses the finger) is what moves when a hand is raised, cooled or pressed; but on
the raw OT the pulse is a ripple of PI % on its level and the axis has to hold both levels. Measured on the
six fingers of 2026-12-03 (session of 13:33): OT IR 50 to 81 ppm, OT RED 28 to 64 ppm (0.5 to 1.1 of the
infrared's), which leaves the infrared pulse 2 to 10 % of the band's height on the automatic scale. And
after a step of level the scale opens to hold the step until it scrolls off. PI and R are drawn in both views.

**A manual zoom is remembered (2026-12-02; one range per view since 2026-12-03).** Per board, by MAC, in `fleet_ppg_viewer.ini`, group `zoom`:
`<MAC>=x=lo:hi;y=lo:hi;pi=lo:hi;r=lo:hi;ot=lo:hi`, with only the parts that are manual (`x` the band's seconds, `y`
PPG_DISP's axis, `pi` the PI's axis, `r` R's axis, `ot` the OT view's axis, in ppm). The
waveform's axis is one and holds PPG_DISP or the two OT depending on the view: its range in the view that is not
on screen is kept aside (`Viewer._other_y`) and put back when the view changes. Y is manual when its auto-range is off; X never auto-ranges in this
window, so it is manual when it differs from the selector's (−window, 0). Saved 500 ms after the last
wheel step or drag (`sigRangeChangedManually`) and again on close (a range typed in pyqtgraph's context
menu emits no signal). Restored once per band when the board's `$CFG` names its MAC; an axis already
zoomed in that band keeps what it has. An axis on automatic is not in the file. The band's `A` button
puts the ranges on screen back on automatic (X to the selector's seconds) and removes them from the
board's entry; the range of the view that is not on screen stays.
Choosing another SECONDS ON SCREEN resets every band's X and keeps a manual Y.

Verified by `test_pulsenest/fleet_ppg_viewer_test.py` (133 offline checks since 2026-12-03, 114 since 2026-12-02, 76 since v1.94, no hub and no board: the field it
reads, decimation, trimming by time rather than by point count, state colouring, LOST, one band
per MAC across a lease change, malformed lines never raising, the bedside numbers, the statistics
arithmetic and its window, the four columns and that no cell can outgrow the width it was
measured for, the table markup and its colours, that every row is in the panel whatever the
band's height, that the bands stay equal, that no panel ends outside the window at any size, and
the real window built offscreen with a band and a fed curve per board).

**Stopping it by hand: `python tools/pulsenest_hub.py --stop` (v1.67).** The running hub is detached
and has no window, so there is no Ctrl+C and no console to close, and `taskkill /IM python.exe`
would take the monitor and every other tool with it — the only alternative was hunting its PID by
command line, which is the kind of incantation nobody remembers. `--stop` sends `@STOP` over the
data port and the hub exits through its normal shutdown (the log shows `stop requested by …` then
`hub stopped`, not a kill). **Local addresses only**, and deliberately not opened up by
`--allow-remote-control`: that flag is about commanding boards, and whoever administers the bench
PC already has a shell on it. Whatever is still subscribed starts a new hub within seconds, as it
does after any hub death — measured 2026-09-18: 7 s from the stop to a new hub with both the lab
and the monitor back on it.

The reporting distinguishes three outcomes, which the first version did not: stopped, nothing
answered, and *something answered and said no*. That third case appeared immediately — a hub
started before this flag existed replies `@REFUSED @STOP unknown-verb`, and reporting that as
"no hub answered" would deny what the user can plainly see running, so the message now quotes
the reply and, for that specific case, prints the one-off PID command to get past it.

**The auto-started hub shuts itself down after 5 minutes with nobody subscribed (v1.65).**
Found by Alex: the hub `launch_hub()` starts has no CLI flags of its own, so it always ran with
whatever `pulsenest_hub.py`'s own `--idle-exit-min` default was -- and that default was `0`
(never exit). One instance ran **34+ hours** after every subscriber that had ever used it was
gone. `DEFAULT_IDLE_EXIT_MIN = 5.0` is now that default; `Hub.__init__`'s own default stays `0`
so a test building a `Hub()` directly (`test_pulsenest/hub_test.py`, `test_pulsenest/udp_multiboard_test.py`) is
unaffected -- only the CLI entry point changed, and the auto-started hub goes through the CLI.
`--idle-exit-min 0` still disables it, for a bench session meant to run for hours with gaps
between captures. The "listening on" log line now states the setting
(`idle exit after 300s` / `idle exit disabled`) so `pulsenest_hub.log` says which policy is in
force without having to read the source. Verified: `test_pulsenest/hub_test.py` starts a `Hub` with
`idle_exit_s=0.3` and nobody ever subscribing, and checks `serve_forever()` returns within 3 s.

**Every subscriber registers with its own running file (v1.64), not a hand-typed short name.**
Every real `HubClient(...)` call passes `pulsenest_net.script_name(__file__)` as its `name` — the
same helper behind every window title and console banner (§ "every running program names its own
file") — so the hub's `@STATUS` and `fleet_monitor.py`'s rendering of it say "pulsenest_lab.py",
"fleet_monitor.py", "udp_fw_versions.py", never a shortened guess. The hub's own line in
`@STATUS` gained a matching `file=pulsenest_hub.py` field, and `fleet_monitor.py` no longer
passes the raw `hub .../sub ...` lines through: each is relabelled with an explicit `hub` /
`subscriber` column so the role is never inferred from being first in the list or from a
one-word prefix — a distinction Alex found himself unable to make from the old rendering.

**Verification.** `test_pulsenest/hub_test.py` (in-process hub on a spare port, two fake boards, a
controller and a reader): 27 checks — origin tagging, boundaries, cache replay, one `$CFG?` per
board, single controller, read-only enforcement both client- and hub-side, ping/pong, expiry
releasing the control, `@STATUS`, hub death detected and reconnection to a new hub, duplicate bind
refused. `test_pulsenest/udp_multiboard_test.py` runs unchanged with the hub between the fake boards and
the lab: 93/93.

**What this decides about the ports (the first half of the request).** `5005` is the port the
HOST listens on, `5006` the port each BOARD listens on — the listening port of each end of one
link, not two ports on one machine. Using one number at both ends was shown viable (a wildcard
bind and a specific-address bind coexist on the same port on Windows 11, most specific wins), but
with the hub the air protocol does not change, so the unification buys one constant and costs a
reflash plus a transition in which an old board silently stops taking commands. Not done. It only
becomes worth it together with a firmware change that answers to the sender's address instead of
the compiled table (§`pulsenest_main.cpp:1286`, `recvfrom(…, NULL, NULL)`), which is a separate
decision.

## 5. Algorithm classes

All classes are Python replicas of the firmware algorithms for independent verification.
They use the same constants as the firmware (matching `incunest_afe4490.cpp`).

### 5.1 SpO2LocalCalc

Replicates `INCUNEST_AFE4490::_spo2_update()`.

**Constants:**

| Name | Value | Description |
|------|-------|-------------|
| `_DC_IIR_TAU_S` | 2.0 s | DC IIR time constant — mirrors `spo2_ema_mean_tau_s` |
| `_AC_EMA_TAU_S` | 6.0 s | AC² EMA time constant — mirrors `spo2_ema_var_tau_s`; ≥ 6 s is mandated by ISO 80601-2-61:2026 Annex JJ.2 d) |
| `_SPO2_MIN_DC` | 1000 | Minimum DC level to report SpO2. **No firmware counterpart** — the firmware dropped its own DC gate when probe presence moved to RSQM (lib v0.42); kept as a divide-by-small guard for offline replay of older captures |
| `_WARMUP_S` | 18.0 s | Warmup before reporting — mirrors `spo2_warmup_s` (= 3 × τ_var) |
| `SPO2_A` | 114.9208 | Calibration coefficient (SpO2 = A − B·R) |
| `SPO2_B` | 30.5547 | Calibration coefficient |
| `_SPO2_MIN` | 70.0 % | Valid SpO2 range lower bound |
| `_SPO2_MAX` | 100.0 % | Valid SpO2 range upper bound |

**Algorithm:** seed on first sample → IIR DC filter → AC extraction → EMA of AC² → R = (RMS_AC_red/DC_red) / (RMS_AC_ir/DC_ir) → SpO2 = A − B·R.

**Seeding (required for comparability):** the first sample sets `dc = x` and `ac2 = 0` and
returns `None`, mirroring `EmaChannel::update()` since lib v0.55. Ramping the DC up from zero
would leave `d = x − mean ≈ x` for the first ~3τ, inflating the AC² estimate — and therefore PI
and R — precisely during warmup. SPO2LAB exists to compare `R_loc` against `R_fw`, so an
algorithmic difference here reads as a firmware discrepancy that is not there.

**Note:** these constants are a mirror of the `defaults` namespace in `incunest_afe4490.cpp`.
Any drift produces a fake firmware-vs-local discrepancy in SPO2LAB, so they must be re-checked
whenever the library changes its SpO2 defaults.

`update(ir, red, fs)` returns a dict with `dc_ir`, `dc_red`, `rms_ac_ir`, `rms_ac_red`, `R`, `spo2`, `spo2_valid`, or `None` during warmup/invalid.

### 5.2 SpO2TestCalc

**Re-verified 2026-10-21 (lab v1.97) against the library the boards run** (runner v0.28 / lib v0.109,
`--input ot`, same OT and ProbeState into both): SUBJ11 115518 (82 k samples) and SUBJ01 000040
(272 k): R to 1e-5, r to 5e-5, SpO2 to 5e-3, SQI exact, validity identical in 100 % of samples; PI
to 5e-3 except 176 samples (0.35 s) around an HGAC RF step with PI shooting to 100 %, where the
library's float32 against the mirror's float64 shows 0.05–0.3 % relative. Parameters compared:
windows 6 s, DC τ 2 s, r ≥ 0.8, PI ≤ 20 %, clamp +10 (v0.107), curve 123.98 − 39.13·R. Everything
the library changed since the v1.88 verification (lib v0.103) is covered: v0.107's margin
(77 800 SUBJ01 samples in the 100–110 zone read 100 on both sides) and v0.108's rename.

**v1.86 — the mirror of lib v0.102: R-METHOD-2 and PI over sliding windows.** An independent
Python reimplementation of the firmware's `_spo2_update()` and `_pi_update_sample()`
(incunest_afe4490 §5.1), used by SpO2TestWindow (§7.7). `update(ot_ir, ot_red, probe_state, fs)`
takes `OT_LED1`/`OT_LED2` [A/A] (gain-invariant optical transmittance, `$M4` only), RSQM's
`ProbeState` ordinal and the AFE rate, and returns one dict (the same object every call) with
`dc_ir`, `dc_red`, `R`, `r`, `pi`, `spo2`, `sqi`, `valid`, `filling`. `NaN` means "no value"
throughout and `sqi` is 0 then — the firmware's output contract.

Chain, per applied sample, everything at the AFE rate:

- **DC**: `EmaChannel` mean per channel, τ = `dc_ema_tau_s` (2 s), seeded on the first sample.
- **R (R-METHOD-2)**: x = BP(ot_ir)/DC_ir, y = BP(ot_red)/DC_red with the library's one-biquad
  band-pass 0.5–5 Hz (`_Biquad`, the port of `BiquadFilter::init_bp`, precharged). On the first
  differences dx, dy the products dx·dy, dx², dy² are summed over each 100 ms block
  (`alg_window_block_s`, lib v0.103) and the block sums over a sliding window of `spo2_window_s` seconds — circular buffers
  with fixed-cost running totals (add the block that enters, subtract the one that leaves), rebuilt at every wrap. R = Σdx·dy / Σdx², r = Σdx·dy / √(Σdx²·Σdy²).
- **PI**: its own band-pass 0.5–15 Hz; AC² and the raw OT (DC) summed at the full rate over each
  100 ms block, the block sums over a sliding window of `pi_window_s` seconds (7 s since lib
  v0.120). **PI-METHOD-2 (lib v0.120, lab v1.111):** AC²_med = the median of the mean AC² of the
  window's overlapping 1 s sub-windows (`PI_SUB_BLOCKS` = 10 blocks, one sub-window per block, 61
  in 7 s), read off the block buffer in chronological order with a running sum, as
  `_pi_update_sample()` does; PI = 2√2·√(AC²_med) / (ΣDC/N) × 100 with N the samples in the
  window, peak-to-peak units. The whole-window number of PI-METHOD-1, PI_box = 2√2·√(ΣAC²/N) /
  (ΣDC/N) × 100, is kept (`_pi_box`) for the 20 % bound only. Run **before** SpO2 on every sample, as `_process_sample()` does, because
  SpO2's SQI reads the PI of the same sample.
- **SpO2**: a − b·R, published when r ≥ `r_method2_reg_corr_min`, PI_box is known and ≤ 20 % and
  70 ≤ SpO2 ≤ 110 (clamped to 100; `SPO2_CLAMP_MARGIN` 10, lib v0.107 — 3 until v0.106); SQI = clamp((PI − 0.5)/(2.0 − 0.5), 0, 1). Otherwise `NaN`,
  SQI 0 — R and r stay reported so the reason is visible.

Outputs refresh at the block cadence (10 Hz) and hold between blocks; they are `NaN` while their
window is still filling: **the window is the warm-up**, there is no warm-up parameter. Block
length and window lengths derive from `fs` exactly as the library's `WindowBlockClock` and
`_window_len()` do — block = round(fs·0.1 s) samples, N = round(window_s·fs/block), capped at
120 — so the mirror is right at any PRF of the grid. (Lab v1.86 mirrored lib v0.102's 20 ms
blocks with PI's AC² taken once per block; v1.87 follows lib v0.103.)

**Parameters** (`SpO2TestCalc.PARAMS`, each with its library default as a class attribute):
`spo2_r_curve_a`/`spo2_r_curve_b` (123.98 / 39.13, R-CURVE-STS0163-HOSPNAV-20261004),
`dc_ema_tau_s` (2.0), `spo2_window_s` (6.0), `pi_window_s` (7.0 since lib v0.120; 6.0 before), `r_method2_reg_corr_min` (0.8). They are
the ones the library exposes at runtime through `$SET`; the window lengths are clamped to 2–12 s
as the library's setters do. Everything else (band-pass corners, decimation target, SQI
thresholds, `spo2_pi_max`, the numerical guards) is a constant here as in the library.
`using_defaults` compares every parameter with its default; `reset()` keeps the parameters and
re-derives the state; `reset_to_defaults()` restores them.

**Presence detection is RSQM's responsibility alone — `SpO2TestCalc` never classifies
presence itself.** While `probe_state != PROBE_APPLIED` (2) the whole state is reset
(idempotent, cheap: a flag skips the reallocation once clean) and every output is `NaN`. Two
earlier attempts at a self-contained "no-finger" gate inside this class (`spo2_min_i_pd_a`,
`spo2_min_ot_dc`) were tried and removed — both duplicated RSQM's own classification with a
weaker criterion (a transmittance probe with no finger shows HIGH OT, not low i_pd/DC). The only
guards left are the library's numerical epsilons on the actual divisors.

**Verified against the library itself (2026-10-07):** fed with the OT and ProbeState the
offline runner (v0.26, lib v0.102) replayed from a HOSPNAV capture at 500 Hz, the mirror
agrees with the runner's columns to their print quantisation — R 8.7·10⁻⁶ (5 decimals printed),
r 5.1·10⁻⁵ (4 decimals), PI, SpO2 and SQI within 0.01 — with the same validity pattern sample by
sample (first SpO2 at sample 3009 in both, 6.018 s) and runs at 3.5 µs per sample.

**History.** Until v1.85 this class mirrored R-METHOD-1 with EMAs (DC τ, AC τ 6 s, an 18 s warm-up,
the MS100 curve 114.9208 − 30.5547·R; five spinboxes: a, b, DC τ, AC τ, warmup) — lib v0.99's
design, two library generations behind the boards. It was also fed `SPO2_RECEIVED_FS` = 50 Hz, a
constant from the serial era (`SERIAL_DOWNSAMPLING_RATIO` 10): since the UDP transport every
`$M4` sample is streamed, so the mirror ran its time constants 10× too long on a 500 Hz stream.
The live rate now comes from the `sr` of the last `$CFG` (the frame timestamps as a fallback) and
the window shows it (§7.7). The HR2TEST/HR3TEST mirrors still pass that constant (open).

### 5.3 HR1 variants — `HR1Variant` framework

**v1.33.** HR1 is the algorithm under active redesign, so its implementations are organised as a
family of variants sharing one base class. The base owns everything downstream of the peak
decision; a variant owns only how a sample becomes that decision. Two variants therefore differ
in exactly what they are meant to differ in, which is what makes a comparison between them
honest.

`HR1Param` / `HR1Curve` (namedtuples) let a variant declare its tunable parameters and its
diagnostic curves. Until v1.115 HR1LAB built its controls and its plots from those declarations
(the `HR1_VARIANTS` registry, one row per variant). Since v1.116 HR1LAB runs the methods of the
family-1 study instead (§5.3.4, §7.19): the framework stays for HR1TEST's mirror (§5.3.1) and for
two experiments of 2026-09 that run `HR1BiquadCalc`.

**Owned by `HR1Variant` (shared, never redefined by a variant):**

| Element | Detail |
|---|---|
| Probe gating | While `probe_state != PROBE_APPLIED`: `reset()` every sample, `hr_bpm`/`hr_sqi` → `nan`/`0` |
| Gap detection | `sample_counter` continuity; runs regardless of `probe_state` |
| Refractory veto | Variant reports the raw decision; the base vetoes it. `_refractory_samples(fs)` is overridable, for an RR-adaptive refractory |
| RR → HR → SQI | Buffer of `FW_RR_BUF_LEN` intervals, `HR = fs·60/mean(RR)`, `SQI = clamp(1 − CV/0.15, 0, 1)`, forced to 0 outside [`FW_HR_MIN_BPM`, `FW_HR_MAX_BPM`] |
| Peak marker | Display value forced to 0 for `FW_PEAK_MARKER_N` samples after a peak |
| Availability | `availability` ∈ [0,1]: fraction of the last `AVAILABILITY_WIN_S` (30 s) with `SQI > 0`. The metric that decides between variants — under interference the published HR stays accurate while the SQI gate discards most intervals |

**Implemented by a variant:** `_init_variant()`, `_reset_variant()`, `_recalc_variant(fs)` and
`_detect(sample, fs) -> (peak_raw, display_value)`, where `peak_raw` ignores the refractory
period and `display_value` is the waveform to plot.

#### 5.3.2 `HR1BiquadCalc` — the BPF variant

No window shows it since v1.116; kept because `experiments/hr1_decay_sweep.py` and
`experiments/hr1_probepert_sweep.py` run it. **v1.35.** Replaces SPEC's IIR DC remover + moving average with a single 2nd-order Butterworth
bandpass, ported from the library's `BiquadFilter::init_bp()` (same bilinear algebra, same DF-II
transposed structure, same steady-state precharge) so the bench measures what the firmware would
run. Verified against `scipy.signal.butter(1, [f_lo, f_hi], 'band')`: coefficients agree to 1e-17
and the -3 dB points land exactly on the requested corners.

Parameters: `bpf_low_hz` (default 0.5 Hz) and `bpf_high_hz` (default 5.0 Hz) replace
`dc_iir_tau_s`, `ma_cutoff_hz` and `ma_max_len`. Detector parameters (`running_max_decay`,
`threshold_factor`, `refractory_s`) are unchanged from SPEC, so any difference between the two
rows can only come from the filtering. The defaults isolate one variable: the low corner moves to
the 0.5 Hz the library already uses for `ppg_disp`, while the high corner stays where SPEC's
moving average already sits (-3 dB at ~4.4 Hz).

`_recalc_variant()` clamps the corners (`low < high`, both below 0.45·fs) — an inverted pair
yields a negative bandwidth and a silent NaN.

#### 5.3.0 Running-max decay — owned by the base

**v1.38.** The decay of the running maximum moved from a per-sample factor
(`running_max_decay = 0.9999`) to `max_decay_tau_s` in seconds, resyncing with the library's
`hr1_max_decay_tau_s` / `setHR1MaxDecayTauS()` (lib v0.87). A per-sample factor is not a
communicable quantity: 0.9999 is 20 s at 500 Hz but 6.25 s at 1600 Hz.

`max_decay_beats` (default 0 = the fixed tau above, i.e. firmware behaviour) makes the memory a
number of beats instead: `tau = N x RR`, so the threshold falls by the same fraction on every beat
at any rate. The lower bound on this parameter is proportional to RR — the threshold must not
collapse between beats — so expressed in seconds it differs 6x across the declared 30-260 BPM
range, which no single fixed value can satisfy.

**v1.58 — the threshold is referenced to zero, not to the waveform's floor.** Observed by Alex on
the HR1LAB rows (SPEC losing beats BPF keeps) and measured here. The running maximum decays
*multiplicatively*, so it falls towards **zero**, and the threshold is `0.6 x running_max`. That is
60 % of the pulse amplitude only if the trough of the filtered waveform sits at zero. With a floor
`b` and an amplitude `A` above it, the beat has to reach

    (0.6*(b + A) - b) / A  =  0.6 + 0.4 * b/A

of its own amplitude. So `hr1_threshold_fraction` is not the detection margin: `b/A` is, and `b`
is whatever the DC remover left behind. Measured per beat (floor = minimum over the preceding RR),
on `MS100_PROBEPERT_98SPO2_40HR` (100 beats) and the 51.8 bpm bench capture (25):

| variant | capture | median effective fraction | worst beat |
|---------|---------|---------------------------|------------|
| SPEC | 40 bpm | 0.449 | **0.685** |
| BPF  | 40 bpm | 0.484 | 0.505 |
| SPEC | 51.8 bpm | 0.382 | 0.461 |
| BPF  | 51.8 bpm | 0.437 | 0.456 |

Two things follow, and the second is the one that matters. First, **the nominal 0.6 is never
0.6**: the floor normally sits *below* zero (`b/A` median −0.38 for SPEC), so the detector runs
more permissive than the constant reads — one more entry for the buried-literals inventory.
Second, **the defect is the modulation, not the bias**: on the same capture SPEC's effective
fraction spans 0.27–0.685 against BPF's 0.25–0.505, and only SPEC ever puts the floor *above* zero
(`b/A` up to +0.212). Its worst beats are exactly the ones after a press, where baseline wander
walks through its 0.0995 Hz corner and BPF's 0.5 Hz stops. The counts agree in direction, on the
pressed stretch at 40 bpm: SPEC 3 missed / 8 extra, BPF 2 / 6.

This says the front end is a proxy for the real defect. Speeding the DC removal was already
measured (2026-09-06/08) to be a trade, not a win — `BPF 0.5 Hz` reproduces `SPEC with dc tau
0.4 s` row for row, so it is the corner and not the filter type, and accelerating the return to
zero cut missed beats at 140–220 bpm while buying 4–5 extra beats at 60 bpm off the derivative
peak of the step. **Referencing the threshold to a decaying running *minimum* instead**
(`threshold = floor + k x (peak - floor)`) would make the margin invariant to the offset, and to
the corner frequency, without touching the filter. Untested — an idea, not a measurement.

*Method note: the reference beats come from peaks of SPEC's moving average for both variants, and
the biquad has a different group delay. At 40 and 52 bpm the ±0.35 s matching window absorbs it;
at 250 bpm it would not, so a variant comparison up there needs a common front end first.*

`_update_decay_alpha()` lives in `HR1Variant` and recomputes the factor only on a rate change or a
new RR interval, never per sample. Both SPEC and BPF consume `self._decay_alpha_v`.

Verified: at 500 Hz with defaults, output is identical sample-by-sample to the pre-change
implementation at 45/60/140/250 BPM. (The library's spec says 20 s reproduces 0.9999 "exactly";
it does so to 5e-9 — the exact value is 19.999 s — with no effect on any detection.)

**v1.55 — the default is now 1.5 s, not 20 s**, following lib v0.93 (spec §10.4), which is where
the rationale lives. `FW_MAX_DECAY_TAU_S` is a mirror: the SPEC variant is frozen against the
library, so it moves when the library moves. Forensics behind the change, on this side:
`experiments/hr1_streak_forensics.py` — it replays SPEC over a capture, compares its `hr1_sqi = 0`
streaks against the firmware's column sample by sample, finds the beats the detector missed by an
independent route (`find_peaks`, 0.7 s minimum distance), and sweeps tau counting BOTH missed
beats and extra detections, because a tau that buys availability by counting the dicrotic notch is
the dangerous failure, not the fix. It also contrasts the specified SQI rule (mean/std over 5 RR)
against a robust median/MAD rule on the same detections, which separates "the detector missed a
beat" from "the SQI reacted to it" — see §5.3.3.

#### 5.3.1 `HR1TestCalc` — the SPEC variant

Replicates `INCUNEST_AFE4490::_hr1_update()`. **Frozen by definition:** it tracks the library and
never explores. New ideas go in a sibling `HR1Variant` subclass, never here — HR1TEST's value as
a verification window depends on this variant not drifting from the firmware.

**Algorithm (v1.115, mirrors lib v0.122):** the common front end of the HR1 methods — LowPass4
`f_high` (15 Hz) at the AFE rate → negate → one sample in round-half-up(fs/100) → 2nd-order
Butterworth high-pass `f_low` (0.5 Hz) at the decimated rate — then today's detector: rising crossing
of 0.6 × a running max (decay τ 1.5 s), the crossing interpolated between the two decimated samples,
refractory 185 ms (a crossing inside it restarts the interval, as the library) → RR buffer (5
intervals, seconds) → HR = 60 / mean(RR). Built on `pulsenest.hr1_bench` (FrontEnd's filters, the
ThrDetector crossing, RuleR0's formula) fed one sample at a time, the chain the library port was
checked against (`experiments/hr1_port_check_20261116.py`); `test_pulsenest/hr1test_mirror_test.py`
checks mirror = bench every 0.5 s. It overrides `update()` instead of using the base's per-sample
detection path (whole-sample RR, a blanking counter), keeping the base's outputs, diagnostic buffers
(at the AFE rate, holding the last decimated value) and availability. Parameters: `f_low_hz`,
`f_high_hz` (replace v1.114's `dc_iir_tau_s`, `ma_cutoff_hz`, `ma_max_len`), `max_decay_tau_s`,
`max_decay_beats` (0 = library), `threshold_factor`, `refractory_s`. Diagnostic curves:
`lp_negated`, `front_end`, `running_max`, `threshold`. `rr_buf_copy` in ms (HR1TEST's RR chart).
Until v1.114: IIR DC removal (τ 1.6 s) → moving average (5 Hz) → the same detector on whole samples.

SQI: `1 − CV/0.15` where CV = std(RR)/mean(RR); clamped to [0, 1]. SQI = 0 if < 2 peaks.

**EXPERIMENT (OT-domain input, mirrors lib v0.39):** `update(ot_led1, fs, sample_counter=None)`
— input is `OT_LED1` [A/A], not raw `LED1_SUB`. No threshold recalibration needed: peak timing
(relative running-max threshold) and CV are invariant to a uniform input scale. Requires `$M4`
— HR1TestWindow's full-rate (500 Hz, pre-decimation) live feed now listens for `$M4` frames
instead of `$M1` (which never carries `OT_LED1`); shows a status-bar warning and stops feeding
the calc when frame mode is not `$M4`.

**v1.24: `probe_state` (mirrors lib v0.42):** `update(ot_led1, fs, probe_state, sample_counter=None)`
— `probe_state` (RSQM's classification, `PROBE_DISCONNECTED`/`OT_HIGH`/`APPLIED`/`AMB_SATURATING`/`ONLY_LED_SATURATING` = 0/1/2/3/4
class constants) consumed, never computed here. While `probe_state != PROBE_APPLIED`:
`reset()` runs every sample (idempotent), `hr_bpm`/`hr_sqi` forced to `nan`/`0`. Gap detection
(via `sample_counter`) still runs regardless of `probe_state` — it tracks frame continuity, not
finger presence.

#### 5.3.3 `experiments/hr1_streak_forensics.py` — why HR1 went invalid, off a capture

**v1.55.** Bench 2026-09-15, three IDF boards on the same subject at ~52 bpm for 30 s with clean
signal (`PROBE_APPLIED`, DiagCode 0, RSQI 1): `FW_HR1` went to −1 for one ~5.8 s run on two of the
three boards, at different instants, while HR2 and HR3 published throughout. The tool replays SPEC
over the captured `FW_OT_LED1` — pre-charging the DC estimator with the head of the file, since the
firmware has been running for minutes and letting the replay spend 4–5 τ settling would fabricate a
difference — and on the V17 capture it reproduces the firmware's streak to the sample, which is
what licenses reading its internals.

What it found, and the two lessons that outlive the value it produced:

- **One missed beat costs five.** A doubled RR interval occupies the 5-interval buffer until it is
  pushed out; at 52 bpm that is 5.8 s of `hr1_sqi = 0` from a single detection failure. The ×5
  amplification is structural, independent of τ, and it is the availability lever still open.
- **The SQI was right, not wrong.** Averaging the contaminated buffer gives 43 bpm (37 on the other
  board): publishing it would have been a false bradycardia — the event the monitor exists to
  catch. Any change to this gate has to preserve that, which is why the tool reports the
  median/MAD alternative (100 % availability at the correct 50.6–52.7 bpm on the same detections)
  as a MEASUREMENT and not as a recommendation: a robust centre hides a true cardiac pause just as
  effectively as it hides a missed beat. Distinguishing the two needs the waveform — was there a
  pulse between the two accepted beats? — not the RR series.

**v1.57 — the ground truth now follows the rate, and the 40 bpm cell is closed.** `true_beats()`
established the reference beats with `find_peaks(distance=0.7*fs)`, a refractory inherited from
that 52 bpm bench capture and therefore a **85 bpm ceiling**: from 140 bpm up it kept every other
beat (140 → 63 peaks = 67 bpm; 250 → 55 = 58 bpm) and every real beat the detector *did* find in
between was scored as an "extra", so that column grew with the rate and measured nothing. Two
passes now — a permissive one (0.20 s, a 300 bpm ceiling) to estimate the median RR, then the real
one at 0.6 × RR — with the rate in the filename deliberately unused, because the truth must not
depend on the label it is checking. The 52 bpm capture still yields the same 25 beats, so the
v1.55 finding is untouched. `replay()` no longer accepts a parameter the calculator does not have:
a mistyped name used to be stored as an unread attribute and the sweep came out flat, which reads
as "τ does not matter".

With that, `MS100_PROBEPERT_98SPO2_40HR` (150 s, 100 beats = 40.0 bpm) answers the one cell of the
τ-in-beats table that the 2026-09-08 campaign could not reach. Scored separately on the clean and
the pressed stretches — which the capture's own `PRESS_SCHEDULE_S` note makes possible, and which
matters because the two failures point in opposite directions: **on 78 s of clean signal (38 beats,
amplitude CV 6.8 %) there are 0 missed and 0 extra detections at every τ from 20 s down to 1 s.**
The double counting feared at 1.00 beats of memory does not happen, because without amplitude
variation the threshold is never the binding constraint. On the pressed stretch (55 beats, CV
41.5 %) τ = 20 s would have lost **16 beats, 29 %** — at 40 bpm the v1.55 change was far more
necessary than at 52. τ = 1.5 s loses 3 and τ = 3 s loses 1, but τ = 3 s loses one beat that
τ = 1.5 s keeps on the 51.8 bpm bench capture: a tie inside the noise of one capture per point.
The optimum stays flat over 1.5–5 s, consistent with the 1–3 s of 2026-09-08, so the default stays
at 1.5 s — and a τ expressed in beats (`max_decay_beats`, τ = N × RR) is now unnecessary across the
whole 40–250 bpm range, not just above 60.

The τ sweep counts extra detections alongside missed beats for the same reason (§5.3.0): recovering
availability by counting the dicrotic notch would score as success on availability alone.

#### 5.3.4 `HR1LabCalc` — the methods of family 1 side by side (v1.116)

Owned by `HR1LabWindow` (§7.19). Three chains of the family-1 study
(`docs/hr1_methods_20261116.md`), each the common front end of `pulsenest.hr1_bench` at its own
corners, a detector of the bench and the library's rule `R0` (mean of the last 5 RR,
`hr1_sqi = clamp(1 − CV/0.15)`, published 30–260 bpm with `hr1_sqi > 0`, read every 0.5 s). Nothing
is re-implemented: `_HR1LabChain` calls `FrontEnd`, the detector and `RuleR0` of the bench.

| Chain | Detector | Measured values (`HR1LabCalc.measured()`) | Where they come from |
|---|---|---|---|
| `HR1_THR` | `ThrDetector` | threshold 0.6, max decay τ 1.5 s, refractory 0.185 s; LP 15 Hz, HP 0.5 Hz | lib v0.122: what the board publishes as HR1 |
| `HR1_SSF` | `SsfDetector` | eye-closing 0.30 s, slope window 0.17 s, learning 2 s; LP 15 Hz, HP 0.3 Hz | part 3 of the study: the proposal for lib v0.123 |
| `HR1_TERMA` | `TermaDetector` | W1 0.111 s, W2 0.667 s, β 0.02; LP 15 Hz, HP 0.5 Hz | Elgendi 2013 on the v0.122 front end (F2, F3) |

- **Runs.** A chain runs only while the probe is applied; front end, detector and rule start from
  reset at the first sample of each run, as the bench's applied runs do. A rate change or a stream
  discontinuity ends the run. Every trace gets a break (NaN) where a run ends.
- **Beats and rates are the bench's.** A beat is (beat time, decision time, RR) as `detect()`
  returns it; the rule receives the beats decided by each reading time, in the order they were
  decided, exactly as `apply_rule()`; reading times every 0.5 s from the run's start
  (`output_rows`). Verified in `test_pulsenest/hr1lab_test.py`.
- **What each detector decides on** comes from the bench's traces (`hr1_bench` docstring): the
  threshold of `ThrDetector` at every sample; the slope sum of `SsfDetector` (`ssf.v`) and each change
  of its threshold T1 after the learning period (drawn as steps); `TermaDetector`'s MA_peak and
  MA_beat + offset on the centred time axis (they end W2 before the newest sample).
- **Live:** `update(ot_led1, fs, probe_state, sample_counter, hr1, hr2, hr3)` per `$M4` sample at
  the AFE rate; the samples of the run are collected and the three chains run on blocks of
  `BLOCK_S` = 0.1 s (the bench is block invariant, so the beats do not depend on it). Kept: the last
  `SHOW_S` = 10 s of signal and traces and `HIST_S` = 120 s of beats, rates and the board's HR1 /
  HR2 / HR3 (every 0.5 s of the clock `t_s`). `block_ms` takes the cost of each block (PYTHON
  TIMING row `algo_hr1lab`; ~0.5 ms); sample gaps in `gap_count` (row `gap_hr1lab`).
- **Session:** `load_session(d, name)` takes a session as `pulsenest.hr_bench.parse_columns` returns
  it (OT_LED1, ProbeState, the board's HR1/HR2/HR3, the AFE rate) and runs every applied run at once,
  keeping everything; the clock is row / rate from the session's first row.
- **Parameters:** `set_values(chain, values)` changes one chain only. Live, that chain starts over
  where it is (with its learning period, if it has one); on a session it reruns the whole session.
  `edited()` lists every parameter that is not the measured value.

### 5.4 HR2TestCalc

Mirror of `INCUNEST_AFE4490::_hr2_update_sample()` + `_hr2_compute()` (library spec §5.3), lib
v0.103, rewritten in v1.88. Fed every `$M4` sample at the AFE rate (`update(ot_led1, fs,
probe_state)`) — live, from the frame loop before the lab's decimation since v1.97 (v1.88–v1.96
read the decimated deques with fs = 500, see the changelog); the chain is the library's:

- `_Biquad.init_bp` 0.5–5 Hz (`hr2_f_low_hz` / `hr2_f_high_hz`) at the AFE rate, output negated.
- Decimation: factor = round(fs / 50), one sample in `factor` kept (rate 50 Hz at 500 Hz).
- Circular buffer of `hr2_buf_len` = 300 decimated samples (6 s, lib v0.121; 400 = 8 s before, v1.114); every 25 decimated samples
  (`hr2_update_interval_s` 0.5 s × 50 Hz), once full: `acorr0 = Σx²` (< 1e-16 → SQI 0); lags
  min_lag = int(60 / 263 · rate) = 11 … max_lag = min(int(60 / 27 · rate) = 111, cap 137,
  buf/2 − 1); unbiased normalised autocorrelation Σx[i]x[i+lag] · N / (acorr0 · (N − lag)); the
  first interior strict local maximum ≥ `hr2_min_corr` 0.5; parabolic interpolation;
  HR2 = 60 / lag_s if 30 ≤ HR2 ≤ 260 with SQI = the peak value, else `NaN` / 0.
- `probe_state != PROBE_APPLIED` resets the state every sample (idempotent); outputs `NaN` / 0.

Parameters keep the HR2TEST panel's names (`bpf_low_hz`, `bpf_high_hz`, `buf_len`, `max_lag`
= the lag cap, `update_n`, `min_lag_s`, `min_corr`); `rate_hz` / `decim_factor` expose the chain.
For `HR2LabCalc` (v1.113) the mirror also keeps `window_count` (windows computed since creation,
never reset: a change means a new window; `last_filtered` is then the window's buffer).

**Verification (v1.88):** against the offline runner v0.27 (lib v0.103, `--input ot`) on the SUBJ09
HOSPNAV replay at 500 Hz, sample by sample: HR2 to 5·10⁻³ BPM and SQI to 5·10⁻³ (the runner's
print quantisation), identical validity (28 996 samples), first estimate at the same sample
(8.00 s). Scripts in the session scratchpad (`hr_mirror_check.py`, `hr_windows_smoke.py`).

**History.** Until v1.87 this was an approximate reimplementation (scipy 2nd-order band-pass,
`scipy.signal.correlate`, `find_peaks` with prominence) that assumed its input was already
decimated to 50 Hz — the serial era, when the firmware sent one sample in ten — and the live
feed passed the constant `SPO2_RECEIVED_FS` = 50 Hz for a 500 Hz stream: every time constant
was 10× too long and the 400-sample buffer held 0.8 s. Same defect as SPO2TEST's (§5.2, fixed
in v1.86).

**`HR2LabCalc`** (v1.113, owned by `HR2LabWindow`, §7.12b) — the methods of analysis family 2 on
one HR2 buffer, built as `HR3LabCalc` (§5.5): not a second implementation of anything.

- **Front end:** an `HR2TestCalc` of its own, always at the library's values, fed every `$M4`
  sample at the AFE rate.
- **Methods:** each time the front end completes a window, its `last_filtered` (400 samples,
  oldest first) goes through `pulsenest.hr_bench.hr2_family` — the offline bench of
  `docs/hr2_methods_20261115.md` — called with one row: one sweep `lag_sweep` gives r(τ) and m(τ),
  and the three methods read it; YIN adds its fixed-window difference (`yin_difference`).

| Label | Bench call | Curve | Pick | Quality |
|---|---|---|---|---|
| `HR2_ACF` | `hr2_acf` | unbiased normalised autocorrelation r(τ)·N / (r(0)·(N − τ)) | first local maximum ≥ 0.5 (today's HR2) | the peak value |
| `HR2_MPM` | `hr2_mpm` | NSDF 2·r(τ) / m(τ) | first key maximum ≥ k = 0.5 of the highest (0.9 in the paper; v1.114) | clarity, published from 0.5 |
| `HR2_YIN` | `hr2_yin` | CMND d'(τ) of the difference over a fixed window, the newest N − 112 samples against their copies τ earlier (`yin_difference`, the paper's eq. 6) | first dip under 0.6 (0.10 in the paper; v1.114), down to its minimum | 1 − d' |

- **State kept:** the last buffer and the three curves over lags 0..112 (what the window draws),
  each method's rate, quality and interpolated lag; a history of `HIST_LEN` = 300 windows
  (`HIST_S` = 120 s) of the three rates and qualities and the board's HR1 / HR3 of the same frame,
  on the clock `t_s`; `revision`, as `HR3LabCalc`. Sample gaps counted from `sample_counter`
  (`gap_count`, PYTHON TIMING row `gap_hr2lab`).
- **Per sample** only the front end runs. **Per window** (every 0.5 s, in the drain tick) the
  three methods cost about 0.6 ms, recorded in `window_ms` (PYTHON TIMING row `algo_hr2lab`).
- **Probe not applied, or another AFE rate:** the front end starts over; every value is NaN / 0
  and the history gets one NaN entry.
- **Geometry guard:** any buffer other than the library's 400 samples gives no values.
- `bench_defaults()` reads the bench's constants (`HR2_MIN_CORR`, `MPM_K`, `MPM_MIN_CLARITY`,
  `YIN_THRESHOLD`) for the window's info line.

### 5.5 HR3TestCalc / HR3LabCalc

**`HR3TestCalc`** — mirror of `_hr3_update_sample()` + `_hr3_prepare_fft_input()` +
`_hr3_compute()` (library spec §5.4), lib v0.103, rewritten in v1.88. Fed every `$M4` sample at
the AFE rate (`update(ot_led1, fs, probe_state, sample_counter=None)`) — live, from the frame
loop before the lab's decimation since v1.97:

- `_LowPass4` (port of the library's `LowPass4`: two cascaded `_Biquad.init_lp` sections, Q 0.5412
  then 1.3066, 4th-order Butterworth) at `hr3_f_high_hz` = 15 Hz, at the AFE rate, output negated.
  A pure low-pass; the DC leaves with the mean subtraction before the FFT.
- Decimation: factor = round(fs / 50).
- Circular buffer `hr3_buf_len` = 512 decimated samples (10.24 s, 0.098 Hz per bin); every 25
  decimated samples (`hr3_update_interval_s` 0.5 s), once full: x − mean, Hann (N − 1), FFT,
  P[k] = |X[k]|²; search bins ceil(27/60/bin_res) … floor(263/60/bin_res) capped at N/2 − 2 and
  N/6; HPS[k] = P[k]·P[2k]·P[3k], first maximum; Gaussian interpolation on log P; HR3 = 60·f if
  30 ≤ HR3 ≤ 260 else `NaN` / 0; SQI = two-bin HPS local SNR (b1 = floor(k + δ), b2 = b1 + 1, window
  ±`hr3_snr_local_w` = 5 bins within 1..N/6, baseline 2/n_win), clamped to [0, 1].
- `probe_state != PROBE_APPLIED` resets the state every sample; outputs `NaN` / 0.

Parameters = the library's: `lp_high_hz`, `buf_len`, `update_n` (the former `bp_low_hz` and
`hps_harmonics` had no counterpart since lib v0.83 / v0.97 and were removed from the panel).

**Verification (v1.88):** same replay and method as HR2TestCalc: HR3 to 5·10⁻³ BPM, SQI to 4·10⁻³,
identical validity (26 500 samples), first estimate at the same sample (10.50 s). The float32
FFT of the library and numpy's float64 one agree to the print quantisation.

**History.** Until v1.87 the mirror still ran the pre-v0.83 band-pass 0.4–15 Hz (scipy), an HPS on
|X| instead of |X|², no decimation, and was fed 50 Hz nominal for a 500 Hz stream.

For `HR3LabCalc` the mirror also keeps `last_power` (P of the last window, not normalised) and
`window_count` (windows computed since creation, never reset: a change means a new window).

**`HR3LabCalc`** (v1.112, owned by `HR3LabWindow`, §7.12) — the methods of analysis family 3 on one
HR3 window. It is **not** a second implementation of anything:

- **Front end:** an `HR3TestCalc` of its own, always at the library's values (the instance HR3TEST
  owns can be edited from its panel), fed every `$M4` sample at the AFE rate.
- **Methods:** each time the front end completes a window, its `last_power` goes through
  `pulsenest.hr_bench` — the offline bench of `docs/hr3_methods_20261114.md` — called with one
  row, with the bench's own defaults. The lab and the bench therefore cannot drift apart.

| Label | Bench calls | Rate | Quality index |
|---|---|---|---|
| `HR3_HPS` | `hps(P, 3)`, `hps_estimate` | today's HR3 (product of three harmonics) | its SQI, 0..1 |
| `HR3_SAC` | `hr3_sac`, `comb_purity` | lag of the first maximum of the spectral autocorrelation of the local contrast reaching 0.8 of the highest | rho at that lag; comb purity at that rate |
| `HR3_CEP` | `log_floor(…, CEP_FLOOR_DB = 40)`, `band_cepstrum`, `pick_quefrency` | 60 over the quefrency picked by the same rule (the report's `cep40`) | peak height over the RMS of the search range |

- **State kept:** the last window's power spectrum, local contrast, harmonic product, rho against
  lag and cepstrum (what the window draws); a history of `HIST_LEN` = 300 windows (`HIST_S` =
  120 s) of the three rates, the SQI, rho, the comb purity and the board's HR1 / HR2 of the same
  frame, on the clock `t_s` (time fed, s); `revision`, +1 on every new window, lost window or
  reset (what tells the window to redraw).
- **Per sample** only the front end runs (about 1 µs). **Per window** (every 0.5 s, in the drain
  tick) the methods cost about 3.5 ms (HPS 0.3, SAC 1.6, purity 1.4, cepstrum 0.2), recorded in
  `window_ms` (PYTHON TIMING row `algo_hr3lab`).
- **Probe not applied, or another AFE rate:** the front end starts over; every value is NaN / 0
  and the history gets one NaN entry so the traces do not join across the gap.
- **Geometry guard:** the bench is written for the library's 512-sample window with the 0.49–15 Hz
  band and the contrast's neighbourhood inside the spectrum; any other geometry gives no values.
- `bench_defaults()` reads the bench's own parameters back from its function signatures (contrast
  margin 6 dB, cap 30 dB, pick 0.8) for the window's info line: derived, not declared twice.

**Verification (v1.112):** `test_pulsenest/hr3lab_test.py` (§7.12). On the stored session
`SUBJ11_HOSPNAV_20261013_112510` (498 745 samples, read only): 1974 windows, the same as the
bench's, each ending on the same sample; the seven numbers per window equal the bench's in batch
(largest difference 0 on the rates and indices, 4·10⁻¹⁵ on the cepstrum's peak ratio), `NaN` in the
same places; 65 windows where `HR3_HPS` reads one third of `HR3_SAC`.

**`HRFFTCalc`** (`self.hr3_calc`), what HR3LAB drew until v1.111, was **removed in v1.112**: a
prototype of HR3 on `LED1_SUB` with its own design (scipy 2nd-order low-pass 10 Hz, 512-sample
buffer, Hann, rfft, HPS on |X|, harmonic power ratio), older than the library's chain and fed on
every sample whether the window was open or not (11 µs per sample). What it showed is in HR3TEST
on the library's chain.


## 6. Main window — PPGMonitor

### 6.1 Layout

```
QMainWindow — "AFE4490 Advanced Monitor (by Medical Open World)" — 1800×1100
Dark theme: background #121212, text #E0E0E0

┌──────────────────────────────────────────────────────────────────────────────┐
│ LEFT SIDEBAR          │ CENTER (4 live plots)    │ RIGHT PANEL              │
│ (fixed width ~220px)  │ (stretches)              │ (fixed width ~340px)     │
├──────────────────────────────────────────────────────────────────────────────┤
│ [Port combo][CONNECT] │ Plot 1: IR + IR_Amb      │ Serial Console (log)     │
│ [RESET]               │        + IR_Sub          │ (color-coded, scrolling) │
│ [PAUSE] [SAVE]        │ Plot 2: RED + RED_Amb    │                          │
│ [RECORD CHK]          │        + RED_Sub         │ SIGNAL STATS table       │
│ [Lab Capture]         │ Plot 3: PPG (display)    │                          │
│ [MULTI CAPTURE] v1.46 │                          │                          │
│ [Decim spin]          │ Plot 4: SpO2 / HR1/2/3   │ [TIMING] button          │
│ ──────────────        │                          │                          │
│ [UDP WiFi] toggle     │                          │                          │
│ [SOURCE combo] v1.45  │                          │                          │
│ ──────────────        │                          │                          │
│ [PPG PLOTS]           │                          │                          │
│ [PPG SIGNALS]         │                          │                          │
│ [ALGO RESULTS]        │                          │                          │
│ [SERIAL COM]          │                          │                          │
│ [UDP COM]             │                          │                          │
│ LAB group:            │                          │                          │
│ [HR2LAB]              │                          │                          │
│ [HR3LAB]              │                          │                          │
│ [SPO2LAB]             │                          │                          │
│ [PILAB]               │                          │                          │
│ [XYLAB]               │                          │                          │
│ TEST group:           │                          │                          │
│ [SPO2TEST]            │                          │                          │
│ [HR1TEST]             │                          │                          │
│ [HR2TEST]             │                          │                          │
│ [HR3TEST]             │                          │                          │
│ [HW CONFIG]           │                          │                          │
│ [DIAGNOSTICS]         │                          │                          │
│ [AFE SWEEP]           │                          │                          │
│ [PYTHON TIMING]       │                          │                          │
└──────────────────────────────────────────────────────────────────────────────┘
│ Status bar: mouse hint                                                        │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 Data buffers

All buffers are `collections.deque(maxlen=WINDOW_SIZE)` (500 samples = 10 s at 50 Hz).
Named: `data_ppgdisp`, `data_hr1`, `data_hr2`, `data_hr3`, `data_spo2`, `data_spo2_r`,
`data_pi`, `data_red`, `data_ir`, `data_red_amb`, `data_ir_amb`, `data_red_sub`,
`data_ir_sub`, `data_spo2_sqi`, `data_hr1_sqi`, `data_hr2_sqi`, `data_hr3_sqi`.

### 6.3 SIGNAL STATS table

**Header row** (`stats_header`, left to right): the `SIGNAL STATS` title, a stretch, the quick
HW controls (§6.3.1), then `Update interval:` + `spin_stats_interval`.

#### 6.3.1 Quick HW controls — HGAC / RF1 / RF2

Three combo boxes in the SIGNAL STATS header. They are both a **live mirror** of the hardware
state and **direct actuation**: selecting a value sends `$SET` immediately, with **no Set button**.
The purpose is not having to open HW CONFIG to see or change the RF in use.

| Control | Widget | Items | `$SET` key | Mirror source |
|---------|--------|-------|-----------|---------------|
| `HGAC:` | `combo_quick_hgac` | `OFF`, `ON` (index = value) | `hgac_enable` | `hgac_enable` in `$LCFG` |
| `RF1:` | `combo_quick_rf["tiagain1"]` | `TIA_GAINS` (`10K`…`1M`) | `tiagain1` | `$M4` field 34, **and every** `$CFG` `tia1` |
| `RF2:` | `combo_quick_rf["tiagain2"]` | `TIA_GAINS` (`10K`…`1M`) | `tiagain2` | `$M4` field 35, **and every** `$CFG` `tia2` |

**Required behaviour** — each item exists to prevent a specific failure:

1. **Signal is `activated`, never `currentIndexChanged`.** `activated` fires only on user
   interaction. Mirroring an HGAC-driven RF change into the combo must not feed back as a
   command, or `$SET → new RF → new $M4 → $SET` loops forever. `setCurrentIndex()` from the
   mirror path is therefore silent by construction.
2. **Mouse wheel blocked unconditionally** (`_WheelBlockFilter(always=True)`). With no Set
   button, one accidental scroll would step through the item list firing a `$SET` per step,
   each triggering its own hardware settling window.
3. **RF combos are disabled while HGAC is enabled.** HGAC v1 is RF-only and actuates whenever
   ProbeState is `APPLIED` or `AMB_SATURATING`, so it reverts any manual RF within ~200 ms.
   Switching `HGAC:` to `OFF` is what hands RF over to the user. Disabled combos are styled
   `_QUICK_CSS_OFF` (grey) instead of `_QUICK_CSS_ON` (green = firmware value, §10).
4. **RF1 additionally disabled when `ENSEPGAIN=0`** (read from the cached `$CFG`): the chip
   then ignores `tiagain1` and drives both channels from `tiagain2`, so editing RF1 would
   silently do nothing. Re-evaluated on every `$CFG` frame.
5. **Mirror runs in the render tick (200 ms), never in the 20 ms drain.** `_last_hgac_rf` is
   tracked in `_process_frames_tick()` (a `split` and a tuple compare); `_sync_quick_hw_controls()`
   pushes it into the combos from `_refresh_plots_tick()`, per §6 drain/render separation.
6. **In `$M1`–`$M3` the per-sample mirror has no source** (fields 34-35 are absent), so `$CFG`
   (`tia1`/`tia2`) is the *only* source and **every** `$CFG` frame must re-apply it — not just
   the first. Treating `$CFG` as a one-shot seed (`if _last_hgac_rf is None`) is a known bug:
   it froze the header combos at the first value while HW CONFIG, fed unconditionally by
   `update_from_cfg()`, tracked every change — the RF appeared to update in HW CONFIG but not
   in the main window. Re-applying on every `$CFG` is idempotent in `$M4`: the next sample
   overwrites `_last_hgac_rf` from fields 34/35 with the same value.
7. **`_quick_rf_shown` is only advanced once both combos actually show the value.** If
   `findText()` fails (unknown RF string: firmware/script mismatch, corrupted frame) the marker
   is left untouched so the next render tick retries, instead of recording a value that was
   never displayed.

`_last_hgac_rf` is tracked regardless of whether HW CONFIG is open. The coalesced `$CFG?`
refresh that mirrors an HGAC RF change into HW CONFIG's own combos still only fires when that
window exists.

**Methods** (all on `PPGMonitor`): `_on_quick_hgac_activated()`, `_on_quick_rf_activated()`,
`_sync_quick_hgac_combo()`, `_apply_quick_rf_enabled()`, `_sync_quick_hw_controls()`.

Located in the right panel. Rows = 30 signals (`_STATS_SIGNALS`) + a separator row after
the 4 raw ADC rows (`tbl_row = sig_idx if sig_idx < 4 else sig_idx + 1`). Columns:

| Col | Name | Description |
|-----|------|-------------|
| 0 | Signal | Row label |
| 1 | V_TIA | Estimated TIA differential output voltage (V) — raw rows only |
| 2 | V_ADC | Estimated ADC input voltage (V) — raw rows only |
| 3 | % SD/Mean | Coefficient of variation as percentage (LED1_SUB/LED2_SUB rows; R estimate on R row) |
| 4 | Mean | Mean value over stats interval |
| 5 | SD | Standard deviation |
| 6 | Max-Min | Peak-to-peak range |
| 7 | Min | Minimum value |
| 8 | Max | Maximum value |

**Signal ordering (v1.94: struct `AFE4490Data`, then `AFE4490AnalogState` — which is also the
`$M3`/`$M4` field order; Alex, 2026-10-20. Until v1.93 the raw rows were IR-first.)**
LED2 (RED), LED1 (IR), ALED2, ALED1 (raw ADC — integer + narrow-space thousands separator `\u202f`),
then the sub-header divider, LED2_SUB, LED1_SUB (integer as well),
PPG_DISP, SpO2, SpO2_SQI, R, **R_METHOD2_REG_CORR** (`$M4` field 36, 4 dp; NaN samples are left out
of the statistics, so it reads `---` only when the whole window had no value), **SpO2_HOLD_REASON**
(`$M4` field 37, fw 0.28, codes 0–7, 0 dp; v1.102), PI, HR1, HR1_SQI,
HR2, HR2_SQI, HR3, HR3_SQI, RSQI, DiagCode, ProbeState (2 dp),
V_TIA_LED1/LED2/ALED1/ALED2 (6 dp V), I_PD_LED1/LED2/ALED1/ALED2 (µA 3 dp),
OT_LED1 [ppm], OT_LED2 [ppm] (displayed ×1e6 for readability, 2 dp — **read from the
$M4 frame**, not computed locally; $M4 mode only. Wire protocol unchanged: firmware still
sends raw A/A in `%.6e` (7 significant figures, v0.17+) — the ×1e6 + 2dp formatting is local to the Python display only).

**Rows are addressed by signal name (v1.94).** Every rule that depends on a row — formats, the
V_TIA/V_ADC columns, the SQI-coloured Mean cells, the CLIPPED grey, the accent pair, the R-estimate
cell, the ProbeState colour — looks the row up by name (`_stats_row`, `_STATS_*_NAMES`,
`_STATS_NAME_TO_CH`), so adding or moving a row cannot move a rule onto another signal.
Highlighted cells are saved as `<signal>=<col>` in `PPGMonitor/stats_highlighted`; the `row,col`
tokens of v1.93 and earlier are translated through the old row order (`_STATS_LEGACY_ORDER`).
Verified against v1.93 with the same frames: the 30 existing signals show the same 8 cells (text,
background, foreground, tooltip), also with ADC/TIA clipping on LED2, ALED1 and LED1+ALED2.

**V_TIA / V_ADC columns (cols 1–2):** populated only for the four raw rows (LED2, LED1, ALED2, ALED1).
Calculated from the current ADC mean using the AFE4490 gain chain (V_TIA is the differential
TIA output = 2 × I_PD × RF; the code has no separate branch value):
- V_ADC = (mean_counts / 2²¹) × 1.2 V  (ADC full scale ±1.2 V, 22-bit signed)
- V_TIA = 2 × (V_ADC / (2 × RG) + I_CANCEL) × RI  (datasheet eq.2, p.30)
  where RI = 100 kΩ (fixed), RG from current `$CFG` stg21/stg22 field, I_CANCEL = ambdac × 1 µA.

**V_TIA / V_ADC color coding (background of cols 1–2):**

The two columns answer different questions and deliberately use different criteria:
**V_TIA = HGAC policy** (what the controller is doing), **V_ADC = ADC/TIA physics** (what the
silicon can represent). HGAC actuates on `v_tia`, never on `v_adc`, so importing its thresholds
into the V_ADC column would misrepresent them.

**V_TIA — one colour per HGAC actuation state.** Thresholds are read live from `$LCFG`
(`hgac_v_tia_high2` / `high1` / `low1`) into `self._hgac_thr`, seeded from
`_HGAC_THR_DEFAULTS` (0.90 / 0.75 / 0.20) until the first frame arrives. They are
runtime-tunable (`$SET hgac_*`, LIB CONFIG window), so they must **never** be hardcoded here —
the gauge drifted out of sync twice that way. Comparison operators mirror `_hgac_track()`
exactly (`>= high2`, `>= high1`, `< low1`), so green is the half-open interval `[LOW1, HIGH1)`.

| Color | Hex | LED rows (0,1) | ALED rows (2,3) |
|-------|-----|----------------|------------------|
| Gray text on `#121212` | `#5A5A5A` | channel CLIPPED (CH_MASKS) — overrides all below | same |
| Red | `#4A0800` | `≥ HIGH2` — guard: urgent RF reduction | `≥ HIGH2` — ambient high |
| Yellow | `#3A2D00` | `≥ HIGH1` (leveling reducing RF) or `< LOW1` (leveling raising RF) | — (no intermediate ambient threshold exists) |
| Green | `#0F3A0F` | `[LOW1, HIGH1)` — leveling dead band, HGAC does nothing | `< HIGH2` |
| Default | `#121212` | Row not in {0,1,2,3} or no data | — |

There is no "ideal operating point": HGAC holds a dead **band**, it does not chase a setpoint —
so the gauge shows a band, not a target. The ALED row has no yellow because HGAC's ambient alarm
(`RSQM_DIAG_AMBIENT_HIGH`) requires **both** ambient EMA `≥ HIGH2` **and** RF already at the
floor; red therefore means "ambient high", not "alarm raised".

**V_ADC — physics only, identical bands on all 4 rows** (ADC saturation is channel-agnostic).
Mirrors the library's channel-state taxonomy:

| Color | Condition | Library state |
|-------|-----------|---------------|
| Red | `≥ _ADC_SAT_V` (≈1.1997 V = `adc::SAT_POS`, measured on 16.A) | CLIPPED_RANGE — reading is a bound |
| Yellow | `_TIA_FS_V` (1.0 V) – `_ADC_SAT_V` | EXTENDED_RANGE — past TI's guarantee, still linear |
| Green | `< _TIA_FS_V` | VALID_RANGE — inside TI's full-scale guarantee |

No low-end warning on V_ADC: physics says nothing about "too small". That judgement is HGAC's
and lives in the V_TIA column (`LOW1`).

**Tooltips** for these 8 cells are generated by `_refresh_vtg_tooltips()`, called when the table
is built and again from `_on_lcfg_frame_received()` on every `$LCFG`, so the documented numbers
always match the thresholds in force. Each tooltip states whether the values are live or
defaults, and carries this caveat: the cell shows the **mean over the stats window** while HGAC
decides on **EMAs** (τ≈0.1 s guard, τ≈2 s leveling), so the colour *approximates* HGAC's state
and may disagree transiently — a red cell does not prove the guard is acting.

> **Known minor inconsistency (not changed):** the displayed V_ADC uses
> `_ADC_FS_COUNTS = 2²¹−1` as divisor while `_ADC_SAT_V` and the library's `adc::SCALE` use
> `2²¹`. The difference is ~0.5 ppm (irrelevant at display resolution), but the library's
> reasoning (`namespace adc`) says `2²¹` is the correct divisor.

**Validity gray-out (CH_MASKS, lib v0.35 — CLIPPED criterion):** the parser ORs every received
`CH_MASKS` field into `_stats_ch_masks_or`; at each table update the accumulator is collapsed
into a per-channel CLIPPED bitmap and reset:
`_clipped = (_m | _m>>4 | _m>>12) & 0xF` — nibbles `adc_sat_pos` | `adc_sat_neg` | `tia_over_lin`
(bit = channel per `AFE4490Ch`). The `tia_over_fs` nibble (OFF_SPEC, 1.0–1.8 V diff) is
**excluded**: out of TI spec but empirically linear on IncuNest 16.A — the value is still real.
CLIPPED = the value is a bound, not reality (mirrors library `CH_CLIPPED_RANGE`).
Row→channel map `_STATS_ROW_TO_CH = {0:0, 1:2, 2:1, 3:3}`.
Effects when a channel was CLIPPED at any point in the stats window:
- V_TIA / V_ADC cells (rows 0–3) → gray text `#5A5A5A` on neutral background `#121212`
  (the voltage gauge color is suppressed — it would be computed from bound values and mislead).
- V_TIA_* rows (20–23) and I_PD_* rows (24–27) → gray text `#5A5A5A` on cols 4–8
  if their own channel was CLIPPED (`_STATS_ROW_TO_CH[(sig_idx − 20) % 4]`).
- OT_LED1 row (28) → gray text `#5A5A5A` if LED1 **or** ALED1 CLIPPED;
  OT_LED2 row (29) likewise for LED2/ALED2.
Visual rule: **gray text = "this number is not real"**, uniform across the whole table.
Backgrounds are reserved for semantic gauges (voltage ranges, SQI).

**SQI colour coding (Mean column, col 4):** SpO2, HR1, HR2, HR3 rows (indices 7, 11, 13, 15 —
`_STATS_SQI_ROWS`; SpO2 since v1.86, Alex), each judged by its own `<name>_SQI` row over the same
stats window:
- Mean SQI > 0.9 → background `#1A5C1A` (dark green)
- Mean SQI ≤ 0.9 → background `#5C001A` (dark maroon)

**Manual highlighting:** clicking any cell toggles a gold border (`#FFD700`, 3 px) via `_StatsHighlightDelegate`. Highlighted cells persist in `pulsenest_lab.ini` (`PPGMonitor/stats_highlighted`, format `row,col;row,col`). The gold border is drawn on top of SQI/voltage background colours.

Stats are accumulated over `spin_stats_interval` seconds (default 1 s, user-configurable) and cleared after each table update.

### 6.4 Serial Console (log panel)

`QTextEdit` (read-only). Each line timestamped `[HH:MM:SS]`. Colour by level:
- success (`#00FF88`) — keywords: "online", "saved"
- warning (`#FFDD44`) — keywords: "recording", "paused"
- error (`#FF4444`) — keywords: "error", "failed", "cannot", "not connected", "no port"
- info (`#44AAFF`) — all other

### 6.5 Controls

| Control | Action |
|---------|--------|
| Port combo | List available COM ports; last used restored from .ini |
| CONNECT | Open/close serial port; starts/stops `_serial_reader` thread |
| RESET | Send `'r'` byte to ESP32 (triggers firmware reset) |
| PAUSE | Freeze display; drain queue to prevent memory buildup |
| SAVE | Toggle live CSV streaming (or snapshot if paused) |
| RECORD CHK | Toggle raw frame checksum log (`ppg_chk_*.csv`) |
| Lab Capture | Open `LabCaptureWindow` |
| Decim spin | Decimation ratio (default 10): 1 in N M1 frames are processed |
| Stats interval | Stats table update interval in seconds (default 1) |
| HGAC / RF1 / RF2 | Quick HW controls, see §6.3.1 — apply on selection, no Set button |
| Frame mode combo | `$M1`–`$M4`; mirrors the mode in force and requests a change, see §6.5.1 |
| UDP WiFi button | Toggle UDP receiver on/off; switches active transport. States: OFF / LISTEN / ON / LOST / READ-ONLY (v1.61, above) |
| UDP port spin | UDP listen port (default `UDP_DATA_PORT` = 5005) |
| PLOTS button (v1.63) | Toggle every pyqtgraph-bearing subwindow closed and locked — crash mitigation, see §6.5.2 |
| Subwindow buttons | Toggle-open/close each secondary window |

#### 6.5.2 PLOTS button — disable plotting for an unattended capture (v1.63)

**Why.** `faulthandler.log` holds 28 `Windows fatal exception: access violation` entries since
2026-07, 18 of them in `pyqtgraph/graphicsItems/AxisItem.py:681 in paint` or
`pyqtgraph/widgets/GraphicsView.py:137 in paintEvent` (`project_signals2_crash_investigation_task`).
Every one is a native segfault: it kills the process with no Python traceback, and under
`pythonw` (no console) with no visible sign at all. Something a hospital capture cannot survive.
The suspected trigger, `useOpenGL=True` (set once at startup, `if __name__ == "__main__"`), is
still untested with `False` — an orthogonal, deferred lever (it would still leave software
rendering exercising the same code path). This button removes the whole class of risk instead of
tuning it: while it is on, none of the sixteen pyqtgraph-bearing subwindows can be open, so their
paint code never runs, in this process, regardless of what the renderer backend is.

**The sixteen.** Exactly the fed-from-`_refresh_plots_tick()` set — `HR1TEST`/`HR1LAB`,
`HR2TEST`/`HR2LAB`, `HR3TEST`/`HR3LAB`, `SPO2TEST`/`SPO2LAB`, `PPG Plots`, `PPG SIGNALS`,
`PPG SIGNALS 2`, `ALGO RESULTS`, `PILAB`, `XYLAB` (v1.82), `PPGDISPLAB` (v1.104) — plus `LIB CONFIG`, which owns one `PlotWidget` (a
settling-time curve, read on demand) but sits outside that 200 ms tick. Not touched: `SIGNAL
STATS` (the main window itself has no plot), `HW CONFIG`, `LAB CAPTURE`, `MULTI CAPTURE`,
`SERIAL COM`, `UDP COM`, `DIAGNOSTICS`, `PYTHON TIMING`, `ESP32 TIMING`, `AFE SWEEP TEST`, and the
serial/UDP/hub connections — nothing a capture needs to record is disabled.

**What it does**, in `_apply_disable_plots(disabled, log_it)`, entirely by driving each of the
sixteen buttons through the checkable-button/`toggle_xxx()` pair it already had (§6.5): turning
it on calls `.click()` on every one that is currently checked — exactly the click the user would
make — so the window closes through its own, unmodified `closeEvent` (geometry saved,
`main_monitor` cleared, `self.xxx_window` set back to `None`); it then disables all sixteen
buttons so none can reopen. Turning it off re-enables them and reopens nothing — the user opens
what they need, same as always. The state is a QSettings boolean
(`PPGMonitor/plots_disabled`), applied once more from `_restore_settings()` at startup: no
window is open yet at that point, so this only paints the button and locks the sixteen — the
point being that the setting outlives a crash-triggered relaunch without anyone having to
remember to reapply it.

**Verification:** `test_pulsenest/disable_plots_test.py`, offscreen, no board and no hub — opens
`HR1LAB`, `SPO2TEST` and `LIB CONFIG`, toggles the button on and checks all three close through
their own `toggle_xxx()` and all sixteen buttons lock; checks a locked button truly cannot be
clicked open; toggles off and checks the buttons unlock and nothing reopens on its own; then a
save/restore round-trip through a fresh `PPGMonitor` instance, confirming the disabled state (and
the locked buttons) survive a relaunch with no window ever created to close. 13/13.

#### 6.5.1 Frame mode combo — mirror, not a setting

`frame_mode_combo` (sidebar) is a **live mirror of the mode the firmware is actually sending**,
and secondarily a request for a change. Same philosophy as the quick RF combos (§6.3.1): what the
hardware is doing is the only thing worth displaying.

| Attribute | Meaning |
|-----------|---------|
| `frame_mode` | Mode **requested** of the firmware. Persisted (`PPGMonitor/frame_mode`). Not evidence of anything. Since v1.47 it is also *realigned to the wire* when nobody asked for it (see point 4). |
| `_frame_mode_user_req` | v1.47: True while a mode **the user asked for in this session** is still unconfirmed on the wire. Gates the re-send. |
| `_frame_mode_live` | Mode **in force**, read from field 0 of every data frame in the drain path. `None` until the first frame. Ground truth. |
| `_frame_mode_shown` | Last live value pushed into the combo (change detection). |
| `_frame_mode_mism_since` | `perf_counter()` of the first render tick of the current mismatch. |
| `_frame_mode_retries` | `$MODE` re-sends spent on the current mismatch (max `_FRAME_MODE_MAX_RETRIES`). |

**Required behaviour:**

1. **The wire is tracked before checksum validation and before decimation**
   (`_process_frames_tick()`, a 2-char slice: `line[1:3] in _FRAME_MODES and line[3:4] == ','`).
   Tracking after decimation would starve the mirror at high decimation ratios; tracking after the
   checksum check would lose it exactly when the link is degraded, which is when it matters.
2. **The combo displays `_frame_mode_live`**, falling back to `frame_mode` only until the first
   data frame arrives (`_update_frame_button()`).
3. **A user selection sends `$MODE` and leaves the combo where the user put it.**
   `_send_frame_cmd()` does not correct the combo inline — the next render tick re-asserts the
   live value, so a change that took shows the new mode and one that did not snaps back to the
   real one. Correcting it inline would flicker old → new on every successful change.
4. **Only a mode the user asked for is chased (v1.47).** A mismatch that persists
   `_FRAME_MODE_MISM_S` (1 s) re-sends `$MODE` up to `_FRAME_MODE_MAX_RETRIES` (5), logging each
   attempt — but **only while `_frame_mode_user_req` is set**, i.e. while a selection made in this
   session is unconfirmed. If nobody asked, the wire wins: `frame_mode` is realigned to
   `_frame_mode_live` and nothing is sent. Before v1.47 the watchdog chased the value restored
   from the .ini for as long as the disagreement lasted, which is a host write with no user action
   behind it (§4.9), and with two host instances wanting different modes it was **unbounded**: the
   retry counter resets whenever the wire matches, so the cap never engaged. The 1 s delay also no
   longer has a boot transient to sit out — the firmware boots in `$M4` (§4.2).
5. **Bounded, then quiet.** After 5 failed re-sends the script stops, clears
   `_frame_mode_user_req` and keeps showing the live mode. Hammering a dead channel helps nobody,
   and the display is still honest.
6. **`_send_frame_cmd()` logs when there is no command channel** instead of returning silently —
   a silent return left the combo advertising a mode the firmware had never been told about.
7. **The live mode chooses the CSV header** of a live recording (`toggle_save()`), not the
   requested one: an `$M4` header over `$M3` rows mislabels every column.

**Methods:** `_update_frame_button()`, `_on_frame_mode_combo_changed()`, `_send_frame_cmd()`,
`_sync_frame_mode_live()`.

**Known gap:** the reconciliation runs in the render tick, which early-returns while the display
is frozen (`_render_pending`), so a mismatch is not corrected while FREEZE DISPLAY is on. Same
limitation as the §6.3.1 mirrors.

### 6.6 Throttle rates

All rates relative to the render timer tick (~50 ms = ~20 Hz):

| Constant | Value | Applies to |
|----------|-------|-----------|
| `_PPGPLOTS_REFRESH_EVERY` | 1 | PPGPlotsWindow, PPGSignalsWindow, AlgoResultsWindow (20 Hz) |
| `_SUBWIN_REFRESH_EVERY` | 2 | SpO2Lab, HR3Lab, HR2Lab (10 Hz; HR3Lab and HR2Lab redraw only when a window arrived or was lost, or the time plots are due to move: twice a second, §7.12, §7.12b) |
| `_SPOST_REFRESH_EVERY` | 2 | SpO2TestWindow (10 Hz) |
| `_HR1TEST_REFRESH_EVERY` | 2 | HR1TestWindow (10 Hz) |
| `_HR2TEST_REFRESH_EVERY` | 2 | HR2TestWindow (10 Hz) |
| `_HR3TEST_REFRESH_EVERY` | 2 | HR3TestWindow (10 Hz) |
| `_PILAB_REFRESH_EVERY` | 2 | PILabWindow (10 Hz) |
| `_XYLAB_REFRESH_EVERY` | 2 | XYLabWindow (10 Hz) |

Serial console lines are appended every `_process_frames_tick()` cycle (no throttle; batched in `_console_lines`).

---

## 7. Subwindows

All subwindows are `QWidget` or `QMainWindow` (non-modal), independently resizable.
Each has its geometry persisted in `pulsenest_lab.ini`. Toggle buttons in the sidebar
open/close them; closing a window unticks the sidebar button.
All windows are created with `parent=None` so they appear as independent windows in Alt-Tab.

Every interactive control must have a tooltip built with `_make_tooltip(name, text)`:
purple background (`#5500AA`), bold gold name on first line, light grey description.

### 7.1 PPGPlotsWindow — "PPG Plots"

Detached window with 6 stacked plots, linked X axes:
1. IR raw + IR_Amb + IR_Sub (3 curves, toggleable via checkboxes)
2. RED raw + RED_Amb + RED_Sub (3 curves, toggleable)
3. PPGdisp (display-ready filtered signal). **Y axis from the board's `ppgdisp_mode` (v1.105):** fixed at [−1.05, 1.05] with the mode in the title in NORM / NORM_PI, where the axis is the frame the HMI gets and autoscale would hide the clamp and NORM_PI's shrinking; autoscale in NO_NORM (`_apply_ppgdisp_axis`, `set_ppgdisp_mode()`, pushed by `_apply_ppgdisp_mode()` on every `$LCFG` change and when the window opens)
4. SpO2 [%] — title: SpO2, SQI, R and r (`$M4` R_METHOD2_REG_CORR, v1.91)
5. HR1 [bpm] (peak detection) + HR2 [bpm] (autocorrelation) + HR3 [bpm] (FFT+HPS)
6. (additional HR comparison row)

Checkboxes for each curve's visibility persisted in .ini.
IR-first row ordering mirrors SIGNAL STATS.

**Window duration and PAUSE (v1.110).** The sidebar carries the same `Window (s)` spin (1–`SIG_MAX_S`,
default `SIG_DEFAULT_S`, persisted as `PPGPlotsWindow/window_s`) and `PAUSE`/`CONTINUE` button as
PPG SIGNALS. Each of the 11 curves has its own rolling buffer of `SIG_BUF_LEN` samples, filled by
the sample-counter diff; the duration is converted with the board's rate (`_sig_window_samples()`);
the curves are downsampled at draw time only. Paused: the curves freeze, the buffers keep filling
and the SpO2 / HR titles keep showing the live values. Cleared on a stream discontinuity.

### 7.2 PPGSignalsWindow — "PPG SIGNALS"

Focused view on the 6 raw/subtracted ADC channels (IR, RED, IR_Amb, RED_Amb, IR_Sub, RED_Sub).
IR-first ordering. Stacked plots with linked X axes. The PPG_DISP plot follows the board's
`ppgdisp_mode` like §7.1 item 3 (v1.105).

### 7.3 AlgoResultsWindow — "ALGO RESULTS"

Focused view on algorithm outputs: SpO2, SpO2_SQI, SpO2_R, PI, HR1/HR2/HR3 with SQI. The SpO2
title also shows r (`$M4` R_METHOD2_REG_CORR, v1.91), so a withheld SpO2 can be read against its gate.
No parameter controls — purely observational.

### 7.4 SerialComWindow — "Serial COM"

Monospace (`Consolas`) scrolling text area. Shows every line received from serial
(raw, before parsing). Lines starting with `#` and data frames both shown.
Pause button stops auto-scroll while new lines are still received.

### 7.5 UdpComWindow — "UDP COM"

Equivalent of SerialComWindow for the WiFi/UDP transport.
Shows every raw frame received via UDP from the **active board** (§4.8). The top bar starts with the
header label (`UDP_HEADER`): the two PC-side columns and every field of the `$M4` frame in order,
`FrameMode … CH_MASKS,RF1,RF2,R_METHOD2_REG_CORR,SPO2_HOLD_REASON` (fields 34-36 were missing from both COM headers until v1.92; field 37 since v1.102).
The label is clipped at the window width, so (v1.92) its text is selectable by mouse, its tooltip
lists every column numbered with the `$M4` field index (FrameMode = 0, as the parser counts), and
**COPY HEADER** puts the complete line on the clipboard (the button reads COPIED for 1.5 s).

**v1.44.** Every `UDP_NET_SUMMARY_S` (10 s) one host-generated `# NET …` line per board seen on the
data port — active or not — with its identity, state and network counters (format in §4.8).

**v1.52 — view modes.** The active board sends ~500 data frames/s, so appending every one of them
made the console one second of history: a `# NET`, a `$CFG` or a `$ERR` was pushed out of sight
before it could be read. A `VIEW` combo in the top bar selects where the data line goes; the choice
is kept in `UdpComWindow/view_mode` and restored between sessions.

| Mode | Data line | Console | Cap |
|---|---|---|---|
| `LIVE + EVENTS` (default) | fixed field between the header and the console, rewritten once per drain tick (5 Hz) | events only | 2000 blocks |
| `LIVE AT BOTTOM` | the console's last block, rewritten in place; events inserted above it | events + the live row | 2000 blocks |
| `SCROLL` | appended like every other line (behaviour before v1.52) | everything | 500 blocks |

- A batch is split by `_is_data_line()`: `<timestamp>,<df_us>,$M…` is a data frame, anything else
  (`$TIMING`, `# …`, `$ERR`) is an event and always reaches the console, so the record loses nothing.
- In the LIVE modes only the **last** data frame of each batch is displayed: the intermediate ones
  are never read at that rate, and the window costs one Qt operation per tick instead of ~100.
- `PAUSE` freezes the live line as well as the console.
- In `LIVE + EVENTS` the live line carries the header's font and padding, so the fields sit under
  their column names while neither is scrolled horizontally.

**v1.53.** `$TASK` and `$TASKS_END` are echoed to the console like `$TIMING`: the library emits the
three together every 5 s and only `$TIMING` was shown, which read as if the board sent nothing
else. They still feed the ESP32 TIMING window from the ACTIVE board only.

### 7.6 SpO2LabWindow — "SPO2LAB — Calibration"

Purpose: calibrate SpO2 probe coefficients (A, B) by regression over reference points.
Legacy: `SpO2LocalCalc` (§5.1) mirrors the EMA-based R-METHOD-1 of lib ≤ v0.99 on `LED1_SUB`;
the current mirror is SPO2TEST (§5.2, §7.7). Since v1.88 it is at least fed the AFE rate
(`PPGMonitor.afe_fs()`) instead of a nominal 50 Hz, so its τ are the seconds they claim.

Layout: left 4 plots (rolling 60 s) + right control panel.

**Plots (left):**
1. SpO2 fw + SpO2 py [%]
2. R ratio fw + R ratio py
3. DC IR + DC RED (ADC counts)
4. RMS AC IR + RMS AC RED

**Right panel:**
- Sensor metadata fields (probe model, lot, reference device, operator, notes)
- Reference SpO2 spinbox (spin_spo2_ref)
- [ADD POINT] — appends current mean R and reference SpO2 to calibration table
- Calibration table: index, SpO2_ref, R_fw_mean, R_local_mean
- Regression result display: A, B, R² (computed live on each ADD POINT)
- [EXPORT CSV] — saves calibration table + regression to `spo2_cal_*.csv`
- [CLEAR] — resets calibration table

### 7.7 SpO2TestWindow — "SPO2TEST"

Purpose: verify that the Python replica of the firmware's SpO2 and PI (`SpO2TestCalc`, §5.2,
lib v0.102 since v1.86) matches the board's output in real time, and explore the parameters.

Layout: left 6 stacked plots (X linked) + right parameter/values panel.

**Plots (v1.86):**
1. SpO2 fw (green) + SpO2 py (yellow)
2. Delta SpO2 (fw − py)
3. R fw + R py (R-METHOD-2)
4. r fw + r py — the regression correlation (firmware: `$M4` R_METHOD2_REG_CORR, field 36, shown since v1.91;
   NaN under R-METHOD-1 and before the window is full), with the `r_method2_reg_corr_min` gate as a dashed line
5. PI fw + PI py (%) — the firmware's PI travels in `$M4`, so the PI window is verified too
6. SQI fw + SQI py

The DC and RMS-AC plots of the EMA-era mirror are gone: R-METHOD-2 has no per-channel AC, and the
DC of each channel stays in the value table (ppm).

**Right panel:** six spinboxes — SpO2 a, SpO2 b, DC τ, SpO2 window, PI window, r min (the
library's runtime parameters, §5.2; the windows are limited to 2–12 s like the library) —,
[RESET TO DEFAULTS], a **pulse gate (HR3)** tick box (v1.102; lib v0.110 `spo2_pulse_gate_enable`,
on by default: the mirror gates on the board's HR3 validity read from the frame — the value of the
previous frame, as the board's SpO2 sees it — so it gates on the same input as the board), the
current-values table (SpO2, R, r, PI, SQI, **hold reason 0–7**, DC IR, DC RED; firmware / Python /
delta, the delta green or red against a per-row threshold: SpO2 1 point, R 0.05, r 0.01, PI 0.1 %,
hold reason exact) and a rate line: `fs 500 Hz · block 50 smp → 10 Hz · SpO2 window 60 blk · PI window
60 blk`, so a wrong rate is visible at a glance. Any parameter off its default turns the toolbar
indicator to CUSTOM PARAMS; a change resets the mirror and clears the buffers.

**Rate.** The mirror runs at the AFE rate the samples arrive at: live, the `sr` of the last
`$CFG` (exact), else the timestamp step of the batch snapped to an integer Hz; offline, the median
timestamp step of the file. **Live data path (v1.96):** the window is fed every `$M4` frame of
the tick from the frame loop, **before the lab's decimation** (`spin_decim`), like HR1TEST — a
per-tick list of (counter, ts, OT_LED1, OT_LED2, ProbeState, SpO2, R, SQI, PI, r) handed to
`update_algorithms(rows)`. From v1.86 to v1.95 it read the `data_*` deques, which are filled
after the decimation: 50 Hz samples with fs = 500, so every time constant was 10× too long in
real time (windows 60 s, 50 s to the first value, band-pass 0.05–0.5 Hz; the yellow curves
appeared ~50 s after opening). The offline verification of v1.86/v1.88 was done on 500 Hz CSVs,
where there is no decimation, which is why it did not show. Until v1.85 it was fed a nominal 50 Hz (§5.2, History). The live
rolling buffer holds 60 s at 500 Hz.

**Requires frame mode `$M4`** — feeds on `OT_LED1`/`OT_LED2`, `PI` and `ProbeState`, none of
which travel in `$M1`/`$M2`/`$M3`. Live mode shows a status-bar warning when the active mode is
not `$M4`. [LOAD CSV] only accepts `$M4` rows — a file with no `$M4` samples raises a clear error
instead of silently reprocessing stale/zero data. [EXPORT CSV] writes the comparison (§8).

### 7.8 HR1TestWindow — "HR1TEST"

Purpose: verify Python HR1 replica matches firmware output.

Layout: left 4 plots + RR distribution + right panel.

**Plots:**
1. Signal chain: raw OT_LED1 → DC-removed → LP-filtered
2. HR1 fw (green) + HR1 py (yellow)
3. Delta HR1
4. HR1 SQI fw + py

**Bar chart:** RR interval distribution (last N beats).

**Right panel:** parameter spinboxes, current-values table, [EXPORT CSV], [LOAD CSV].

**EXPERIMENT (OT-domain input):** requires frame mode `$M4` — the full-rate (500 Hz,
pre-decimation) live feed listens for `$M4` frames (`OT_LED1` field) instead of `$M1`, which
never carries it. Status-bar warning shown when not in `$M4`. [LOAD CSV] only accepts `$M4`
rows.

### 7.9 HR2TestWindow — "HR2TEST"

Purpose: verify Python HR2 replica matches firmware output.

Layout: left 4 plots + right panel.

**Plots:**
1. Autocorrelation curve (current window) with detected peak marker
2. Bandpass-filtered signal (0.5–5 Hz decimated)
3. HR2 fw (green) + HR2 py (yellow)
4. HR2 SQI fw + py

**Right panel:** BPF low/high, Buf len, Max lag (the lag cap), Update N, Min lag, Min corr,
current-values table, [EXPORT CSV], [LOAD CSV]. The window feeds `HR2TestCalc` itself from
`PPGMonitor._process_frames_tick()` at `PPGMonitor.afe_fs()` (v1.88; a nominal 50 Hz before) —
since v1.97 as a per-tick list of `$M4` frames taken before the lab's decimation
(`update_algorithms(rows)`), like SPO2TEST (§7.7): until v1.96 the deques it read were already
decimated by `spin_decim`, so the mirror ran 10× slow in real time.

**EXPERIMENT (OT-domain input):** requires frame mode `$M4` — feeds on `OT_LED1`, not in
`$M1`/`$M3`. Status-bar warning shown when not in `$M4`. [LOAD CSV] only accepts `$M4` rows.

### 7.10 HR3TestWindow — "HR3TEST"

Purpose: verify Python HR3 (FFT+HPS) replica matches firmware output.

Layout: left 4 plots + right panel.

**Plots:**
1. FFT magnitude + HPS spectrum with detected peak marker
2. LP-filtered decimated signal — since v1.101 a rolling 60 s history of every decimated sample
   (`HR3TestCalc.hist_filtered`, 3000 points at 50 Hz) drawn on the HR/SQI time axis (X linked),
   not the 10.24 s FFT snapshot with an axis of its own; the title still names the FFT buffer and
   says "buffer N/512 — filling" after a reset
3. HR3 fw (green) + HR3 py (yellow)
4. HR3 SQI fw + py

**Right panel:** LP cutoff (`hr3_f_high_hz`), Buffer length, Update every N — the library's
parameters (v1.88: BP low and HPS harmonics removed, see §5.5) —, current-values table,
[EXPORT CSV], [LOAD CSV]. `PPGMonitor._process_frames_tick()` feeds `hr3test_calc` per sample at
`PPGMonitor.afe_fs()` — from the frame loop before the lab's decimation since v1.97 (until v1.96
from the post-decimation parse block: 10× slow in real time); the window reads its outputs in
`update_plots()`.

**EXPERIMENT (OT-domain input):** requires frame mode `$M4` — feeds on `OT_LED1`, not in
`$M1`/`$M3`. Status-bar warning shown when not in `$M4`. [LOAD CSV] only accepts `$M4` rows.

### 5.6 PICalc

Configurable 3-step Perfusion Index pipeline. Not a firmware replica — it is an investigation
tool to evaluate different estimator strategies.

See full description in §7.11 (PILabWindow).

---

### 7.11 PILabWindow — "PILAB"

Purpose: investigate the Perfusion Index (PI) computation pipeline by comparing two
independently configured PI estimators side by side on live or recorded data.

#### PICalc — configurable 3-step PI pipeline (class)

`PICalc` implements a configurable pipeline for computing PI from `OT_LED1` / `OT_LED2` samples
(optical transmittance [A/A], gain-invariant), the input the library's SpO2/PI/HR use (v1.76; it
was `led1_sub` / `led2_sub` before, see the changelog). Live, PILAB is fed only in `$M4`, the only
frame that carries OT, from the frame loop before the lab's decimation (v1.97; until v1.96 from
the post-decimation parse block, 10× slow in real time); offline, [LOAD CSV] needs the `OT_LED1` /
`OT_LED2` columns (`FW_OT_LED1` /
`FW_OT_LED2` in the older lab format).
The PI denominator is guarded only against division by zero (`dc_norm > 0`, else PI = 0).

**Pipeline steps:**

| Step | Role | Methods |
|------|------|---------|
| STEP1 — DC subtraction | Removes baseline to isolate AC component | S1_EMA (EMA τ_sub), S1_BPF (the library's one-biquad Butterworth band-pass, precharged — v1.81), S1_NONE (pass-through) |
| STEP2 — AC estimator | Estimates pulse amplitude | S2_EMA_RMS (EMA of x², τ_ac), S2_WIN_RMS (windowed RMS), S2_PEAKPK ((max−min)/2), S2_SPECTRAL (FFT energy at f_HR±Δ), S2_HARMONICS (FFT energy sum at n·f_HR), S2_DOLS (v1.81: regression on derivatives — R = EMA(dx·dy)/EMA(dx²), τ_ac, of x = STEP1/STEP3 per channel; a joint estimator, so ac_amp/PI are 2.1's; `corr_dols` = its r) |
| STEP3 — DC denominator | Estimates DC for the PI denominator (independent of STEP1) | S3_EMA (EMA τ_norm), S3_LPF (Butterworth LPF), S3_WIN_MEAN (windowed mean) |

**Output:** `PI_ir = AC_ir / DC_ir × 100 %`, `PI_red = AC_red / DC_red × 100 %`, `R = PI_red / PI_ir`.

**Firmware M1 defaults (Instance A):** STEP1 = S1_EMA τ_sub=2 s; STEP2 = S2_EMA_RMS τ_ac=6 s (ISO 80601-2-61:2026 JJ.2 d); STEP3 = S3_EMA τ_norm=2 s. The EMA DCs start at the first sample after a reset, as the library's `EmaChannel` (v1.81), so A equals the library's R from the first sample (checked: ≤ 1·10⁻³ over 215 797 samples of SUBJ08 1142 p01).

**[R CANDIDATE] preset (v1.81):** loads `R_METHOD_CAND_DOLS` = `R-METHOD-CAND-1.2(0.5-5Hz)/2.6(6s)/3.1(2s)` — STEP1 band-pass 0.5–5 Hz, STEP2 2.6 τ_ac 6 s, STEP3 EMA τ_norm 2 s — the candidate `tools/offline_runner` v0.23 computes as `R_CAND`; equal to it within 2·10⁻⁴ on the same file. SpO2 B still uses the `$CFG` R curve, fitted with another R method: compare R, not SpO2. Why this candidate: library rationale §9.

`reconfigure(fs)` recalculates EMA alphas and filter coefficients from current parameters and resets state.
`update(ir, red, fs)` processes one sample; calls `reconfigure` lazily if `fs` changed.
`reset()` clears all accumulators without touching configuration.

#### PILabWindow layout

```
┌──────────────────────────────────────────────────────────┐
│ LEFT (6 stacked plots, X linked)  │ RIGHT panel          │
│                                   │ [LOAD CSV][LIVE]     │
│ Plot 1: AC waveform A/B           │ [PAUSE]          [?] │
│ Plot 2: AC amplitude A/B          │ ┌─────────┬───────┐  │
│ Plot 3: OT_LED1 + DC denom. A/B   │ │Instance │Inst.  │  │
│ Plot 4: PI_ir [%] A/B             │ │A(orange)│B(blue)│  │
│ Plot 5: R = PI_red/PI_ir A/B      │ │ STEP1   │ STEP1 │  │
│ Plot 6: SpO2 [%] A/B              │ │         │       │  │
│                                   │ │ STEP2   │ STEP2 │  │
│                                   │ │ STEP3   │ STEP3 │  │
│                                   │ └─────────┴───────┘  │
│                                   │ Value table 8×2      │
└──────────────────────────────────────────────────────────┘
```

**Names (v1.74, Alex chose "option A").** Each quantity is named for what it is, and its stage is
said beside it on screen. Per channel (`_ir` / `_red`):

| Name | What it is | Stage |
|---|---|---|
| `ac_wave` | AC **waveform**, sample by sample | STEP1 "AC waveform extraction" |
| `dc_base` | the baseline STEP1 subtracts to get `ac_wave` | STEP1 |
| `ac_amp` | AC **amplitude** (RMS, peak-to-peak or spectral, per method) | STEP2 "AC amplitude estimator" |
| `dc_norm` | the DC that normalises it — the PI denominator | STEP3 "DC denominator" |

`PI = ac_amp / dc_norm × 100`, `R = PI_red / PI_ir`. They replace `ac_t` / `ac_r` / `dc_sub` / `dc_r`,
whose one-letter suffixes had to be deduced. The same base/norm split is still pending in the
library, where one EMA mean serves both (`project_spo2_dc_split_task`).

**Plots:**
1. AC waveform (`ac_wave`, STEP1) for A (orange) and B (blue) — the pulse shape STEP1 leaves for
   STEP2 to measure (since 2026-06-15; it showed the baseline before). No raw input trace since
   v1.73: on the same axis it flattened the zero-mean waveform. Legend: "A" / "B".
2. AC amplitude (`ac_amp`, STEP2) for A and B — compares estimator magnitude. Legend: "A" / "B".
3. DC denominator (`dc_norm_ir`, STEP3) for A and B over the raw `OT_LED1` (grey) — how closely
   each DC estimator follows the baseline and how far it lags after a step (gain change, movement),
   while PI and R are biased (v1.74, Alex). The grey trace belongs here, on the DC's own scale; A and B
   1 % apart still look like one line — if that proves too coarse, the next step is to plot
   (dc_norm_A − dc_norm_B) / dc_norm_B in %. Legend: "OT_LED1" / "A" / "B".
   Plots 1–3 and the `ac_amp` / `dc_norm` rows of the value table show OT quantities in **ppm**
   (`_PPM` = 1e6, display only; `PICalc` works in A/A).
4. PI_ir [%] for A and B — final PI result (ac_amp / dc_norm × 100).
5. R ratio for A and B — modulation ratio entering SpO2 formula.
6. SpO2 [%] for A and B — spo2_r_curve_a − spo2_r_curve_b × R, the R curve synced from the firmware `$CFG`
   (`spo2_r_curve_a/b` from fw 0.16, `spo2a/b` before).

**Config columns A / B:** always visible side by side (not tabs). Each column has an independent
`_make_config_tab()` panel with STEP1/2/3 method combo + associated parameter spinboxes + [APPLY] button.
Section headers: "STEP1: AC waveform extraction", "STEP2: AC amplitude estimator", "STEP3: DC
denominator". Font sizes: combos/spins 17 px, form labels 17 px.
**Unapplied parameters are red (v1.74, Alex).** A control whose shown value is not the one its
instance runs with gets a red background (`#7A1C1C`, the `dirty` property + `_PILAB_DIRTY_QSS`)
until APPLY or FIRMWARE PRESET. It compares against the snapshot `_apply_config()` takes, so
setting a value back to the applied one clears it; a disabled parameter (another method selected)
still shows red if it changed, because APPLY will send it. At startup the restored `.ini` values are
applied, so the window opens with nothing red.

**Value table:** 8 rows × 2 cols (A / B). Font 24 px data, 20 px headers. Rows: ac_amp_red,
dc_norm_red, ac_amp_ir, dc_norm_ir, PI_red [%], PI_ir [%], R, SpO2 [%] — the code names, because the
row tooltips use them in the formulas (PI_ir = ac_amp_ir / dc_norm_ir × 100).

**Settings are saved on APPLY / FIRMWARE PRESET (v1.74).** Each apply writes that instance's
**applied** values to `PILabWindow/<A|B>/<key>` (keys = `_CFG_KEYS`, unchanged from before, so old
`.ini` files restore). `closeEvent` keeps only the geometry. Before, the values were written only in
`closeEvent`, so a forced stop (a relaunch, a crash, a hook killing Python) lost them — Alex noticed
they were not being kept — and a clean close saved the values *shown*, so a red, never-applied value
was silently applied at the next opening.

**Help button `?`:** opens a `QDialog` with HTML explaining the names, the six plots and the pipeline.

**Feed architecture:**
- `feed_sample(ir, red, fs, ts_us)` — called per sample in `_process_frames_tick()`.
- `update_plots()` — called from render tick every `_PILAB_REFRESH_EVERY` ticks (10 Hz).

**Offline mode:** [LOAD CSV] replays a whole capture through both pipelines **at the rate the file
declares** (v1.80), read by the module-level `_read_capture_ot(path)` → `OfflineCapture(ir, red, t,
fs, fmt, restarts, gaps, dropped)`, which has no Qt in it:
- **v0.4** (`# format=incunest_csv/1`): `OT_LED1`/`OT_LED2`; rate = `afe_prf_hz` of the `# @row N
  afe:` records (two different values in one file is an error); time = row / rate (v0.4 has no time
  column); `# @row N event: board restarted` rows reset both estimators, as a live stream
  discontinuity does; `# @row N gap:` records are counted and reported, not filled.
- **older lab format**: `FW_OT_LED1`/`FW_OT_LED2` + `FW_Ts_us`; rate = median timestamp step snapped
  to 500/250/100/50 Hz, as HR1TEST does; time = the timestamps; rows outside `$M4` (OT = −1) are
  skipped; `# event @row N: stream discontinuity` resets the estimators.
- No rate in the file is an error, never an assumed rate.

The plot buffers hold the **whole recording** offline (`_new_buffers(None)`; live they roll at
`_BUF_LEN` = 3000) and the six plots decimate to the pixel (`setDownsampling(auto, 'peak')` +
`setClipToView`), so a 9-minute 500 Hz capture (266 000 samples) replays in ~1.4 s and draws whole.
Offline data is static: `update_plots()` (the render tick) returns at once and `_run_offline()` draws
once. Applying a configuration offline replays the file again with it. The status bar gives samples,
rate, duration, format and any restarts/gaps/skipped rows.
[LIVE] switches back to live mode. [PAUSE] freezes plots without stopping collection.

**Integration:** PILAB button is in the **LAB group** of the sidebar (alongside HR2LAB, HR3LAB, SPO2LAB).

### 7.12 HR3LabWindow — "HR3LAB"

**v1.112 (rewritten).** The methods of analysis family 3 side by side, live, on the same HR3
window: `HR3_HPS` (today's HR3), `HR3_SAC` (spectral autocorrelation) and `HR3_CEP` (cepstrum) —
the three measured against the ward monitor's ECG in `docs/hr3_methods_20261114.md`. For what
stored captures cannot show: probe placement, motion, low perfusion. Sidebar button in the LAB
group. Requires frame mode `$M4` (runs on `OT_LED1`).

The calculation is `HR3LabCalc` (§5.5), which calls `pulsenest.hr_bench` on each window: the window
shows what the bench measured, with the bench's parameters. **No parameter can be edited** —
purely observational.

Layout, top to bottom (one `GraphicsLayoutWidget`; the third row is a nested layout so the three
methods get equal widths):

| Zone | Content |
|---|---|
| Bar | `PROBE` (probe state of the last sample fed), `PI` (the board's, `PPGMonitor.data_pi`), PAUSE / RESUME (key `P`) |
| SPECTRUM | Power spectrum of the window in dB below the maximum of the 0.49–15 Hz band, 0–15 Hz. Three rows of ticks, one per method in its colour, at n × the rate it reads: **the comb each method claims**. A right rate puts its ticks on the peaks; a rate read at one third puts two ticks out of three between them. Dashed line at −40 dB: the floor of `HR3_CEP` |
| LOCAL CONTRAST | The sequence `HR3_SAC` reads (0..30 dB), on the same frequency axis (X linked; the spectrum shows no tick values of its own) |
| `HR3_HPS` | Header: rate, SQI. Plot: the harmonic product against rate (bpm), normalised to its maximum inside the search band |
| `HR3_SAC` | Header: rate, rho, comb purity. Plot: rho against the lag along frequency read as a rate (bpm), dashed line at rho 0.5 |
| `HR3_CEP` | Header: rate, peak/RMS. Plot: the cepstrum against quefrency (s), normalised to its maximum inside the search range |
| RATES | The three rates, one point per window, and the board's HR1 and HR2 of the same frame as thin lines, over the last 120 s (X = seconds before the last sample fed), 0–280 bpm. A method with no value leaves a gap |
| QUALITY | `HR3_HPS`'s SQI, `HR3_SAC`'s rho and the comb purity over the same 120 s (X linked), with dashed lines at rho 0.5 and purity 0.3: the validity rule of 2026-11-12, drawn as a reference, nothing is gated |
| Info line | The fixed parameters, read from `hr_bench`: window, search band, contrast margin and cap, pick rule, cepstrum floor, tooth width. While the window is filling it shows the percentage |

Conventions of the three method plots: the search band (27–263 bpm, or its quefrency range) is
shaded; the chosen value is a yellow vertical line, hidden when the method gives none; a curve
normalised to its in-band maximum is drawn up to 1.2, so what stands above the band's maximum
outside the band leaves the view by the top. Colours: `HR3_HPS` cyan (HR3's colour in the lab),
`HR3_SAC` magenta, `HR3_CEP` orange, HR1 yellow, HR2 red, comb purity white.

**Titles.** Each plot's title carries its legend (the names in the colour of their traces), so
there are no legend boxes over the data; the method headers are two lines. Titles are short on
purpose: a pyqtgraph title is a layout item with a minimum width, and on a 192 dpi screen a long
one makes the graphics layout wider than the window, which cuts off the right edge — the newest
data. `_set_title()` also gives the title row the height its text needs (pyqtgraph fixes it at
30 px, one line at 96 dpi). The explanation of each view is the tooltip of its title.

**Data path.** `feed_sample(ot_led1, fs, probe_state, sample_counter, hr1, hr2)` from the frame
loop, per `$M4` sample at the AFE rate and only while the window is open (fields 31, 22, 14 and 16);
`$M1`–`$M3` frames feed 0 with the frame's probe state, as HR3TEST. `update_plots(data_pi)` from the
render tick at 10 Hz redraws only when `HR3LabCalc.revision` changed or the time plots are due to
move (0.5 s of fed signal): the curves change twice a second at most. PAUSE freezes the picture,
zoom and pan included; the methods keep running, so RESUME shows the present with its history.
`on_stream_discontinuity()` restarts the front end and the history.

**Cost** (measured on the session of §5.5 through the frame loop, 20 ms ticks of 10 frames): a
drain tick 0.17 ms (median), 4.1 ms when a window is due (max 7.8 ms); a redraw 3.9 ms (max 7.4 ms),
160 in 90 s. PYTHON TIMING shows them as `algo_hr3lab` and `plot_hr3lab`.

**Verification:** `test_pulsenest/hr3lab_test.py`, offscreen, no board, hub, network or stored
capture — (1) `HR3LabCalc` fed sample by sample equals `hr_bench` in batch at every window of a
synthetic pulse with a stretch of probe not applied, and its `HR3_HPS` equals `HR3TestCalc`;
(2) the three methods read the pulse, a lost window leaves one break in the history; (3) the
window opened from the monitor is fed through `_process_frames_tick()` with `$M4` lines pushed
into the serial queue, draws once per new window, pauses, is refreshed by the monitor's render
tick with its two PYTHON TIMING rows filled, clears on probe off, restarts on a stream
discontinuity and closes. The look on screen was approved by Alex on 2026-11-14, from a second lab
instance started in the worktree beside his own (read-only through the hub, §4.11).

Until v1.111 the window drew `HRFFTCalc` (§5.5): the FFT spectrum with the HPS peak line, the
low-pass signal and an HR1/HR2/HR3 comparison. HR3TEST (§7.10) shows those on the library's chain.

### 7.12b HR2LabWindow — "HR2LAB"

**v1.113 (rewritten).** The methods of analysis family 2 side by side, live, on the same HR2
buffer: `HR2_ACF` (today's HR2), `HR2_MPM` (McLeod's NSDF) and `HR2_YIN` (YIN's CMND) — the three
measured against the ward monitor's ECG in `docs/hr2_methods_20261115.md`. The three curves come
from one sweep and are nearly the same; what differs is how each picks its lag, which the report
found decisive. Sidebar button in the LAB group. Requires frame mode `$M4` (runs on `OT_LED1`).
Built as HR3LAB (§7.12): the calculation is `HR2LabCalc` (§5.4), which calls `pulsenest.hr_bench`;
**no parameter can be edited**.

| Zone | Content |
|---|---|
| Bar | `PROBE`, `PI` (the board's), PAUSE / RESUME (key `P`) |
| BUFFER | The 6 s band-passed buffer the methods read (8 s before v1.114), normalised to its largest value, X = seconds with 0 at the newest sample. Three rows of ticks, one per method in its colour: **the beats its period implies**, laid back every period from the highest sample of the buffer's last period. A right rate puts a tick on every beat; a rate read at one half on every other beat |
| `HR2_ACF` | Header: rate, peak. Plot: the autocorrelation against lag (s), dashed line at 0.5 |
| `HR2_MPM` | Header: rate, clarity. Plot: the NSDF against lag, dashed line at clarity 0.5 |
| `HR2_YIN` | Header: rate, 1 − d'. Plot: the CMND against lag (0–2), dashed line at the threshold 0.6 |
| RATES | The three rates, one point per window, and the board's HR1 and HR3 of the same frame (the other two families) as thin lines, over the last 120 s, 0–280 bpm |
| QUALITY | The three quality indices over the same 120 s (X linked), dashed line at 0.5 |
| Info line | The fixed parameters, read from `hr_bench`; while the buffer is filling it shows the percentage |

Conventions of the three method plots: lags 0–2.32 s; the search range (the periods of 263 to
27 bpm) shaded; the chosen lag a yellow vertical line and its multiples yellow ticks at the top,
hidden when the method gives none. Colours: `HR2_ACF` red (HR2's colour in the lab), `HR2_MPM`
green, `HR2_YIN` blue, HR1 yellow, HR3 cyan. Titles carry their legend and get the height they
need (`HR3LabWindow._set_title`); the explanation of each view is the tooltip of its title.

**Data path.** `feed_sample(ot_led1, fs, probe_state, sample_counter, hr1, hr3)` from the frame
loop, per `$M4` sample at the AFE rate and only while the window is open (fields 31, 22, 14 and 18);
`$M1`–`$M3` frames feed 0 with the frame's probe state. `update_plots(data_pi)` from the render tick
at 10 Hz redraws only when `HR2LabCalc.revision` changed or the time plots are due to move.
PAUSE freezes the picture; the methods keep running. `on_stream_discontinuity()` restarts the front
end and the history.

**Cost:** about 0.6 ms per window (every 0.5 s) in the drain tick. PYTHON TIMING shows
`algo_hr2lab`, `plot_hr2lab` and `gap_hr2lab`.

**Verification:** `test_pulsenest/hr2lab_test.py`, offscreen, no board, hub, network or stored
capture — (1) `HR2LabCalc` fed sample by sample equals `hr_bench` in batch at every window of a
synthetic pulse with a stretch of probe not applied (rate, quality and lag of the three), and its
`HR2_ACF` equals `HR2TestCalc`; (2) the three read the pulse, a lost window leaves one break in the
history; (3) the window opened from the monitor is fed through `_process_frames_tick()`, draws
once per new window, marks the beats and the chosen lag, pauses, is refreshed by the render tick
with its PYTHON TIMING rows filled, clears on probe off, restarts on a stream discontinuity and
closes.

**History.** v1.36 renamed it from `HRLabWindow`. Until v1.112 it was a placeholder for filter
chain experiments: two signal plots fed on `PPG_DISP` and four empty ones, with estimators of its
own (`_estimate_hr_xcorr_v1`, `_estimate_hr_autocorr_v2`) that were not the library's chain.

### 7.13 LabCaptureWindow

Purpose: controlled capture with metadata for lab sessions.

**Controls:**
- Output directory (browse button)
- Filename prefix
- Pre-notes text area (written as `#`-comment lines at start of CSV)
- Post-notes text area (written as `#`-comment lines at end of CSV)
- Column selection checkboxes (subset of M1 fields, plus $M4-only fields added 2026-08-22:
  V_TIA_LED1/2/ALED1/2, I_PD_LED1/2/ALED1/2, OT_LED1/2, CH_MASKS, and RF1_OHM/RF2_OHM added
  2026-08-24 — all read "-1" outside $M4 mode)
- `RF1_OHM`/`RF2_OHM` are the one exception to "write the wire field verbatim": the frame's
  `RF1`/`RF2` (§4.2) carry a display string (`"500K"`), which a time-series/plotting tool
  can't read as a number. `_write_lab_capture_row()` converts it to ohms via `_RF_STR_TO_OHM`
  (a closed lookup mirroring `AFE4490RF`/`afeRFToStr()`, not a generic suffix parser) before
  writing the row — unrecognized strings (including our own "-1" fallback, or firmware's "?"
  for an invalid enum) fall through to "-1". Hence the `_OHM` suffix in the CSV column name,
  unlike the frame field itself
- Mode: continuous / timed (N samples)
- Progress bar, in **both units**: `37500 / 75000  (75 / 150 s)` when timed, `12750  (26 s)` when
  continuous (v1.56). The capture is controlled in samples, but the operator works in seconds:
  the perturbation protocol of a `MS100_PROBEPERT_*` capture is annotated in the notes as
  "~20 s: 1 press", and judging "is it time for the next press?" from a sample count means
  dividing by the rate in your head while your other hand is on the probe. Seconds are
  `count / fs` with `fs` read from the `sr` field of the `$CFG` of that capture and **frozen at
  start** (`_board_fs()`, falling back to `_NOMINAL_SR_HZ` = 500 when a build sends no `sr`), so
  the number shown can't shift mid-capture and matches the rate written in the file's own header
- [START] / [STOP]
- **Column profiles** (added 2026-09-05): two preset buttons that tick the checkboxes.
  *Data (raw only)* keeps the 10 columns that cannot be reconstructed later — `SmpCnt`, `Ts_us`,
  the four raw channels, `RF1_OHM`/`RF2_OHM`, plus `LED1_SUB`/`LED2_SUB` (derivable, but flagged
  mandatory since they are the offline runner's input). ~36 % of the file size: ~2.7 MB per 90 s
  against ~7.5 MB. *Witness (everything)* keeps all 35 columns; its purpose is not the data but
  the cross-check — it is the only way to verify that the offline runner reproduces what the
  firmware computed, so one per session suffices.
- **Read chip config automatically** checkbox (default ON, added 2026-09-05) — see below.
- **Disable HGAC during capture** checkbox (default OFF, added 2026-09-05) — see below.

**Output file:** `lab_capture_*.csv` in `CAPTURES_DIR`. All state persisted in .ini.

**Automatic configuration recording (2026-09-05).** The `#` header used to be whatever the
operator had left in the "Pre-capture notes" box, filled by pressing *Read chip config*, which
pastes a snapshot of that instant. The text persists between captures, so changing RF, ILED or PRF
without pressing the button again leaves a header confidently stating the *previous*
configuration. Verified case: the four `SUBJ01_RF100K/RF250k_20260823_*` captures all carry
`TIA=250K` in the header while the mean `LED1` amplitude (357 k/369 k against 932 k/914 k, ratio
2,54 ≈ 250 k/100 k) proves two were taken at 100 kΩ. **The header was the least reliable record in
the file, precisely because it looked like the most reliable one.**

With the checkbox on, `_begin_capture()` becomes a small state machine, because `$CFG?` is
answered asynchronously:

1. If *Disable HGAC* is also on, `$SET,hgac_enable,0` goes out **first** — otherwise the header
   would record a state about to change.
2. `$CFG?` is sent and `_pending_capture` holds the capture arguments. A 2.5 s `QTimer` guards it.
3. The reply reaches `_on_cfg_received()`, which starts the capture with that text as the header.
4. On STOP, `$CFG?` is sent again; the reply is compared against the opening one (ignoring its
   timestamp line) and written as a post-note saying whether the configuration **changed during
   the capture** — which is exactly what HGAC moving RF would do, and is invisible today.

Failure handling is deliberately asymmetric: **a missing reply at the start aborts the capture**
(for a verification set, no capture beats one of unknown provenance), while a missing reply at the
end still closes the file, noting `NOT READ` — the recorded samples must not be lost over a
metadata read. `_restore_hgac()` runs on every exit path: normal stop, timeout, abort, and
`closeEvent`.

Both checkboxes are disabled while capturing: they describe what the hardware was doing while the
file was written, so toggling them mid-capture would make the header a lie.

The header text itself is built by `_on_cfg_frame_received()` from the `$CFG` key-values, and its
last line reports provenance: `Firmware: PulseNest v<fw>   incunest_afe4490 v<lib>   build <hash>`.
A `?` in any of the three means the board runs a build older than 2026-09-05. Note that adding a
field to the frame is not enough on its own — the formatter drops anything it does not name, which
is exactly how the first flashed capture came out without its version line.

⚠️ **Freezing HGAC removes the only thing that corrects saturation.** With the checkbox on, nothing
lowers RF when the TIA hits the rail, and the whole file is clipped: the first test capture after
the OTA showed `LED1` and `LED2` pinned at 2 096 921 (21-bit full scale is 2 097 151) for every
sample, with RF=100K and ILED 49.8 mA. Settle the gain at a valid operating point and check it in
SIGNAL STATS **before** ticking the box. A clipped capture is not even usable for regression, since
it contains no signal.

**HGAC freeze.** HGAC changes RF mid-capture, injecting gain-change transients into the signal, and
PI/R carry a known bias while the EMAs settle afterwards. For characterisation captures the analog
chain must stay frozen or the algorithm's behaviour cannot be told apart from its reaction to a
gain change. Default OFF because for the RF-sweep captures of `CAPTURE_SET_SPEC.md` §3.5 H1,
observing that transient *is* the purpose. The forced state is written into the header, so a
capture without HGAC is never confused with one where HGAC merely did not act. Only a state known
to have been on is restored — restoring one that was never read would be a guess.

**Row filter (mandatory).** `_write_lab_capture_row()` writes a row **only** for data frames —
`$M1`, `$M2`, `$M3`, `$M4`. Any other line arriving on the stream (`$CFG` replies, `$ERR`, …) is
discarded and does not advance the sample counter. Without this filter the non-data fields get
indexed against the column spec and land in the file as a well-formed row of garbage (e.g.
`sr=500,numav=8,led1=49.80,…` with exactly as many fields as the header), which silently corrupts the
capture and makes CSV readers infer text columns. This is not hypothetical: it happened once the
HGAC-driven auto-`$CFG?` refresh was added, which injects `$CFG` replies into the stream *during* a
capture.

### 7.14 Esp32TimingWindow — "TIMING — CPU Budget & Load"

Purpose: display FreeRTOS algorithm timing stats from `$TIMING` / `$TASK` frames.

**Contents:**
- Table: mean and max µs per algorithm (HR1, HR2 FP, HR3 FP, SpO2, **SPI (6 frames)** — v1.51, lib ≥ v0.92, "—" from older firmware — full cycle, HR2 CMP, HR3 CMP)
- Stack free watermarks per task
- Task table: name, CPU%, stack words (from `$TASK` frames)

Updated on each received `$TIMING` + `$TASKS_END` batch.

### 7.15 PythonTimingWindow — "PYTHON TIMING"

Purpose: measure the execution time of the Python algorithm replicas running in the script.

**Contents:**
- Section A — Tick timers: `_process_frames_tick()` (serial+UDP drain) and `_refresh_plots_tick()` total.
- Per-algorithm mean/max µs: HR1TestCalc, HR2TestCalc, HR3TestCalc, SpO2LocalCalc.
- `algo_hr3lab` (v1.112): what `HR3LabCalc` spends on each HR3 window, once every 0.5 s, in the
  drain tick. The gap row `gap_hr3lab` reads `HR3LabWindow.calc.gap_count` ("—" with HR3LAB closed;
  until v1.111 it read the always-fed `hr3_calc`).
- `algo_hr2lab` (v1.113): the same for `HR2LabCalc` on each HR2 window; gap row `gap_hr2lab`.
- `algo_hr1lab` (v1.116): what `HR1LabCalc` spends on each 0.1 s block of its three chains; gap row
  `gap_hr1lab`.
- Updated every ~1 s. Useful for verifying the Python algorithms stay within the 20 ms budget.

### 7.16 HWConfigWindow — "HW CONFIG"

Purpose: view and change AFE4490 hardware parameters in real time via `$SET`/`$CFG` protocol.

**Contents:**
- LED1 / LED2 current DAC code + LED range selector (75/150 mA)
- Separate-gain enable toggle
- TIA gain (RF1/RF2) and feedback capacitor (CF1/CF2) per channel
- Stage-2 gain (RG1/RG2) and enable per channel
- Ambient DAC current (ambdac 0–10 µA)
- Sample rate and number of averages
- Raw timing registers t1–t28 with constraint checker
- [Read from chip ($CFG?)] — requests `$CFG?` from firmware
- [Set all] — sends `$SET` for every parameter in the window
- [Save to file] / [Load from file] — persist/restore configuration as CSV
- Status bar: shows last command sent and confirmation status

Controls are marked **dirty** (yellow border) when their value differs from the last `$CFG` received,
and **clean** (no border) after a matching `$CFG` confirms the change.

### 7.17 LIBConfigWindow — "LIB CONFIG"

Purpose: view and change RSQM / HGAC / SpO2 library parameters in real time via `$SET`/`$LCFG` protocol.

**Contents (RSQM group):**
- OT threshold (`rsqm_ot_thr`) — OT_HIGH vs APPLIED boundary [A/A]
- DISCONNECTED LED_sub threshold (`rsqm_disconn_led_sub_thr`) [ADC counts]
- DISCONNECTED I_PD threshold (`rsqm_disconn_i_pd_thr`) [nA displayed, A stored]
- Probe debounce (`rsqm_probe_state_min_s`) [s] — converted to samples from `fs` internally
- (RSQM's `signal_weak_std` and `ema_mean/var_tau_s` were removed with the estimator cleanup — lib v0.56/v0.57.)

**Contents (HGAC group, added 2026-08-09):** — see incunest_afe4490 §5.8
- HGAC (`hgac_enable`) — combo Disabled/Enabled (index 0/1 → $SET value); master enable (Disabled = HGAC never actuates)
- HIGH2 guard (`hgac_v_tia_high2`) [V] — fast-EMA guard threshold
- HIGH1 level ↑ (`hgac_v_tia_high1`) [V] — slow-EMA leveling upper
- LOW1 level ↓ (`hgac_v_tia_low1`) [V] — slow-EMA leveling lower
- Fast EMA τ (`hgac_ema_fast_tau_s`) [s] — guard estimator
- Slow EMA τ (`hgac_ema_slow_tau_s`) [s] — leveling estimator
- Ambient EMA τ (`hgac_ema_ambient_tau_s`) [s] — ALED estimator for the AMBIENT_HIGH alarm

**Contents (SpO2 / PI group, v1.83 / lib v0.100; windows v1.85 / lib v0.102):** — see incunest_afe4490 §5.1
- R method (`spo2_r_method`) — 1 = R-METHOD-1 (RMS ratio), 2 = R-METHOD-2 (regression on derivatives, default); the switch is immediate, and `$CFG` (re-emitted by the firmware on this `$SET`) shows `spo2_r_method_id` and whether the curve in force was fitted with it
- r gate (`spo2_r_method2_reg_corr_min`) — R-METHOD-2 only: SpO2 withheld while the regression's correlation r is below it (default 0.8, provisional; −1 = off)
- SpO2 window (`spo2_window_s`) [s] — the SpO2 averaging time, a true sliding window (lib v0.102); 2–12 s, default 6; the window is the warm-up and a change empties it
- PI window (`pi_window_s`) [s] — PI's averaging time, independent of SpO2's; 2–12 s, default 7 (lib v0.120; 6 before)

**Contents (PPG DISPLAY group, v1.105 / fw 0.30 / lib v0.117):** — see incunest_afe4490 §5.9
- mode (`ppgdisp_mode`) — combo NO_NORM / NORM / NORM_PI (index = library enum; the `$SET` carries the lower-case name). NO_NORM: the band-passed OT as before fw 0.30; NORM: [−1, 1] at constant amplitude (the ISO "normalized" lab mode); NORM_PI: NORM × A(PI), clamp at ±1 (the product mode). Changing it re-fixes the Y axis of the PPG plots
- rise (`ppgdisp_norm_rise_per_s`) [/s] — SLEW tracker, maximum growth of the frame per second as a fraction of its height; 0.05–5, default 0.5
- window (`ppgdisp_norm_win_s`) [s] — window of 100 ms block extrema the frame follows, also the warm-up; 0.2–5, default 1
- fall τ (`ppgdisp_norm_tau_s`) [s] — exponential fall of the frame; 0.2–10, default 1
- headroom (`ppgdisp_norm_headroom`) — the frame's extrema map to ±1/H, the clamp stays at ±1; 1–2, default 1.15
- PI_lo / PI_hi (`ppgdisp_norm_pi_lo` / `_hi`) [%] — NORM_PI's amplitude is 0.5 at or below PI_lo and 1 at or above PI_hi, logarithmic between; the display's own thresholds, not the SQI ramp's (lib v0.117); defaults 0.5 / 2
- The library validates the four tracker values as a set and the two PI thresholds as a pair; the firmware sends the siblings as they are and echoes what is in force, so a rejected value simply does not move

- [Read from chip ($LCFG?)] — requests `$LCFG?` from firmware
- [Set all] — sends `$SET` for `hgac_enable`, `ppgdisp_mode` and every RSQM, HGAC, SpO2 and PPG DISPLAY parameter in the window
- Status bar: shows last command sent and confirmation status

Controls are marked **dirty** (red text) when edited but not yet confirmed by firmware, and **clean** after a matching `$LCFG` arrives.

#### 7.16.1 ProbeState names (lib v0.90)

**v1.43.** The script mirrors the library's ProbeState rename/split: `PROBE_SATURATING` →
`PROBE_AMB_SATURATING` (3), and `PROBE_NOT_APPLIED` split into `PROBE_OT_HIGH` (1, value kept) and
`PROBE_ONLY_LED_SATURATING` (4, new). Updated everywhere the value is named: the ordinal constants of
`SpO2TestCalc`/`HR1Variant`/`HR2TestCalc`/`HR3TestCalc`, the OT MONITOR verdict, the HR1LAB context
bar, the AFE SWEEP TEST expected-state combo, the SIGNAL STATS tooltip and cell colours (new brown
for 4), and `experiments/probe_state_saturation_check.py`. Old captures keep their meaning: values 1 and 3
did not change.

#### 7.17.1 OT MONITOR (inside LIB CONFIG)

**v1.41.** Live readout of `OT_LED1`/`OT_LED2` in **ppm** (A/A x1e6), with the running min/max of
each channel and of their ratio, a RESET button per measurement condition, and a verdict line
showing what the firmware's v0.89 AND would decide right now plus the margin to `rsqm_ot_thr`.

Exists to calibrate `rsqm_ot_thr` by measurement rather than by trial. Two findings made it
necessary:

* `ot_led2` (RED) > `ot_led1` (IR) with the MS100, with a finger **and in air**. Air has no tissue
  to absorb differentially, so the ordering is a property of the hardware (LED efficiency x PD
  responsivity x geometry), not of the optical path. OT therefore carries a per-channel scale
  factor and a single shared threshold applies a different criterion to each channel.
* Because that factor is systematic, the v0.89 AND (`min(OT1, OT2) > thr`) is always decided by IR,
  just as the previous OR was always decided by RED.

**v1.42 — air reference and `OT_norm`.** `k2/k1` turned out to vary between **units of the same
probe model**: 1.350 on one, 0.716 on another, with the channel order inverted. So it is not a
system constant and no single `rsqm_ot_thr` can hold across probes — which is why raising the
threshold has twice failed to stick.

**SET AIR REF** stores the current OT of both channels as that probe's air value, and two extra
rows show `OT_norm = OT / OT_air` ∈ [0, 1] — a real tissue transmittance, with the per-channel and
per-unit scale factor divided out. Two probes with different raw OT collapse onto the same
`OT_norm` for the same attenuation, which is the property a threshold needs.

The reference is deliberately **not persisted**: a stale one from another probe would be worse than
none. `RESET min/max` does not clear it either — the reference characterises the probe, the extremes
characterise the condition. `OT_norm > 1` means the stored reference was not really air.

`current_ot_thr()` reads the threshold from the `rsqm_ot_thr` spin, so the verdict tracks a value
typed but not yet sent; before the first `$LCFG` the spin reads 0, and it falls back to the library
default (2.5e-4, lib v0.115) rather than claiming OT_HIGH for every possible OT.

Fed from the drain at the subwindow rate. Requires `$M4`: no other frame carries OT.

### 7.18 DiagnosticsWindow — "DIAGNOSTICS"

Purpose: run the AFE4490 hardware diagnostic test and display the result.

**Contents:**
- [Run Diagnostic] button — sends `$DIAG?` to firmware
- Decoded diagnostic register bits: LED driver status, TIA open/short, ambient ADC, etc.
- Raw hex value display

### 7.18 AFESweepTestWindow — "AFE SWEEP TEST"

Purpose: parametric sweep over AFE4490 hardware parameters to characterize the analog front-end.
Sends `$SET` commands, waits for settling, collects statistics, then moves to the next combination.

**Sweep parameters (all can be set to FIX or VAR min/mid/max, or None to skip):**

| Parameter | Range | Description |
|-----------|-------|-------------|
| LED1 mA | 0–255 (DAC code) | IR LED current |
| LED2 mA | 0–255 (DAC code) | RED LED current |
| RF1 / RF2 | 10K–1M (7 values) | TIA feedback resistor per channel |
| RG1 / RG2 | 0–12 dB (5 values) | Stage-2 gain per channel |
| AMBDAC | 0–10 µA (11 values) | Ambient cancellation current |

**Sweep Parameter grid columns:** `FIX` | `VAR min` | `VAR mid` | `VAR max`

Setting a spin to "None" removes that parameter from the sweep (fewer combinations).
Setting all VAR spins to "None" results in 0 combos (sweep cannot start).

The combo count is recalculated live on any spin change and shown in the Control area.

**Control area:**
- N samples spin: how many M1 frames to average per combination (default 20)
- Settling time spin: milliseconds to wait after `$SET` before collecting data (default 200 ms)
- [START SWEEP] / [STOP SWEEP] toggle
- Progress bar: current combo / total combos
- Status label: state machine status

**State machine:** IDLE → SETTLING (sends `$SET`, waits settling_ms) → MEASURING (collects N samples) → next combo or IDLE.

**Output file:** CSV path from the window's text field (default `afe_sweep_test.csv`; header written
only if the file does not exist). 92 columns, in order:
1. `probe_state_expected`, `probe_state_calculated`, `probe_state_check` (OK/NOT OK)
2. `label`, `datetime`, `LED1mA`, `LED2mA`, `RF1`, `RF2`, `RG1`, `RG2`, `ambdac_uA`, `n_samples`
3. For each of 6 signals (LED2, LED1, ALED2, ALED1, LED2_Sub, LED1_Sub), grouped by stat type:
   all `_mean`, then all `_min`, `_max`, `_pp`, `_std` (30 columns)
4. RSQM: `rsqi_ok_pct`, `diag_code_{mean,min,max}`, `probe_state_fw_{mean,min,max}`
5. `V_TIA_{LED1,LED2,ALED1,ALED2}_{mean,std,min,max}` [V] — per-sample values received
   from the `$M4` frame (firmware `_compute_analog_state()`), buffered during MEASURING
6. `I_PD_{LED1,LED2,ALED1,ALED2}_uA_{mean,std,min,max}` [µA] — same source, ×1e6
7. `I_PD_LED{1,2}_ALED{1,2}_diff_uA_{mean,std,min,max}` [µA] — per-sample LED−ALED difference
8. `OT_LED1`, `OT_LED2` — optical transmittance `(mean(I_PD_LED) − mean(I_PD_ALED)) / I_LED`
   [A/A, dimensionless], same formula as firmware `_rsqm_update()`; I_LED from the combo's
   LED mA value. Empty if I_PD buffers are empty (non-$M4 mode) or LED mA is not numeric.

#### _ComboSpin widget

All sweep-parameter spins use a custom `_ComboSpin` widget (QComboBox subclass) with a
QSpinBox-compatible API:

- `value()` → `currentIndex() - 1` (None item at index 0 returns -1; real items start at 0)
- `setValue(v)` → `setCurrentIndex(v + 1)`

This allows the same `_build_combos()` / `_apply_combo()` logic to treat `value() < 0` as "skip this parameter".

---

### 7.19 HR1LabWindow — "HR1LAB"

**v1.116 (rewritten).** The methods of analysis family 1 side by side, live or on a stored
session, every parameter editable: `HR1_THR` (the library's detector, what the board publishes as
HR1), `HR1_SSF` (qppg's slope sum with the values part 3 of the study chose, behind a 0.3 Hz
high-pass: the proposal for lib v0.123) and `HR1_TERMA` (Elgendi's two moving averages, the papers'
values). Built to decide v0.123 by looking, after the numbers of `docs/hr1_methods_20261116.md`:
where the detectors disagree and why. Sidebar button in ANALYSIS. The calculation is `HR1LabCalc`
(§5.3.4).

Layout: the plots on the left, top to bottom, X axes shared within each group, every plot with
the same left and right axis widths so the time axes line up; the parameter panel on the right.

| Zone | Content |
|---|---|
| Bar | `PROBE` and `PI` (live), `SOURCE` (live or the session's name), LOAD SESSION, LIVE, PAUSE (key `P`, live only) |
| `HR1_THR` | Its front-end output (grey), its threshold (yellow), its beats (dots on the signal: the interpolated crossings) |
| `HR1_SSF` | Its front-end output and its onsets; right axis: the slope sum (dim) and its threshold T1 (dashed steps) |
| `HR1_TERMA` | Its front-end output and its maxima; right axis: MA_peak (dim) and MA_beat + offset (dashed), on the squared positive signal, centred |
| RR | Every beat's RR as its rule receives it, per chain [ms]: a missed beat shows at twice the others, a beat counted twice as two points near half |
| RATES | Each chain's HR every 0.5 s where it publishes, and the board's HR1 (dashed yellow), HR2 (red) and HR3 (cyan). With the measured THR values and a board on v0.122, the board's HR1 lies on `HR1_THR` |
| QUALITY | Each chain's `hr1_sqi` |
| Info line | The rule, where the measured values come from, and in orange `EDITED:` every parameter that is not its measured value, with the measured one |
| Panel | One group per chain with a spin box per parameter (`HR1LabCalc.PARAMS`: label, range, step, unit, tooltip with the measured value), APPLY and MEASURED |

Chain headers: live, the rate published now and `hr1_sqi`; on a session, the share of the applied
time the chain published and its number of beats; "edited" in orange when a value differs.
Colours: `HR1_THR` yellow (HR1's colour in the lab), `HR1_SSF` green, `HR1_TERMA` blue.

**Live.** Fed `feed_sample(ot_led1, fs, probe_state, sample_counter, hr1, hr2, hr3)` from the
`$M4` path at the AFE rate (fields 31, 22, 14, 16, 18). The signal plots show the last 8 s, the
others the last 120 s, X = seconds before now. `update_plots(data_pi)` at 10 Hz redraws when a block
was computed or the clock moved 0.1 s; PAUSE freezes the picture, the chains keep running.
`on_stream_discontinuity()` restarts the clock and every trace.

**Session.** LOAD SESSION asks for a session folder (the board CSV parts `*_pNN.csv` of
`captures/sessions/SUBJxx/...`) and reads it as the bench does: `pulsenest.hr_bench.load_columns`
with the bench's cache (`captures/sessions/HR_BENCH_CACHE`), so the window shows what the study
measured. The lower plots show the whole session (X = seconds from the first row); a shaded region
on RATES is the stretch the signal plots show: drag it, or zoom the signal plots and it follows
(first 20 s of the first application). The live stream is ignored until LIVE.

**Parameters.** A value typed but not applied is red; APPLY runs that chain with the group's
values — live it starts over where it is, on a session it reruns the whole session — and an
applied value that is not the measured one is orange. MEASURED goes back to the measured values
and applies them. Refused with a message: an LP corner not well above the HP corner, `W1 ≥ W2`.
The values are not kept when the window closes: it always opens on the measured ones.

**Cost.** ~0.5 ms per 0.1 s block for the three chains (PYTHON TIMING `algo_hr1lab`, `gap_hr1lab`,
`plot_hr1lab`). A session of 70 s runs in ~50 ms; the plots decimate to the pixel.

**Verification:** `test_pulsenest/hr1lab_test.py` (49 checks), offscreen, no board, hub or stored
capture — (1) on a session with three applications each chain's beats equal `hr1_bench.detect()`
on every run and its rates every 0.5 s `apply_rule()`; fed live sample by sample it gives the same;
`HR1_THR` publishes what HR1TEST's mirror publishes; (2) an edit reruns that chain only, and
`edited()` names it; (3) the window opened from the monitor and fed through
`_process_frames_tick()` draws the three chains with their beats and traces, the board's three
rates, pauses, marks red / orange values, refuses `W1 ≥ W2`, goes back to the measured values,
fills its PYTHON TIMING rows, stops on probe off and restarts on a stream discontinuity; (4) a
synthetic session folder in the board's CSV format loads with the same beats as (1), is drawn
whole with the detail region, and LIVE goes back to the stream.

**History.** v1.34–v1.115: the HR1 variant bench — every class in `HR1_VARIANTS` (SPEC, BPF) as a
collapsible row with its own spin boxes and plots, MARK and SAVE LAST 30s, for provoking failures by
hand. Its variants went with the decision of 2026-11-16 (one front end for every HR1 method); HR1TEST
keeps the library's mirror, and the capture tools save the signal.

### 7.20 MultiCaptureWindow — "MULTI CAPTURE" (v1.46)

Records several boards at once, one CSV per board (§4.8 F3). Opened from the sidebar button
`MULTI CAPTURE *`.

Deliberately **not** a second LabCaptureWindow: no HGAC handling, no deferred start on a `$CFG`
reply, no interaction with the algorithm replicas. Its job is raw simultaneous acquisition.

| Control | Behaviour |
|---|---|
| Board table | one row per board the receiver has seen: tick box, board, MAC, serial (`$CFG` `serial=`, fw 0.29; `?` on older firmware), IP, state (colour-coded as in the SOURCE combo), rows written, and frames dropped by a full capture queue in red. Rebuilt only when the *set* of boards changes, so a tick the user has just made survives the 1 Hz refresh |
| Samples per board | rows per CSV, then stop by itself; 0 = continuous. Shows the equivalent duration at a nominal 500 Hz, labelled as nominal because each board's real rate is in its own `$CFG` |
| Filename prefix | files are `<prefix>_<board>_<MAC tail>_<timestamp>.csv` in `captures/`. The board and MAC are in the name because the CSVs of one run are only useful together and a capture whose board cannot be identified is unusable |
| Pre / post notes | written as `#` lines in **every** CSV of the run, the board's own identity line appended to the pre-notes |
| START / STOP | opens the writers and sends the frame mode to each board; the tick boxes, the sample count and the prefix are locked while recording |

While recording, the status line shows the slowest board's progress against the target and the
total rows written. Closing the window **stops a capture in progress** rather than abandoning
half-written files, and unchecks the sidebar button (parent `None`, as every subwindow — §7).

Persisted: `MultiCaptureWindow/geometry`, `/samples`, `/prefix`.

Verification: phase 8 of `test_pulsenest/udp_multiboard_test.py` (two simulated boards, exactly 1000 rows
each, `HOST_T_US` present and monotonic with one stamp per datagram, `$MODE` sent to both, notes
in both files, filenames carrying each MAC, and the corrupting board's frames rejected by
checksum and missing from its CSV). Live on one real board: 900 rows for a target of 900, analog
columns populated, no queue overflow.

### 7.21 XYLabWindow — "XYLAB" (v1.82)

Live XY plot of any two `$M4` fields, built to **look at** the R-method candidate (library rationale
§9) rather than at its number. Sidebar button in the LAB group, under PILAB. Requires `$M4`.

| Zone | Content |
|---|---|
| Controls (left) | Per axis, a **channel** combo (every numeric `$M4` field 3–32 by its `CAPTURE_COLS` label; defaults OT_LED1 / OT_LED2) and a **processing** combo (`_XYAxisProc.MODES`: *raw* · *AC/DC* · *d(AC/DC)*). **Same processing on both axes** (default on) locks Y's processing to X's. **BPF lo/hi**, **DC tau** (0.5 / 5 Hz / 2 s, the candidate's) and **Window** (1–30 s, default 4). PAUSE / CONTINUE (key `P`). `PROBE` state |
| XY plot (right) | The newest *Window* seconds as a trace in `_FADE_BANDS` = 6 age bands, oldest dimmest; the newest point as a white dot; the least-squares line through the finite points (≥ `_MIN_FIT_N` = 20) with **slope · r · n** in the title |
| Time plot (below) | Both channels, as processed, against seconds before now on **one Y scale** (one `ViewBox`, left axis; the label names both channels, each in its trace colour), so their amplitudes compare by eye. v1.82–1.83 gave Y its own right axis |

**Processing (`_XYAxisProc`)**, per axis and independent: *raw* passes the field; *AC/DC* is one
channel's input to the candidate — the library's one-biquad band-pass (`_lib_biquad_bp`, steady-state
precharge) divided by an EMA DC started at the first sample, as `EmaChannel`; *d(AC/DC)* is its first
difference. With d(AC/DC) on both axes and IR against RED a pulse draws a line through the origin:
its slope is the candidate's R and its tightness its r (the SQI candidate); motion or no pulse draw a
cloud. The fit is ordinary least squares with intercept over the window; for derivatives the intercept
is ≈ 0 and the slope is a *Window*-long estimate of the R the candidate averages with τ 6 s.

Nothing is gated on `ProbeState`: the window shows what the probe sees, on the patient or not. Any
change of channel, processing or filter parameter restarts the filters and clears the window; changing
*Window* keeps the newest samples. CONTINUE after PAUSE and a stream discontinuity clear it too, so the
trace never splices two moments of signal. No offline mode.

Fed at 500 Hz from the `$M4` path next to HR1LAB with the whole field list (`feed_frame(fields, fs)`);
redrawn at 10 Hz (`_XYLAB_REFRESH_EVERY`), timed as `plot_xylab` in PYTHON TIMING. Selections, filter
parameters and window length persist under `XYLabWindow/*` (§9).

### 7.22 PPGDispLabWindow — "PPGDISPLAB" (v1.104)

**The library's chain since v0.119 (v1.107).** `BP2+LP4` is `PPGDispCalc`'s default FILTER: the
library adds two low-pass biquads at `f_hi` since v0.119, with the Q pair of a 5th-order Butterworth,
so `f_hi` is the −3 dB corner of the whole chain (library spec §5.9, rationale §21.10). `BP2`
stays selectable to compare with the v0.118 chain.

**Probe gate of the chain (v1.106 / lib v0.118).** `PPGDispCalc.update()` resets the display
filters (BP2, and the LP4 sections of the `BP2+LP4` candidate) while the board's probe state is not
APPLIED, as the library does since v0.118: they precharge on the first applied sample, so the OT
step of an application never enters the frame. The replica showed the v0.117 chain needing ~8 s to
fill the frame after a synthetic air-to-tissue application; with the reset it is full size from the
first sample after the warm-up window (library rationale §21.9).

**Board in a scaled mode (v1.105 / fw 0.30).** `board_mode` is the board's `ppgdisp_mode` (pushed by
the main window from `$LCFG`). In NO_NORM the board's `ppg_disp` (field 9) is the grey trace of the
top plot and the title's mismatch is against the Python filter, as below. In NORM / NORM_PI the board
publishes [−1, 1], so its trace moves to the middle plot (light grey, `c_fw_norm`) next to the Python
chain's output, and the title reads `board in NORM: p99 |Δ| x of the frame`, a comparison that only
means something under the same MODE and parameters in this window as in LIB CONFIG.

Bench for the `ppg_disp` display chain designed for library v0.116 (library spec §5.9, rationale
§21). Sidebar button in ANALYSIS, under HR1LAB. Live it needs `$M4` (OT_LED1 field 31, the board's
own `ppg_disp` field 9, PI field 13, ProbeState field 22); offline it replays a **P1 capture**
(`_read_capture_ppgdisp`: columns `OT_LED1`, `PPG`, `PI`, `ProbeState`; rate from `afe_prf_hz`;
`board restarted` rows restart the chain). It exists so that the filter, the amplitude tracker, the
PI mapping and the transport rate are chosen with evidence **before** they are frozen in the library
spec; the chart geometry is a parameter here and never a constant, because it belongs to the HMI.

**Chain (`PPGDispCalc`, one sample at a time, the library's own arithmetic):**

| Stage | What it does |
|---|---|
| FILTER | `BP2`: the library's one-biquad Butterworth band-pass (`_lib_biquad_bp` through `_LibBiquad`, a mirror of `BiquadFilter` with its steady-state precharge) — the v0.115 filter. `BP2+LP4`: the same followed by the library's `LowPass4` at `f_hi` (two `init_lp` sections, Q 0.6180 and 1.6180 as `LowPass4::init_butter5_pairs()`, `_lib_biquad_lp`), the library's chain since v0.119 (default here since v1.107). Output negated (peaks up), as `_process_sample()` |
| NORMALIZER | Amplitude tracker, **updated at every sample**: `SLEW` (hi/lo chase the max/min of the last WINDOW; up at most RISE × range per second, down with TAU), `INSTANT` (jump to any new extreme, decay with TAU), `MAXMIN` (max/min of the last WINDOW), `RMS` (EMA mean, semi-amplitude √2·RMS — the first spec draft). The window targets come from 100 ms block extrema, what the library could reuse from the PI blocks. HEADROOM multiplies the semi-amplitude (default 1.15, the spec's, since 2026-11-07). **`SLEW` with rise 0.5/s, window 1 s, τ 1 s is the estimator of spec §5.9 since 2026-11-07 (Alex, after watching the four in this window: INSTANT plateaus, MAXMIN jumps, RMS breathes — rationale §21.5 addendum)** |
| MODE | `NO_NORM` (the filter output, no tracker), `NORM` (`(x − centre)/semi` clamped to ±1), `NORM_PI` (× A **then clamped to ±1, never to ±A** — 2026-11-07, spec §5.9; `A = floor + (1 − floor)·ln(PI/PI_lo)/ln(PI_hi/PI_lo)` clamped to [floor, 1], NaN PI → floor). Probe not APPLIED → output 0 and the tracker starts again (spec §5.9) |
| HMI (`_HmiEmu`) | Decimation to RATE (25/50/62.5/100/125/250 Hz) by `HOLD` (the latest sample, as `CommTask`) or `AVG`; byte `128 + round(y·127)` in the NORM modes, `128 + round(ppg/1.6e-8)` in `NO_NORM` (CommTask's fixed scale), clipped 0–255; a circular sweep with a 0.24 s erase gap (`rate × 0.24` points, 12 at 50 Hz) as `ui_LockPPGChart`; `points = rate × width_px / (px_per_mm × sweep_mm_s)`. The preview widget is exactly WIDTH × HEIGHT px (defaults since v1.108 = IncuNest's `ui_LockPPGChart` of 2026-11-10: 50 Hz, 460 × 105, 5.19 px/mm, 25 mm/s → 177 points = 3.5 s; until then 25 Hz, 17.3 mm/s → 128 points = 5.1 s) |

**Plots:** top, the Python chain's `ppg_disp` (ppm, cyan) over the board's own (grey) with the
tracker's hi/lo (magenta dashes, the same colour as ±A below: they are the same frame); its title shows the **mismatch** between the two, p99 of |Δ| over
the peak past the first 5 s (the Python filter precharges at the first sample; the board's has run
for hours) — 0.001–0.035 % on SUBJ08–11 with `BP2` 0.5–20 Hz, which is the self-check that the
Python chain is the library's. Middle, the normalized output in a fixed ±1.15 frame: clamped (cyan),
unclamped (dark grey, so clipping shows as the grey leaving the frame), ±A (magenta), ±1 (red);
in `NO_NORM` the frame is CommTask's fixed scale (127 × 1.6e-8 A/A = ±1), i.e. what the HMI draws
today, with no tracker lines.
Bottom-left, the HMI preview; offline, a slider sets the instant it shows while the plots show the
whole capture. The clamp is at ±1 in every mode: until 2026-11-07 the trace was clamped at ±A in
`NORM_PI` while the `clip` metric already counted |A·u| > 1, so the metric was right and the trace
was not; measured with the window, clamping at ±A quadrupled the clipped samples where A < 1
(SUBJ08 6.1 → 1.6 %, SUBJ10 18.5 → 13.6 %) for nothing (rationale §21.8).

**Controls:** FILTER (type, f_lo, f_hi), NORMALIZER (method, tau, rise, window, headroom), MODE
(mode, PI_lo, PI_hi, floor), HMI (rate, decimation, width, height, sweep, px/mm); LOAD CSV / LIVE,
PAUSE (`P`, live only; CONTINUE restarts the chain), RESET, and three perturbations of the input in
the OT domain around a 2 s EMA DC: SPIKE (`S`, 5× the tracked range for 100 ms — the artefact of
criterion 3: it may saturate the trace, it must not re-scale it), STEP ×2 and STEP ×0.5 (sustained
AC gain while on — criterion 4: shrink fast, grow slowly). A chain parameter change restarts the
chain (live) or replays the capture (offline); an HMI parameter only resets the emulation.

**Metrics** (context bar; the §21.5 criteria over the buffer — the last 30 s live, the whole capture
offline — on the samples with the probe applied; beats found on the normalized trace with
`find_peaks`, 0.25 s distance, prominence 0.5·σ): `beats`, `fill p50` (median per-beat
semi-amplitude in the ±1 frame), `clip` (% of samples beyond ±1 before clamping), `<0.6` (% of beats
filling less than 0.6: a spike or step shrank the trace), `>1` (% of beats overshooting).

**Measured 2026-11-06 on the HOSPNAV captures (defaults: BP2 0.5–20 Hz, NORM_PI, tau 1 s, rise 0.5,
window 1 s, no headroom; HR3 164–168 BPM in all four):**

| Method | SUBJ08 fill / clip / <0.6 | SUBJ09 | SUBJ10 | SUBJ11 |
|---|---|---|---|---|
| SLEW | 0.53 / 1.6 % / 82 % | 0.85 / 8.7 % / 22 % | 0.45 / 13.4 % / 73 % | 0.79 / 5.3 % / 6 % |
| INSTANT | 0.62 / 0.0 % / 39 % | 1.00 / 0.1 % / 9 % | 0.60 / 0.4 % / 50 % | 1.00 / 0.0 % / 1 % |
| MAXMIN | 0.57 / 0.0 % / 66 % | 0.90 / 0.1 % / 16 % | 0.52 / 0.0 % / 57 % | 0.85 / 0.0 % / 3 % |
| RMS | 0.59 / 2.1 % / 54 % | 0.95 / 13.2 % / 15 % | 0.49 / 8.0 % / 72 % | 0.93 / 16.2 % / 4 % |

These are lower than the 2026-11-05 scratch comparison (SLEW fill 0.88 median): that script found
its beats on the raw trace with a prominence tied to its σ and merged beats where the amplitude
varied (97 beats on SUBJ10's longest run against HR3's 168 BPM), which inflates a per-beat fill.
The window finds them on the normalized trace. SUBJ10 is still under-counted (172 of ≈277):
treat its row as the noisiest capture, not as a measurement. On the clean captures the trade-off
HEADROOM measured the same day (SLEW, SUBJ08/09/11): 1.15 halves the clipping (1.6→0.9 %, 8.7→5.3 %,
5.3→1.7 %) for ~12 % less fill; 1.25 gains little more (0.7 / 4.2 / 0.9 %) for ~18 % less fill.
`INSTANT` never clips at any headroom (its frame jumps to every new extreme). The margin belongs
before the clamp, i.e. in the library: once the value is clamped to ±1, no consumer can recover it.
is as expected: `INSTANT` fills the frame and never clips but re-scales on a spike; `SLEW` keeps
the frame through a spike at the price of beats that fill half of it after an artefact.

Fed at 500 Hz from the `$M4` path next to HR1LAB (`feed_sample(ot_led1, ppg_fw, pi, probe_state,
fs)`); redrawn at 10 Hz (`_PPGDISPLAB_REFRESH_EVERY`), timed as `plot_ppgdisplab` in PYTHON TIMING;
in the PLOTS button's set (sixteen windows now). Geometry under `PPGDispLabWindow/geometry`, open
state under `PPGMonitor/ppgdisplab_open` (§9). Implements `on_stream_discontinuity()`.

## 8. File outputs

`captures/<prefix>_<board>_<MAC tail>_<timestamp>.csv` — one per board of a MULTI CAPTURE run
(§7.20), first column `HOST_T_US`.

All files are saved to `CAPTURES_DIR` (`captures/` subdirectory). The directory is created
at startup (`os.makedirs(CAPTURES_DIR, exist_ok=True)`).

| File | Filename pattern | Trigger | Contents |
|------|-----------------|---------|---------|
| Live stream | `ppg_data_stream_YYYYMMDD_HHMMSS.csv` | SAVE toggle (not paused) | All M1 fields at decimated rate; columns: `Timestamp_PC`, `Diff_us_PC` + 20 M1 fields |
| Snapshot | `ppg_data_snap_YYYYMMDD_HHMMSS.csv` | SAVE toggle (while paused) | Current rolling buffer contents (last 10 s) |
| CHK diagnostic | `ppg_chk_YYYYMMDD_HHMMSS.csv` | RECORD CHK toggle | `Timestamp_PC`, `Diff_us_PC`, `CHK_OK` (0/1), `RawFrame` |
| SpO2 calibration | `spo2_cal_YYYYMMDD_HHMMSS.csv` | EXPORT CSV in SpO2LabWindow | Calibration table + regression coefficients |
| SpO2 test export | `spo2test_YYYYMMDD_HHMMSS.csv` | EXPORT CSV in SpO2TestWindow | `t_s`, `spo2_fw`, `spo2_py`, `spo2_delta`, `R_fw`, `R_py`, `r_py`, `pi_fw`, `pi_py` (the last three since v1.86) |
| HR1 test export | `hr1test_YYYYMMDD_HHMMSS.csv` | EXPORT CSV in HR1TestWindow | HR1 fw vs py time series |
| HR2 test export | `hr2test_YYYYMMDD_HHMMSS.csv` | EXPORT CSV in HR2TestWindow | `t_s`, `hr_fw`, `hr_py`, `delta`, `sqi_fw`, `sqi_py` |
| HR3 test export | `hr3test_YYYYMMDD_HHMMSS.csv` | EXPORT CSV in HR3TestWindow | `t_s`, `hr_fw`, `hr_py`, `delta`, `sqi_fw`, `sqi_py` |
| Lab capture | `lab_capture_YYYYMMDD_HHMMSS.csv` | START in LabCaptureWindow | Pre-notes, user-selected M1 columns, post-notes |
| AFE sweep | `afe_sweep_YYYYMMDD_HHMMSS.csv` | START SWEEP in AFESweepTestWindow | 40-column combo results (see §7.18) |

All CSV files include a `#`-prefixed header comment with timestamp and relevant parameters.

---

## 9. Settings persistence

**File:** `pulsenest_lab.ini` (Qt QSettings, IniFormat, same directory as the script).

| Key | Type | Description |
|-----|------|-------------|
| `PPGMonitor/geometry` | bytes | Main window size/position |
| `PPGMonitor/right_splitter` | bytes | Right panel splitter state |
| `PPGMonitor/spin_decim` | int | Decimation ratio |
| `PPGMonitor/spin_stats_interval` | float | Stats table update interval (s) |
| `PPGMonitor/combo_port` | str | Last selected COM port |
| `PPGMonitor/stats_highlighted` | str | Highlighted cells (`row,col;row,col`) |
| `PPGMonitor/*_open` | bool | Whether each subwindow was open on exit |

**v1.37 — file layout follows the sidebar.** QSettings writes sections and keys in its own
internal order, unrelated to the UI. `PPGMonitor._reorder_settings_file()` runs as the last step
of `closeEvent` — after every subwindow has written its geometry — and rewrites the file so that:

- `[PPGMonitor]` comes first, then one section per window **in sidebar-button order**; sections
  with no button (`TimingWindow`, `AFECharTestWindow`) are kept at the end.
- Inside `[PPGMonitor]`, the general settings come first, then the `*_open` keys in sidebar-button
  order, then any `*_open` key not in the table (`timing_open`, `afe_char_open`).

The order is declared once in `PPGMonitor._INI_BUTTON_ORDER` as `(open-state key, section)` pairs,
which must be kept in sync with the `addWidget()` sequence that builds the sidebar. Anything absent
from that tuple is still written — it just lands at the end, so a forgotten entry degrades the
layout and never loses a setting.

The pass only moves lines: no value is added, changed or removed, and keys whose value QSettings
wrapped across lines stay attached to their continuation lines. It is cosmetic by design and
swallows any parsing surprise, leaving the file exactly as QSettings wrote it.
| `PPGPlotsWindow/geometry` | bytes | |
| `PPGPlotsWindow/check_ir_raw` … `check_red_sub` | bool | Curve visibility (IR-first) |
| `PPGSignalsWindow/geometry` | bytes | |
| `AlgoResultsWindow/geometry` | bytes | |
| `SpO2LabWindow/geometry` | bytes | |
| `SpO2LabWindow/splitter` | bytes | |
| `SpO2LabWindow/spin_spo2_ref` | float | Last reference SpO2 value |
| `SpO2TestWindow/geometry` | bytes | |
| `HR1TestWindow/geometry` | bytes | |
| `HR2TestWindow/geometry` | bytes | |
| `HR3TestWindow/geometry` | bytes | |
| `HR3LabWindow/geometry` | bytes | |
| `HR2LabWindow/geometry` | bytes | |
| `HR1LabWindow/geometry` | bytes | |
| `XYLabWindow/geometry` | bytes | |
| `XYLabWindow/x_field`, `y_field` | int | `$M4` field index of each axis (default 31, 32) |
| `XYLabWindow/x_mode`, `y_mode` | int | processing per axis (0 raw, 1 AC/DC, 2 d(AC/DC)) |
| `XYLabWindow/same_proc` | bool | Y follows X's processing |
| `XYLabWindow/bpf_lo`, `bpf_hi`, `tau_dc_s`, `window_s` | float | filter parameters and window length |
| `SerialComWindow/geometry` | bytes | |
| `UdpComWindow/geometry` | bytes | |
| `HWConfigWindow/geometry` | bytes | |
| `DiagnosticsWindow/geometry` | bytes | |
| `AFESweepTestWindow/geometry` | bytes | |
| `AFESweepTestWindow/*` | mixed | All sweep parameter spin values |
| `PythonTimingWindow/geometry` | bytes | |
| `LabCaptureWindow/geometry` | bytes | |
| `LabCaptureWindow/*` | mixed | Output dir, prefix, pre/post notes, column selection |
| `LabCaptureWindow/auto_read_cfg` | bool | Read chip config automatically. **Default `true`** |
| `LabCaptureWindow/disable_hgac` | bool | Freeze HGAC during capture. Default `false` |
| `PILabWindow/geometry` | bytes | |

Settings are saved on window close and restored on startup.

**Port restoration rule:** if the saved `combo_port` is not in the current system port list,
the combo is left unselected (no auto-connect). The user must select a port manually and click
SERIAL ON. This prevents the script from connecting to the wrong port (e.g. a Bluetooth COM
port that happens to be first alphabetically).

---

## 10. Display conventions

### Font size (v1.46)

**Do not declare a pixel font size for body text in a subwindow.** Let the controls inherit the
application default, which is **12 pt** — a point size, so it scales with the display's DPI. Table
headers and any `QLabel` with no stylesheet of its own land on that default, so the only way for a
window to be homogeneous with them is to declare nothing.

A `font-size: Npx` is a **fixed** size that does not scale. On a display with scaling it therefore
renders *smaller* than the 12 pt default, not larger. Sizes derived from other widgets must come
from `widget.fontMetrics()` at construction time (`lineSpacing()` for a text box's height,
`horizontalAdvance()` for a field's width) rather than from a pixel constant, for the same reason.

The sidebar of the main window is the documented exception: it uses explicit pixel sizes
throughout (17-20 px), so a new control there matches its neighbours (`combo_source` is 18 px,
like `combo_port` beside it).

**How this section came to exist, because the mistake is easy to repeat.** MULTI CAPTURE (§7.20)
was written with body text at 13-15 px, which looked small next to its own table headers. The
first attempt to fix it set `font-size: 17px` on the whole window, "measured" as the header size
from an instance run under `QT_QPA_PLATFORM=offscreen`. That measurement was worthless: the
offscreen platform has no real font backend, reports a stub family, and its `QFontMetrics` do not
correspond to anything on screen. The result on the real display was the opposite of the
intention — the body text stayed small and **the headers shrank**, because a 17 px constant had
replaced their DPI-scaled 12 pt. Font appearance is verified on screen, never offscreen.

### Color convention (curves and values)

| Color | Meaning |
|-------|---------|
| Green `#00CC44` | Data from firmware (`incunest_afe4490`) |
| Yellow `#FFDD44` | Data calculated by the Python script (HR1TEST, HR2TEST, HR3TEST, SpO2TEST) |
| Red tones | RED channel signals |
| Blue tones | IR channel signals |

### V_TIA / V_ADC color coding

Voltage-based cell background colors in SIGNAL STATS table cols 1–2:
- Green `#0F3A0F` — optimal operating range
- Yellow `#3A2D00` — caution (approaching saturation or insufficient signal)
- Red `#4A0800` — saturation or signal too low
- Gray **text** `#5A5A5A` on neutral `#121212` — channel CLIPPED (CH_MASKS from $M4: ADC rail
  or TIA hard clip) — estimate not valid, gauge color suppressed. Same criterion and color as
  the analog-chain rows (V_TIA_*, I_PD_*, OT_*).
  OFF_SPEC (`tia_over_fs`) is never grayed — the value is still real.
- Default `#121212` — no data or non-ADC row

Threshold sources differ per column and must not be mixed (see §6.3 for the full tables):
- **V_TIA** — HGAC actuation thresholds (`hgac_v_tia_high2/high1/low1`), read **live** from
  `$LCFG` because they are runtime-tunable. Each colour marks a distinct HGAC state; green is
  the leveling dead band, not a target.
- **V_ADC** — chip physics only: TIA full-scale guarantee 1.0 V (§9.2.2/Fig. 135 "TIA max"; the
  datasheet has no symbol named "V_OD") and the guarded ADC rail `adc::SAT_POS` ≈ 1.1997 V
  (ADC FS = ±1.2 V). No HGAC policy here — HGAC actuates on `v_tia`, not `v_adc`.

### Tooltip convention

Every interactive control must use `_make_tooltip(name, text, src="")`:
- Background: `#5500AA` (vivid purple)
- `name` in bold gold as first line
- `text` in light grey
- Optional `src` shown in smaller italic grey as source code reference
- Fixed width 540 px, 8 px padding

### Action button style

`ACTION_BUTTON_STYLE` applies to all main action buttons:
- Normal: background `#555555`, white text, bold, 20px font
- Checked/active: background `#FF6666`
- Hover: background `#666666`

### Dirty / clean indicator (HWConfigWindow)

Controls whose value differs from the last `$CFG` received are marked dirty with a yellow border.
Controls matching the firmware's confirmed value are clean (no border).

### Plot style

Dark background (`#121212`), light grid, white/colour curves.
Subwindow menu min-width: `QMenu { min-width: 360px; }` applied globally to prevent
pyqtgraph context menus from being too narrow to read.

---

## 11. Naming conventions

- `_led1` / `_led2` — raw hardware readings (LED1VAL, LED2VAL, ALED1VAL, ALED2VAL), unfiltered.
- `_ir` / `_red` — values after physiological interpretation (inside SpO2/HR algorithm classes).
- Parameter names follow the domain prefix rule: `afe_`, `ppgdisp_`, `hr1_`, `hr2_`, `hr3_`, `spo2_`, `hr_`.

---

## 12. Changelog

### v1.116 — 2026-11-16
**HR1LAB rewritten: the methods of family 1 side by side, live or on a stored session, every
parameter editable (§5.3.4, §7.19).**
- `HR1LabCalc` runs three chains of `pulsenest.hr1_bench`: `HR1_THR` (lib v0.122), `HR1_SSF` (part 3's
  values behind a 0.3 Hz high-pass: the proposal for lib v0.123) and `HR1_TERMA` (the papers'
  values), each with its own front end and the library's rule R0; their beats and rates are the
  bench's (`test_pulsenest/hr1lab_test.py`, 49 checks).
- The window draws each chain's signal, beats and what it decides on (THR's threshold, SSF's slope
  sum and T1, TERMA's two moving averages), the RR, rates and quality of the three and the board's
  HR1/HR2/HR3; LOAD SESSION reads a session folder as the bench does, with a detail region; a panel
  edits every parameter, red until applied, orange while not the measured value, MEASURED to go back.
- `pulsenest/hr1_bench.py`: the detectors record what they decide on when asked
  (`ThrDetector.trace`, `SsfDetector.t1_trace`, `TermaDetector.trace`); recording changes no beat
  (`test_pulsenest/hr1_bench_test.py`, 46 checks).
- The frame loop passes the board's HR1/HR2/HR3 (fields 14/16/18) to HR1LAB; PYTHON TIMING gains
  `algo_hr1lab` and `gap_hr1lab`.
- Gone: the variant bench of v1.34 (`HR1LabRow`, the `HR1_VARIANTS` registry, MARK, SAVE LAST 30s).
  `HR1BiquadCalc` stays for two experiments of 2026-09.

### v1.115 — 2026-11-16
**HR1's mirror follows lib v0.122: the common front end of the HR1 methods (§5.3.1).**
- `HR1TestCalc` (the SPEC variant of HR1TEST and HR1LAB) mirrors the library's new HR1: LowPass4
  15 Hz at the AFE rate, decimated to 100 Hz, high-pass 0.5 Hz, today's detector with the crossing
  interpolated, mean of 5 RR. Built on `pulsenest.hr1_bench`, which the library port was checked
  against; `test_pulsenest/hr1test_mirror_test.py` (10 checks) pins mirror = bench.
- HR1TEST: the spin boxes DC τ / MA cutoff / MA max len become **HP corner** (0.5 Hz) and **LP
  corner** (15 Hz); the chain plot shows "LP, negated" and "front end (+HP)" and names the chain in
  its title; the RR chart is in ms; the export header writes `f_low` / `f_high`.
- Against a board still on lib v0.121 the mirror and the board differ by design (front end, start-up
  ~10 s sooner in the mirror): compare with a board on v0.122.

### v1.114 — 2026-11-15
**HR2's buffer 8 → 6 s (lib v0.121) and HR2LAB on the values chosen for PPG.**
- `HR2TestCalc.FW_BUF_LEN` 400 → 300, the library's `hr2_buf_len` since v0.121 (library
  rationale §24; PulseNest `docs/hr2_methods_20261115.md` part 3: the first HR2 2 s sooner for
  0.2 points of score). HR2TEST's spin box defaults to 300; `pulsenest.hr_bench.HR2_BUF_LEN`
  follows. The two studies of 2026-11-15 pass 400 explicitly, so their tables still reproduce.
- **HR2LAB:** `HR2_MPM` with k = 0.5 and `HR2_YIN` with threshold 0.6, the values chosen out of
  sample in part 2 (`hr_bench.MPM_K_PPG`, `MPM_MIN_CLARITY_PPG`, `YIN_THRESHOLD_PPG`), not the
  papers' 0.9 and 0.10; `bench_defaults()` and the info line read them. `hr_bench.hr2_family`
  takes the three as arguments, papers' values by default.
- Against a board still on lib v0.120 the HR2 mirror runs one buffer of 6 s, the board 8 s: the
  two start 2 s apart and read slightly different windows.

### v1.113 — 2026-11-15
**HR2LAB rewritten: the methods of analysis family 2 side by side, live (§7.12b, §5.4).** The
window shows `HR2_ACF` (today's HR2), `HR2_MPM` (McLeod's NSDF) and `HR2_YIN` (YIN's CMND) on the
same HR2 buffer, each with its rate, its quality and its curve against lag (the chosen lag and its
multiples marked); above them the 8 s buffer with the beats each method's period implies drawn
as ticks; below them the three rates with the board's HR1 / HR3 over 120 s, and the three
qualities. PAUSE freezes the picture. No parameter can be edited.

- **New `HR2LabCalc`** (§5.4): an `HR2TestCalc` of its own as front end and
  **`pulsenest.hr_bench.hr2_family` called on each window's buffer** (new in the bench the same day:
  `hr2_segments`, `lag_sweep`, `hr2_acf`, `hr2_mpm`, `hr2_yin`), so the lab and the offline bench of
  `docs/hr2_methods_20261115.md` cannot drift apart. `HR2TestCalc` gains `window_count`. About
  0.6 ms per window in the drain tick.
- **YIN with the paper's fixed integration window** (`hr_bench.yin_difference`; parts 2 and 3 of
  the report): the first version summed its difference over N − τ samples. The report's first
  part keeps that version so its tables reproduce; the difference in results is small.
- **Removed** the placeholder the window was (two signal plots on `PPG_DISP`, four empty ones,
  estimators of its own that were not the library's chain).
- Monitor: the frame loop feeds `hr2lab_window.feed_sample()` (OT_LED1, ProbeState, HR1, HR3);
  `update_plots(data_pi)`; PYTHON TIMING gains `algo_hr2lab` and `gap_hr2lab` (§7.15); the sidebar
  tooltip says what the window is.
- Verified: `test_pulsenest/hr2lab_test.py` 36/36 (new), `hr_bench_test.py` 27/27.

### v1.112 — 2026-11-14
**HR3LAB rewritten: the methods of analysis family 3 side by side, live (§7.12, §5.5).** The window
shows `HR3_HPS` (today's HR3), `HR3_SAC` (spectral autocorrelation of the local contrast) and
`HR3_CEP` (cepstrum of the band) on the same HR3 window, each with its rate, its quality index
(SQI; rho and comb purity; peak/RMS) and the view that explains it (the harmonic product against
rate, rho against lag, the cepstrum against quefrency, the chosen value marked); above them the
spectrum in dB with the comb each method claims drawn as ticks, and the local contrast; below
them the three rates and the board's HR1 / HR2 over 120 s, and the quality indices with the
rule of 2026-11-12 as dashed lines. PAUSE freezes the picture. No parameter can be edited.

- **New `HR3LabCalc`** (§5.5): an `HR3TestCalc` of its own as front end and **`pulsenest.hr_bench`
  called on each window's spectrum** — the methods are not re-implemented, so the lab and the
  offline bench of `docs/hr3_methods_20261114.md` cannot drift apart. `HR3TestCalc` gains
  `last_power` and `window_count`. The methods run once per window (every 0.5 s) in the drain
  tick, about 3.5 ms; per sample only the front end runs, and only while the window is open.
- **Removed `HRFFTCalc`** and `PPGMonitor.hr3_calc`, the prototype the window drew until v1.111
  (Alex, 2026-11-14: replace): not the library's chain, and fed on every sample whether the window
  was open or not (11 µs per sample). HR3TEST shows the spectrum, the product and the filtered
  signal of the library's chain.
- Monitor: the frame loop feeds `hr3lab_window.feed_sample()` (OT_LED1, ProbeState, HR1, HR2);
  `update_plots(data_pi)`; `hr3lab_window` joins the stream-discontinuity list (§4.10); PYTHON
  TIMING gains the row `algo_hr3lab` and `gap_hr3lab` reads the window's front end (§7.15).
- Verified: `test_pulsenest/hr3lab_test.py` 34/34 (new), `disable_plots_test.py` 13/13,
  `hr_bench_test.py` 16/16; on the stored session `SUBJ11_HOSPNAV_20261013_112510` the window's
  1974 windows equal the bench's in batch (largest difference 0), also through the frame loop.
  The look on screen approved by Alex, from a second lab instance beside his (read-only through
  the hub).
- The spec's title had stayed at v1.103 since 2026-10-28; it follows the changelog again.

### v1.111 — 2026-11-13
**The SpO2/PI mirror follows lib v0.120's PI-METHOD-2 (§7.17).** `SpO2TestCalc`'s PI is the
median of the overlapping 1 s sub-windows of the window instead of the window RMS, the default
`pi_window_s` is 7 s, and the 20 % bound reads the whole-window PI (`_pi_box`) as the library's
`spo2_pi_max` does. LIB CONFIG's `pi_window_s` tooltip says so. No window or key is added.

### v1.110 — 2026-11-11
**PPG Plots: window duration and PAUSE, as PPG SIGNALS (§7.1).** The window drew its 11 curves
straight from the monitor's `WINDOW_SIZE` = 500-sample buffers, which is 1 s at 500 Hz (the comment
said 10 s, true at the serial-era 50 Hz). It now keeps one rolling buffer per curve
(`SIG_BUF_LEN`), a `Window (s)` spin (1–60 s, default 10, persisted) and a `PAUSE`/`CONTINUE`
button; `update_plots()` takes `data_sample_counter`; the window is in the stream-discontinuity
list. The accumulation is a copy of PPG SIGNALS' (no shared helper yet, Alex 2026-11-11).

### v1.109 — 2026-11-10
**PPG SIGNALS and PPG SIGNALS 2 showed a tenth of the window asked for.** Both converted the
duration to samples with the serial-era `SPO2_RECEIVED_FS` = 50 Hz, while every sample is streamed
since the UDP transport (500 Hz by default): N s showed N/10 s and the "60 s" buffer held 6 s. Now
`_sig_window_samples()` uses the board's rate (`afe_fs()`, `sr` of the last `$CFG`), the buffers
hold `SIG_MAX_S` × `SIG_MAX_FS` (60 s at the highest AFE rate, 1600 Hz) and the curves are
downsampled at draw time only (`setDownsampling(auto, 'peak')` + `setClipToView`), never in the
stored data. The X axis stays in samples. Not changed: the offline loader's 50 Hz assumption.

### v1.108 — 2026-11-10
**PPGDISPLAB follows IncuNest's chart of 2026-11-10.** `_HmiEmu` defaults: transport RATE 50 Hz
(25 before), sweep 25 mm/s (17.3), 5.19 px/mm (5.2) → 177 points = 3.5 s over 460 px (128 points =
5.1 s); the erase gap is a time, 0.24 s (`rate × 0.24` points: 12 at 50 Hz, 6 at 25 Hz as before).
Source: IncuNest `Display_HMI/include/ui/ElementsCreation.h` (`LOCK_PPG_*`). `f_hi` tooltip: the
−3 dB point of the whole chain and the consumer rule of lib v0.119.

### v1.107 — 2026-11-10
**Lib v0.119 in PPGDISPLAB's chain.** `PPGDispCalc`'s default FILTER is `BP2+LP4` (§7.22): the
library's `ppg_disp` chain has two more low-pass biquads at `f_high` since v0.119, with the Q pair
of a 5th-order Butterworth: `f_high` is the −3 dB corner of the whole chain (−10 dB at 25 Hz, −41 dB
at 50 Hz with 20 Hz; the band-pass alone gave −4 and −9 dB), for the consumers that sample `ppg_disp`
without an anti-alias filter of their own. `lib/incunest_afe4490.version` → v0.119; no firmware
change (same keys, `setPPGDispFilter(0.5, 20)` kept: the fw 0.30 binary with lib v0.119 is a
rebuild).

### v1.106 — 2026-11-09
**Lib v0.118 in PPGDISPLAB's chain.** `PPGDispCalc` resets its filters while the probe is not
applied (§7.22), mirroring the library's fix for the 7–8 s start-up of the normalized trace after
an application (IncuNest HMI, 2026-11-08). `lib/incunest_afe4490.version` → v0.118; no firmware
change (no new key: the fw 0.30 binary with lib v0.118 is a rebuild).

### v1.105 — 2026-11-08
**fw 0.30 / lib v0.117: the `ppg_disp` display modes reach the board.** `$LCFG` carries
`ppgdisp_mode` and the six tracker / PI parameters (§3), `$SET` accepts them, and LIB CONFIG gains a
PPG DISPLAY group (§7.17): a mode combo and the six spins, in Set all. The PPG plots of §7.1 and §7.2
fix their Y axis at [−1, 1] and name the mode in the title when the board is in NORM or NORM_PI
(`_apply_ppgdisp_axis`), and PPGDISPLAB draws the board's scaled output on its normalized plot and
reports the p99 difference against its own chain (§7.22). Capture dictionary: seven `alg:` keys
(`ppgdisp_mode` text; `ppgdisp_norm_rise_pct_per_s`, `_win_ms`, `_tau_ms`, `_pi_lo_e2`, `_pi_hi_e2`
integers; `ppgdisp_norm_headroom` a ratio), plus `serial` (fw 0.29, missing until now). A firmware
older than 0.30 sends no `ppgdisp_mode`: the plots keep NO_NORM and the combo keeps its index.
Fix: `_on_lcfg_frame_received()` now strips the `*XX` checksum before splitting the keys; until now it
stayed glued to the last key's value, which `float()` refused, so the frame's last key (then
`afe_settle_freeze_enable`, which nothing displayed) never reached LIB CONFIG.

### v1.104 — 2026-11-06
- PPGDISPLAB: `NORM_PI` scales by A and clamps at ±1, not at ±A (2026-11-07, spec §5.9).

**PPGDISPLAB (§7.22).** New ANALYSIS window: the `ppg_disp` display chain of library v0.116 (spec §5.9,
rationale §21) run in Python with the library's own filter arithmetic — `_LibBiquad` mirrors
`BiquadFilter` with its precharge, `_lib_biquad_lp` adds `init_lp` so `LowPass4` can be cascaded —
then the amplitude-tracker candidates (SLEW / INSTANT / MAXMIN / RMS), the NORM / NORM_PI modes
with the A(PI) mapping, and an emulation of what the HMI draws (transport rate and decimation,
8-bit byte, a chart of the HMI's own pixel geometry sized from the sweep speed). Live on `$M4` or on a
loaded P1 capture; SPIKE / STEP ×2 / STEP ×0.5 perturb the input; the §21.5 metrics are shown live.
The Python chain reproduces the board's `ppg_disp` to 0.001–0.035 % (p99) on SUBJ08–11. Measured
table and the caveat on the 2026-11-05 scratch numbers in §7.22. PLOTS set: sixteen windows.
**Sidebar scrolls (§6).** The main window's control sidebar now lives in a `QScrollArea` (vertical
bar as needed, fixed width from its own size hint): with the new button its natural height no longer
fitted every screen, and as a bare layout it set the main window's minimum height. The table and the
log to its right already scrolled. The wheel over any combo, spin box or slider of the sidebar
scrolls the sidebar and never changes the control (`_WheelToScroll` event filter): scrolling with
the pointer crossing FRAME MODE used to switch the frame mode.

### v1.103 — 2026-10-28

**Board serial number (fw 0.29).** `$CFG` carries `serial=` next to `mac=` (§4.4). `UdpBoard`
adds it to its identity keys and its snapshot; the MULTI CAPTURE board table (§7.20) gets a
**Serial** column between MAC and IP; the AFE4490 config text shows `Serial:` on the Board line.

### v1.102 — 2026-10-22

**Pulse gate and hold reason (lib v0.110 / fw 0.28).** `$M4` field 37 `SPO2_HOLD_REASON` parsed into
`PPGMonitor.data_spo2_hold_reason` (§4); `hold: <name>` in the SpO2 title of PPG Plots and ALGO RESULTS
while SpO2 is withheld; SIGNAL STATS row and SIGNALS2 entry; both COM headers list field 37. SPO2TEST
(§7.7): `SpO2TestCalc.update(…, hr3_valid)` implements the gate and the hold-reason codes exactly as the
library (gating on the previous frame's HR3, as `_process_sample()` orders it), with a **pulse gate
(HR3)** tick box and a hold-reason row in the value table; the live feed and the CSV loader pass the
board's HR3 and field 37. LIB CONFIG offers `spo2_pulse_gate_enable` for `$SET`. Fleet viewer: `SpO2
hold` row (field 37). Verified: mirror hold reason and SpO2 validity equal to the runner's (lib v0.110)
in 100 % of the 81 965 samples of SUBJ11 115518.

### v1.101 — 2026-10-22

**HR3TEST: the filtered-signal plot shares the time axis of the HR and SQI plots** (§7.10; Alex).
It drew the 10.24 s FFT snapshot on its own axis; now `HR3TestCalc` keeps a 60 s rolling history
of the decimated low-pass output (`hist_filtered`, cleared on reset) and the plot is X-linked to
the HR plot. Verified offscreen: 3000 points spanning 60.0 s, equal to the HR trace's span.

### v1.100 — 2026-10-22

**HR3LAB / HR3TEST:** the HR search band's fill a touch lighter (alpha 25 and 20 → 38 of 255 on both,
same tint), now that it has no edge lines (Alex).

### v1.99 — 2026-10-22

**HR3LAB / HR3TEST spectrum plot (Alex):** the HR search band is shown by its translucent fill
alone — the `LinearRegionItem` edge lines (pyqtgraph's default yellow) are gone in both windows; and
HR3LAB's `peak` cursor is yellow like HR3TEST's, instead of the cyan of the spectrum it sat on.

### v1.98 — 2026-10-22

**HR3TEST and HR2TEST no longer freeze when the probe comes off** (§7.9, §7.10; Alex). When
ProbeState leaves APPLIED the mirror resets (as the library does) and has no spectrum /
autocorrelation and no filtered buffer; the plots kept drawing the last snapshot — a frozen
spectrum with its peak in the title and a flat (zeroed) filtered trace, both reading as live. Now
the spectrum / autocorrelation and the filtered-signal curves are cleared, the peak line hidden,
and the titles say the state: "probe not applied — mirror reset", then "buffer N/512 — filling"
(the filtered plot draws what has accumulated) until the first FFT / autocorrelation after the
refill (10.24 s / 8 s). HR and SQI plots were already right (NaN). Verified offscreen: finger on
15 s → off 3 s → back 16 s.

### v1.97 — 2026-10-21

**HR2TEST, HR3TEST, PILAB and HR3LAB fed before the lab's decimation** (§5.4, §5.5, §7.9–§7.12;
Alex), the same defect v1.96 fixed for SPO2TEST: HR2TEST read the decimated `data_*` deques, the
other three were fed from the parse block that runs after `spin_decim`, all with `afe_fs()` = 500.
Their own chain decimation (round(fs/50) = 10) then kept 1 in 10 of a stream already decimated 10:1
— 5 Hz into buffers designed for 50 Hz, so HR2's 8 s buffer held 80 s and HR3's 10.24 s held
102 s, and the filters sat 10× too low. All live mirrors now come out of one block in the frame
loop; `$M1/$M2/$M3` frames feed the OT mirrors 0 with the frame's probe state (the reset the
post-decimation paths used to do). `HR2TestWindow.update_algorithms(rows)`; the per-sample rolling buffers of HR2TEST (`_HR_BUF`) and
PILAB (`_BUF_LEN`) go 3000 → 30000 (60 s at 500 Hz) with downsampled curves. Verified offscreen with a
500 Hz synthetic 90 BPM pulse at decim 10: every mirror sees all 15 000 frames; HR2 89.9, HR3 90.1,
HR3LAB 90.1 BPM; PILAB spans 30 s (see the log of 2026-10-21).

**PILAB and XYLAB band-pass restored.** The v1.88 commit deleted `PICalc`, `_lib_biquad_bp`,
`R_METHOD_CAND_DOLS` and `_read_capture_ot` while PILabWindow and `_XYAxisProc` still used them:
PILAB crashed on opening and an XYLAB band-pass axis raised NameError from 2026-10-08 to 2026-10-21.
Restored verbatim from v1.87; pyflakes reports no undefined name in the module.

### v1.96 — 2026-10-21

**SPO2TEST live mirror fed at the AFE rate, before the lab's decimation** (§7.7; found by the
analysis session pulsenest-51, option A chosen by Alex). From v1.86 to v1.95 it was fed the 50 Hz
decimated deques with fs = 500: windows 60 s real, 50 s to the first value, band-passes 10× too
low (a neonatal pulse outside both) — the live yellow R, r, PI and SpO2 were not comparable with
the firmware. Now a per-tick list of $M4 frames from the frame loop, like HR1TEST;
`update_algorithms(rows)`, `_live_fs(ts_us)`. Cost: ~500 `update()`/s in Python, as HR1TEST.
Not changed (same data path, to be decided): HR2TEST, HR3TEST, PILAB and HR3LAB are still fed
after the decimation with `afe_fs()` = 500.

### v1.95 — 2026-10-20

**Fleet viewer: click a statistics cell to box it in yellow, click again to remove; saved per board
MAC between runs, like the lab** (§4.11; Alex). `BoardTrace.highlighted` / `toggle_highlight()`, `stats_html()` with a per-cell 2 px border
in the cell's own colour (gold when boxed), `fleet_widgets.stats_cell_at()`, `_StatsClick` event
filter and `Viewer.toggle_stats_cell()`. Test 85/85 (a real `QTest` click on the R mean cell, the
table rectangle unchanged, the other board untouched, a second click unboxes); recorder GUI 91/91.

### v1.94 — 2026-10-20

**SIGNAL STATS and the fleet viewer's statistics panel follow struct `AFE4490Data`** (then
`AFE4490AnalogState`; Alex), with **R_METHOD2_REG_CORR** right below R (§6.3, §4.11). SIGNAL
STATS: raw rows LED2, LED1, ALED2, ALED1 (were IR-first), 4 decimals for the new row, NaN samples
left out; every row-dependent rule rewritten to look the row up by name instead of by index
(they were literal indices: 4/5 LED_SUB, 9 R, 18 DiagCode, 20–29 analog, cells (5,3), (10,3),
(11,4)); highlighted cells saved by name, old `row,col` entries migrated. Regression against v1.93
on the same frames: identical cells for the 30 existing signals, clipped or not. Fleet viewer
(`pulsenest/fleet_trace.py`): same order, `r reg corr` (field 36) added, `nan` not counted;
its test checks the order by field index (76/76). Not changed: PPG Plots and PPG SIGNALS stay
IR-first; the SIGNALS2 list keeps its order.

### v1.93 — 2026-10-20

**Rename, lib v0.108 / fw 0.27:** the R-METHOD-2 correlation is `r_method2_reg_corr` everywhere
(`PPGMonitor.data_r_method2_reg_corr`, `SpO2TestCalc.r_method2_reg_corr_min`, `FW_R_METHOD2_REG_CORR_MIN`,
the mirror's output key and SPO2TEST series, `$CFG`/`$SET` key `spo2_r_method2_reg_corr_min`, `$M4`
column `R_METHOD2_REG_CORR`; old captures with `R_CORR` / `spo2_r_corr_min` still read). On screen it
is still "r". Why: in the code `r_corr` read as "R's correlation" (library rationale §16).

### v1.92 — 2026-10-20

**UDP COM header readable and copyable** (§7.5). `UDP_HEADER` and `SERIAL_HEADER` now list
`RF1,RF2,R_CORR` (fields 34-36, in the frame since lib v0.37 / fw 0.19 but never in the header).
The header label is selectable, its tooltip gives the numbered field list, and a COPY HEADER
button copies the full line. Why: the label is clipped at the window width, so the fields past
the edge, r among them, could neither be read nor copied.

### v1.91 — 2026-10-20

**r (R_CORR) displayed.** `$M4` field 36 is parsed into `PPGMonitor.data_r_corr` (§4; NaN = no
value, as the firmware prints it). Shown as `r:` in the SpO2 title of PPG Plots (§7.1) and ALGO
RESULTS (§7.3), and as `r fw` in SPO2TEST (§7.7: plot 4 beside `r py`, value-table row with a
0.01 delta threshold, offline CSV rows too). Listed in SIGNALS2 as `R_CORR`. Why: with lib
v0.107 the only remaining SpO2 gates are r, PI and the 70–110 bound, and r was the one not on
screen. Tooltips of SpO2 / SpO2_SQI updated to the v0.107 bounds and to the gates.

### v1.90 — 2026-10-20

**SpO2 mirror follows lib v0.107: `SPO2_CLAMP_MARGIN` 3 → 10** (§5.2). a − b·R up to 110 % reads
100; only beyond that is the mirrored SpO2 NaN. One constant; no other change. (v1.89, 2026-10-20:
the `$CFG` note shows `pi_method_id`.)

### v1.88 — 2026-10-08

**Every live mirror at the AFE rate; HR2TEST / HR3TEST mirrors rewritten to lib v0.103** (§5.4,
§5.5, §7.9, §7.10, §7.12, §7.6). New `PPGMonitor.afe_fs()` (`sr` of the last `$CFG`, else 500 Hz)
replaces the serial-era `SPO2_RECEIVED_FS` = 50 Hz and the hard-coded 500.0 in every live feed:
HR2TEST, HR3TEST, HR3LAB, PILAB, SPO2LAB, HR1TEST, HR1LAB, XYLAB. `HR2TestCalc` and `HR3TestCalc`
now reproduce the library's chains (one-biquad band-pass / 4th-order low-pass at the AFE rate,
decimation to 50 Hz, the library's lag sweep and HPS on |X|²); `_Biquad.init_lp` and `_LowPass4`
ported. Verified sample by sample against the offline runner v0.27 (lib v0.103) on the SUBJ09
HOSPNAV replay: HR2/HR3 to 5·10⁻³ BPM, SQI to 5·10⁻³, identical validity and first-estimate
sample. `HRFFTCalc` (HR3LAB) decimates to its 50 Hz design rate. HR3TEST panel: LP cutoff, buffer,
update N (BP low and HPS harmonics removed). Offscreen smoke 23/23.

### v1.87 — 2026-10-08

**SPO2TEST mirror follows lib v0.103** (§5.2, §7.7): the SpO2 and PI windows advance in 100 ms
blocks (`alg_window_block_s`; `WINDOW_BLOCK_S` = 0.1, `WINDOW_BUF_LEN_MAX` = 120) instead of the
50 Hz decimation cadence inherited from HR2/HR3, and PI's AC² is summed at the full rate over each
block (one band-passed sample per block until v1.86). Rate line reads `block 50 smp → 10 Hz · 60 blk`.
Re-verified against the offline runner v0.27 (lib v0.103) on the SUBJ09 HOSPNAV replay: R to 8·10⁻⁶,
r to 5·10⁻⁵, PI/SpO2 to 0.01, SQI exact, identical validity (first estimate 6.1 s: window + one block).

### v1.86 — 2026-10-07

**SPO2TEST mirror aligned with lib v0.102** (§5.2, §7.7, Alex): `SpO2TestCalc` reimplements
R-METHOD-2 (band-pass 0.5–5 Hz, DC-normalised first differences, Σdx·dy/Σdx² and its correlation
r over a 6 s sliding window at the 50 Hz block cadence) and the decoupled PI (band-pass
0.5–15 Hz, AC² and DC over their own 6 s window, peak-to-peak units), with the library's curve
123.98 − 39.13·R and the r ≥ 0.8 gate. Parameters are the library's runtime ones (a, b, DC τ,
SpO2 window, PI window, r min); AC τ and warm-up are gone with the EMAs. Plots: SpO2, delta, R,
r (with the gate), PI fw/py, SQI. Verified against the offline runner's own lib v0.102 output on
a HOSPNAV replay: R to 9·10⁻⁶, r to 5·10⁻⁵, PI/SpO2/SQI to 0.01, identical validity. Two defects
surfaced on the way: the mirror had been fed a nominal 50 Hz while every `$M4` sample streams at
the AFE rate (time constants 10× off; now `sr` from `$CFG`), and the runner's `--input ot` mode
never fed PI (PI = 0, SQI = 0 on every OT replay; runner v0.26 fixes it).

**SIGNAL STATS: the SpO2 Mean cell is coloured by `SpO2_SQI`** like HR1/HR2/HR3's (§6.3, Alex):
dark green above 0.9, dark maroon otherwise.

### v1.85 — 2026-10-07

**LIB CONFIG gains the two averaging windows** (§7.17): `spo2_window_s` and `pi_window_s`, the
`$SET`/`$LCFG` keys fw 0.20 adds for lib v0.102, in which SpO2 is averaged over a true sliding
window (the EMA of τ 6 s it replaces averaged like a 12 s window) and PI's window became
runtime. Both 2–12 s, clamped by the library, independent of each other; the group is now
titled "SpO2 / PI". The capture dictionary gains `spo2_window_ms` / `pi_window_ms` (integer ms, as every snapshot time; they ride in every `alg:` record).

### v1.84 — 2026-10-06

**XYLAB time plot on one Y scale** (§7.21, Alex): the Y channel loses its right axis and second
`ViewBox`; both traces share the left axis, which names the two channels in their colours. With the
same processing on both axes (the default) the two traces are now comparable by eye — before, equal-
looking amplitudes could differ by orders of magnitude. The XY plot is unchanged.

### v1.83 — 2026-10-04

**LIB CONFIG gains the "SpO2 R method" group** (§7.17): `spo2_r_method` (1 | 2) and
`spo2_r_corr_min`, the two `$SET`/`$LCFG` keys fw 0.18 adds for lib v0.100, in which R-METHOD-2
(regression on derivatives, r as validity gate) is the default and R-METHOD-1 stays selectable.
Nothing else in the lab changes: the `$CFG` line already names the R method and the curve
(v1.75), and `$M4` does not carry r.

### v1.82 — 2026-10-03

**XYLAB** (§7.21, Alex): a live XY plot of any two `$M4` fields to see the R-method candidate work —
OT_LED1 against OT_LED2 with d(AC/DC) on both axes draws the line whose slope is R and whose tightness
is r. Per-axis channel and processing (raw · AC/DC · d(AC/DC)), "same processing" tick, the
candidate's filter parameters editable, controls | XY plot above and both channels against time
below. Fed at 500 Hz next to HR1LAB, in the PLOTS button's set (fifteen windows now). PYTHON TIMING
gains the `PILAB` row that was missing since PILAB got its own timing key, and `XYLAB`. Checked
offscreen: on a synthetic IR/RED pair with AC ratio 0.55 (80 BPM, 500 Hz, 10 s, with 5 % and 3 %
linear drift) the d(AC/DC) fit over 4 s reads slope 0.557, r 1.000 (the drift through the 2 s DC EMA
is the 0.007); the same-processing lock, window change, PAUSE/CONTINUE, stream discontinuity and the
settings round trip behave as specified (25/25); `test_pulsenest/disable_plots_test.py` 13/13.

### v1.81 — 2026-10-03

**PILAB runs the R-method candidate, and mirrors the library's filters** (step 2 of the R-method
plan, library rationale §9). STEP2 gains **2.6 derivative regression** (`S2_DOLS`): R = EMA(dx·dy)/
EMA(dx²) over x = STEP1 output / STEP3 DC per channel, plus its correlation `corr_dols`; a joint
estimator, so `ac_amp`/PI stay 2.1's. A **[R CANDIDATE]** button per instance loads
`R_METHOD_CAND_DOLS` (BPF 0.5–5 Hz / 2.6 τ 6 s / EMA τ 2 s). Two fidelity fixes on the way:
**STEP1 1.2 is now the library's one-biquad band-pass** (`BiquadFilter::init_bp`, with its
steady-state precharge; it was `scipy.signal.butter(2)`, 4 poles, a filter the firmware does not
have — measured equivalent for this method, rationale §9; tooltip roll-off corrected to −6 dB/octave
per skirt, respiration attenuations recomputed: 0.33 Hz −5.6 dB, 0.2 Hz −9.3 dB), and **the EMA DCs
start at the first sample**, as `EmaChannel`, instead of at 0 — before, instance A disagreed with
the library for the first seconds after every reset. Checked offscreen on SUBJ08 1142 p01: A vs the
library's R ≤ 1·10⁻³, B vs the runner's `R_CAND` ≤ 2·10⁻⁴, over 215 797 samples.

### v1.80 — 2026-10-03

**PILAB offline mode opens today's captures, at their own rate, whole.** Checked before the change:
[LOAD CSV] could open **no** current capture. On a v0.4 file `np.genfromtxt(names=True)` took the
first comment (`# format=incunest_csv/1`) as a one-column header and rejected every row; on an older
lab capture the columns are `FW_OT_LED1`/`FW_OT_LED2` and the loader looked only for `OT_LED1`. The
v1.76 note ("offline τ 10× off, only 6 s kept") described the code, not what happened. Had a file
loaded, three more faults were waiting: the rate assumed 50 Hz (both formats are 500 Hz) so every τ
was 10× long; the 3000-sample rolling buffer kept the last 6 s; the SpO2 buffers were neither cleared
nor filled, so plot 6 got arrays of a different length from the time axis. And after loading, the
render tick redrew everything every 100 ms and snapped the view back to the last 30 s, while applying
a configuration emptied the plots without recomputing. All fixed: see §7.11 *Offline mode*. The five
copies of the buffer-clearing block became `_new_buffers(maxlen)`, and live and offline share
`_append_sample()`. Checked offscreen on SUBJ09 p01 (v0.4, 266 145 samples, 500 Hz, 532 s): replay
1.4 s, all 14 buffers = whole file; at the old 50 Hz the same samples end at R = 1.074 instead of
1.209. Older format checked on `MS100_98SPO2_40HR` (30 015 samples, 500 Hz). Not changed: the live
feed still passes `SPO2_RECEIVED_FS` = 50 Hz, true only at the default decimation of 10.

### v1.79 — 2026-10-03

**HR floor 40 → 30 BPM, mirroring lib v0.99.** `FW_HR_MIN_BPM` 40 → 30 (HR1/HR2/HR3 TEST),
`FW_HR_SEARCH_MIN` 37 → 27, `HRFFTCalc.HR_MIN_HZ` / `HR_SEARCH_MIN_HZ` 40/37 → 30/27 BPM, the HR2LAB
helpers' `hr_min` default and their lag sweep (to 27 BPM, 2.22 s). HR2TEST's `FW_MAX_LAG` = 137 stays:
the sweep now needs 111 lags at 50 Hz, still inside. Why the library moved and what it costs each
estimator is in the library rationale §8; the script only follows.

### v1.78 — 2026-10-03

**One HR range, 40–260 BPM, everywhere in the script** (Alex).
- `HR2TestCalc.FW_MIN_LAG_S` 0.228 → 0.22 s. v1.77 took the library's `60 / (hr_max_bpm + 3)` as a
  time, but the library truncates it to whole decimated samples (11 at 50 Hz = 0.22 s), and the
  script's `searchsorted` rounds 0.228 up to 12. 0.22 starts the search at the library's lag. On
  synthetic 240–270 BPM sines both values gave the same HR (the script's argmax fallback interpolates
  from the first lag), so the error was in the mirror, not in the readings. Tooltip updated.
- HR3LAB (`HRFFTCalc`): valid 40–300 → 40–260 BPM, search 22–303 → 37–263 BPM (±3 BPM guard band, as
  the library and HR3TEST). The search floor also bounds the harmonic-ratio denominator, so HR3LAB's
  SQI moves slightly. `HR3TestCalc` does not inherit from it and is unchanged.
- HR2LAB (`_estimate_hr_xcorr_v1` / `_estimate_hr_autocorr_v2`): `hr_max` 300 → 260; lag sweep to
  37 BPM instead of 22.

### v1.77 — 2026-10-03

**HR1/HR2 mirrors re-synced with the library.**
- `HR1TestCalc.FW_REFRACTORY_S` was still 0.2 s while the library's `hr1_refractory_s` has been
  0.185 s since its 0.200→0.185 change (spec changelog), so the SPEC variant in HR1TEST — and every
  variant inheriting the default — blanked 15 ms longer than the firmware. Now 0.185 s; the docstring
  and both tooltips that quoted 0.2 s / 300 BPM follow (~324 BPM). The spin boxes already had 3
  decimals and a 0.005 s step. The other HR1 mirrors (1.6 s, 5 Hz, 1.5 s, 0.6, 0.15) match.
- The valid HR range followed the library's `hr_max_bpm` = 260 only in HR3: `HR1Variant` and
  `HR2TestCalc` still capped at 300 BPM (HR2 searching to 303), so between 260 and 300 BPM the
  script reported SQI > 0 where the firmware forces 0. Now `FW_HR_MAX_BPM` = 260 and HR2
  `FW_HR_SEARCH_MAX` = 263, as HR3. HR2's `FW_MIN_LAG_S` 0.185 → 0.228 s, the library's
  `60 / (hr_max_bpm + 3)` (it no longer has a fixed `hr2_min_lag_s`). The data dictionary rows of
  HR1/HR2/HR3 said "Valid range: 25–300 BPM" → 40–260.
- Found by an analysis session's time-constant inventory. Not changed: `HRFFTCalc` (script-own FFT
  HR, 300 BPM) and HR2 `FW_MAX_LAG` = 137 (the library now derives it from `hr_min_bpm − 3`).

### v1.76 — 2026-10-03

**PILAB runs on OT, as the library** (Alex: "every time RF1 changes a spike appears that OT does not
have"). `PICalc` was fed `led1_sub` / `led2_sub` (`p[7]` / `p[6]`) live and offline, while the
library's SpO2, PI and HR have used `OT_LED1` / `OT_LED2` since lib v0.38. `led1_sub` scales with the
TIA gain, so an HGAC RF change stepped it at once and the DC estimators lagged the step: PI and R
spiked. Instance A, labelled the firmware reference, therefore did not reproduce the firmware. Now:
live input `OT_LED1` / `OT_LED2` from the `$M4` frame (`parts[31]` / `parts[32]`; nothing is fed in
`$M1`–`$M3`), offline input the `OT_LED1` / `OT_LED2` CSV columns, and the PI denominator guard
`max(1.0, dc)` — which assumed ADC counts and would pin an OT denominator (~1e-5..1e-2) to 1 —
replaced by a division guard (`dc > 0`, else PI = 0). Plots 1–3 and the table show OT in ppm.
Checked on SUBJ09 (`20260923_1221`, p01, the HGAC RF change at row 60055, `PICalc` at 500 Hz): in the
10 s after the change R reaches 9.27 with `led1_sub` and stays within 1.19–1.36 with OT (median 1.06
before). Known, not changed here: the offline loader assumes `SPO2_RECEIVED_FS` = 50 Hz and keeps
`_BUF_LEN` = 3000 samples, while capture CSVs v0.4 are at `prf_hz` = 500 Hz — offline τ are 10× off
and only the last 6 s are kept.

### v1.75 — 2026-10-02

**One name per concept for the R curve** (Alex: the same root in every layer, lib v0.98 / fw 0.16).
The coefficients of the curve that turns R into SpO2 are `spo2_r_curve_a` / `spo2_r_curve_b`
everywhere in the lab: `PICalc` (`DEFAULT_SPO2_R_CURVE_A/B`), `SpO2TestCalc` (`FW_SPO2_R_CURVE_A/B`),
`SpO2LocalCalc` (`SPO2_R_CURVE_A/B`) — they were `spo2_a`, `FW_SPO2_A`, `SPO2_A`, `DEFAULT_SPO2_A`. PILAB
reads `spo2_r_curve_a/b` from `$CFG` and falls back to `spo2a/b` (fw ≤ 0.15). The `$CFG` notes of a
capture now say the R method, the R curve, the R method it was fitted with (`MISMATCH` when they
differ — a warning, the lib still computes SpO2) and the coefficients. SpO2LAB's regression hint names
`setSpO2RCurve()`. Not renamed: PILAB's `_spo2_a`/`_spo2_b` and `curve_spo2_a/b`, which are the SpO2
buffers and curves of instances A and B, not coefficients.

### v1.74 — 2026-09-30

**PILAB names say what a quantity is, and which STEP makes it** (Alex asked whether "AC_t"/"AC_r"
should become "STEP1"/"STEP2"; a stage is where a value comes from, not what it is, so both are
said). Plot axes "AC waveform (AC_t) — STEP1 [ADC]" and "AC amplitude (AC_r) — STEP2 [ADC]",
legends "A"/"B"; config headers "STEP1: AC waveform extraction" and "STEP2: AC amplitude
estimator" (they fit: 700 px in a 716 px column, window minimum width unchanged). The value table
keeps its symbols, which its tooltips use in formulas, and the help and the `PICalc` docstring now
define `_t`/`_r`. On the way: PILAB has **five** plots, not four — the SpO2 plot was missing from
the help, the docstring and this section — and the SpO2 row tooltip said "110 − 25×R, not
calibrated" while the code uses the firmware's own spo2_a/spo2_b. *(The `AC_t`/`AC_r` names of
this paragraph were then replaced by `ac_wave`/`ac_amp`/`dc_base`/`dc_norm`, same version — §7.11.)*
Then, from Alex's first look: the two long axis titles break over two lines
("AC waveform (AC_t)<br>STEP1 [ADC]"), and all five left axes get **one shared width** — the
plots share the time axis, and a two-line label (or longer tick texts) on some of them had shifted
those plot areas sideways. The width is the sum `AxisItem._updateWidth()` makes, taken from the font
(tallest label × 0.8 + a six-character tick), not a px constant. And the help's section titles were
smaller than its body text: **Qt's rich text ignores `font-size` on `<h3>` in every form** (selector,
class, inline style, inner span — measured: it keeps its own 14.4 pt heading size while the body got
its 30 px), so the titles are now `<p class="h">`, bold, 36 px. Dialog title "Four" → "Five plots
explained". Finally, unapplied parameters: every PILAB control whose shown value differs from
the value in use has a red background until APPLY / FIRMWARE PRESET (§7.11); checked offscreen,
including the painted colour and that the combos' normal look and popup are unchanged.
Settings: saved on every APPLY / FIRMWARE PRESET, applied values only (§7.11), after Alex noticed
PILAB forgot them — they were written only in `closeEvent`, which a forced stop never reaches.
And a **STEP3 plot** (now Plot 3, the others move down one): the raw `led1_sub` in grey with
`dc_norm_ir` of A and B, the only pipeline stage that had no plot. Checked offscreen: fed live and
offline, cleared wherever the other buffers are, six plots aligned and X-linked.

### v1.73 — 2026-09-30

**PILAB Plot 1 shows `AC_t` everywhere, and says so.** Spotted by Alex in the `?` help, which
still read "overlaid with the DC estimate from STEP1". Plot 1 was switched from `DC_sub` to
`AC_t` (STEP1's pulsatile output) on 2026-06-15, but only on the live path: the offline CSV
path kept appending `dc_sub_ir`, so the same plot showed the baseline (~10⁵ counts) offline and
the zero-mean pulse live. Now both append `ac_t_ir` — checked offscreen, live and offline give
identical values — and the help text describes `AC_t`. The buffers had been cross-named since
that change (`_dc_sub_*` held `AC_t`, `_ac_t_*` held `AC_r`); renamed to `_ac_t_*` (Plot 1) and
`_ac_r_*` (Plot 2). The grey raw `led1_sub` trace is gone (Alex): at ~10⁵ counts on the same axis
it squeezed the zero-mean `AC_t` into the bottom of the plot; with it go `_ir_buf` and `_CLR_SIG`.

### v1.72 — 2026-09-19

**The fleet viewer's bedside numbers, two changes asked for by Alex.** The unit line moves
**above** its digits (it was underneath), and a small red **heart** appears to the left of the
rate, riding at the top of the digits rather than on their baseline. Getting it up there
cost the session's one real lesson: `vertical-align:top` on a span **parses** (the fragment's
char format comes back `AlignTop`) and **paints on the baseline regardless**, so the document is
not a witness to its own appearance — the answer came from rendering to a `QImage` and reading
the rows the red pixels occupy. Under `QT_QPA_PLATFORM=offscreen` that render is blank (the
platform lays text out but rasterises no glyphs), so the measurement has to run on the real
backend. The heart is a top-aligned **table cell** instead. The heart is U+2665
rather than U+2764, which Windows renders as a colour emoji immune to
the CSS, and it is coloured by the same rule as the digits rather than a fixed red: a bright
heart beside a `--` would announce a beat that is not there. The bench lesson came from the test
that guards the panel's height — with the separating `&nbsp;` written outside the heart's
`<span>` it rendered at 44 pt instead of 18, exceeded the width `panel_width()` had measured, and
the rate wrapped at three digits (188 → 258 px, every row out of line). Moving the space inside
the span fixed it, and `panel_width()` now measures the rate line as heart-plus-digits.
`test_pulsenest/fleet_ppg_viewer_test.py` 70/70, with four new checks: the unit above the digits, a heart
to the left of the rate, no heart beside the SpO2, and the heart red while the reading is good.

### v1.71 — 2026-09-19

**A statistics panel beside each PPG band (§4.11).** Asked for by Alex: the main values next to
each trace, in the idiom of SIGNAL STATS, in two sizes. Per signal, mean and SD over the last
second: mean, SD, min and max, always the four, computed from every sample rather than from the
decimated ones, with the population SD the lab uses so the two panels compare digit for digit.
All 24 signals of the `$M4` frame, ordered by how often they answer the question in front of you,
and the panel draws as many as fit the band and says how many it left out.

Two decisions worth recording. **The 1 s averaging window does not follow the 100 ms redraw**:
how often a number is judged is not how often it is shown, and conflating the two is the reason
the lab, the monitor and the viewer can disagree about the same board.

And the one the bench taught, three times in one session: **nothing may claim room the window
does not have.** The first version shipped a compact/full toggle whose expanded panel claimed a
minimum width for the layout; the columns are fixed width, a `QGraphicsGridLayout` that cannot
meet its minimum overflows instead of shrinking, and Alex saw three empty tables — the content
was there, the column was past the right edge. A `QScrollArea` around it only moved the table
behind a horizontal bar. The toggle is gone at his request (four statistics, always), the
minimum now lives on the **window**, and every item in a band row carries an explicit minimum.

Then three more of his observations closed it. The panel now uses **SIGNAL STATS's font family**
— which forced it to become a real HTML table, because Qt resolves that family here to a
*proportional* face and a panel aligned by padded spaces would have come apart. The rows that do
not fit are reachable by **scrollbar**, so the panel became a read-only `QTextEdit` in a proxy
item instead of a drawn label. And the **bands are equal again**: they had stopped being so
because the label asked the layout for its document's height (measured 497/497/445 for three
identical boards; 480/480/480 once the panel's preferred height is zero and every row carries
the same stretch). `test_pulsenest/fleet_ppg_viewer_test.py` 66/66; live against the three boards.

### v1.70 — 2026-09-18

**`useOpenGL` is off, and the comment that justified it was wrong on both counts.** The lab set
`pg.setConfigOptions(useOpenGL=True)` claiming it "offloads curve rasterization to the GPU
(dramatically faster … especially for >1000-point curves)". Reading pyqtgraph 0.13.7: the GPU
fast path (`PlotCurveItem.paintGL`) needs `enableExperimental`, which this project never set, and
the other OpenGL-dependent branch (5000-point chunks instead of 50) is in `_getFillPathList`, for
filled curves, which these are not. For these plots the option swapped one thing — the
`QGraphicsView` viewport, `QOpenGLWidget` instead of `QWidget` — leaving the same QPainter calls
to a different rasteriser. Then measured with the new `experiments/opengl_paint_bench.py` (same
process, same data, viewport swapped in place, timing the real `paintEvent` and the sustained
redraw rate): **raster sustains more redraws per second at every size** — ×1.58 at 3×500 points,
×1.12 at 2000, ×1.23 at 5000 — with no penalty in paint time. pyqtgraph defaults the option to
False on every platform and calls OpenGL "poorly supported with Qt+GraphicsView", and
`AxisItem.paint()`'s `picture.play(p)` — the authors' own "sometimes we get a segfault here" —
paints onto that viewport, where 18 of the lab's 28 crashes happened. It cost speed and bought
the crash site. `test_pulsenest/udp_multiboard_test.py` 100/100, `test_pulsenest/disable_plots_test.py` 13/13.

### v1.69 — 2026-09-18

**`tools/fleet_ppg_viewer.py`: one live PPG band per board (§4.11).** The window you open to see
whether a probe has moved — read-only subscriber, one `PPG_DISP` trace per board with its own Y
axis, a common seconds-ago X from arrival time, decimated to 50 Hz, coloured by `ProbeState`, one
band per MAC. It doubles as the deferred `useOpenGL` experiment: OpenGL off by default, `--opengl`
to compare, its own faulthandler log, and nothing to lose if it crashes.
`test_pulsenest/fleet_ppg_viewer_test.py`: 20/20 offline. Live against three boards: subscribed, ~11k
datagrams in, no crash.

### v1.68 — 2026-09-18

**No cell may widen the fleet monitor's table.** Reported by Alex: at SpO2 `100.00` — six
characters in a five-wide column — every column to its right shifted by one for as long as the
reading held. Fixed in a `fit()` that every numeric cell now goes through, rather than by
special-casing the value 100: the same trap was waiting in `diag` and in the HR columns at a
3-digit rate. A value too long loses decimals first (`100.00` → `100.0`, and the second decimal
of an SpO2 specified to a few percent was never information); one that still does not fit shows
`#####`, because a cut-off digit string is a different number and a monitor reporting the wrong
value quietly is worse than one saying it cannot show it. `test_pulsenest/fleet_monitor_test.py`: 23/23.

### v1.67 — 2026-09-18

**`python tools/pulsenest_hub.py --stop` (§4.11).** The hub runs detached, without a window: until now
the only way to stop it by hand was a PowerShell line filtering processes by command line. It
answers `@STOP` from a local address now and exits cleanly through `serve_forever()`. The flag
reports three distinct outcomes — stopped, nobody answered, or a hub answered and refused — the
last because a hub predating the flag replies `unknown-verb`, and calling that "nothing to stop"
while one is visibly running is worse than saying nothing. `test_pulsenest/hub_test.py`: 35/35 (four new:
non-local refusal driven through the handler, the acknowledged stop, the empty port, and a socket
that answers a refusal).

### v1.66 — 2026-09-18

**Firmware provenance that follows the binary, not the repository (§4.4).** Measured: three boards
reporting three different `build=` while running the same firmware, because a repository hash moves
when the lab script or a `.md` changes. Three changes, in order: `gen_build_version.py` now hashes
only the paths that enter the image (verified — the three boards would all have said `364ad3a`);
`CONFIG_APP_REPRODUCIBLE_BUILD=y`, plus removing the `__DATE__`/`__TIME__` from our own startup
banner, which a byte-diff identified as the *only* real source of non-determinism (68 bytes
differed between two clean builds; two builds from scratch are now byte-identical); and
`elfsha`/`idfver` in `$CFG`, the image's own fingerprint and the toolchain, which cover what git
cannot see — the unversioned per-board `sdkconfig` and the gitignored `include/wifi_config.h`,
which carries the network configuration into the binary. Frame budget measured, not estimated:
447–453 B today, +38, 223 B of margin. PC side: `UdpBoard` identity and the capture header
(`Image: elfsha … ESP-IDF …`), `fleet_monitor.py` (an `elfsha` column; `idfver` parsed but kept out
of the table on width grounds), `udp_fw_versions.py` (both). Tests 19/19, 30/30, 13/13, 100/100.

### v1.65 — 2026-09-18

**The auto-started hub shuts itself down after 5 minutes idle, instead of forever.** It had an
`--idle-exit-min` flag from the start, but `launch_hub()` never passed it and the flag's own CLI
default was 0 (never exit) -- so the only hub that ever runs in practice (the auto-started one)
never had an exit path. One instance ran 34+ hours after everyone using it was gone. New
`DEFAULT_IDLE_EXIT_MIN = 5.0` is the CLI default now; `Hub.__init__`'s own default is untouched
at 0, so nothing that builds a `Hub()` directly in a test is affected. `--idle-exit-min 0` still
means never, for a long bench session. `test_pulsenest/hub_test.py`: 30/30 (new check: idle_exit_s=0.3,
nobody subscribes, `serve_forever()` returns within 3 s). `test_pulsenest/udp_multiboard_test.py`: 100/100.

### v1.64 — 2026-09-18

**Every hub subscriber is named by its own running file, and `fleet_monitor.py` says so
explicitly.** Alex could not tell, from the old rendering of `@STATUS`, whether a row was the
hub because it came first or because the line started with the word "hub", and it never named
the file running it at all. Every real `HubClient(...)` call now passes
`pulsenest_net.script_name(__file__)` instead of a hand-typed name ("fleet_monitor" →
"fleet_monitor.py"); the hub's own `@STATUS` line gained `file=pulsenest_hub.py`; and
`fleet_monitor.py` relabels each row with an explicit `hub` / `subscriber` column instead of
passing the wire format through.

### v1.63 — 2026-09-17

**PLOTS button (§6.5.2): disable every pyqtgraph-bearing subwindow for an unattended capture.**
`faulthandler.log` has 28 native segfaults since 2026-07, 18 of them inside pyqtgraph's own paint
code (`project_signals2_crash_investigation_task`) — unacceptable for a hospital session where a
crash loses the recording. The button closes and locks the fifteen plot-bearing subwindows
(everything fed by `_refresh_plots_tick()`, plus `LIB CONFIG`) through their own existing
`toggle_xxx()`, so nothing about how a window closes is duplicated; `SIGNAL STATS`, `HW CONFIG`,
`LAB CAPTURE`, `MULTI CAPTURE` and the hub connection are untouched. State persists across a
relaunch. `test_pulsenest/disable_plots_test.py`: 13/13, offscreen.

### v1.62 — 2026-09-17

**Every running program names its own file.** With a dozen scripts in the project, the one thing
the screen could not tell you was which file drew it. The lab prefixes all 24 window titles with
the running file (`pulsenest_lab.py - HR1LAB`) through a `_win()` helper built on
`pulsenest_net.script_name()`; console tools print a first `== <file> ==  <what it does>` line
via `pulsenest_net.banner()`, ASCII-only on purpose — these lines reach a Windows console that
may be `cp1252`, where a non-ASCII character raises `UnicodeEncodeError` on the very first
`print()` (found the hard way today, in `test_pulsenest/disable_plots_test.py`'s own checks: the "●"
button-state dot is fine inside Qt, since it never reaches a console, but crashes an offline
test that prints it to redirected stdout without `sys.stdout.reconfigure(encoding="utf-8")` —
now the convention every test in `tools/` follows). The main window's title also changed from
"AFE4490 Advanced Monitor" (what it displays) to "PulseNest: a lab for the incunest_afe4490
library" (what it is for) — every algorithm window here is a mirror of that library.

### v1.61 — 2026-09-17

**A fifth UDP button state, READ-ONLY (§4.11), for when another program holds the hub's
control.** Amber, not red: data is flowing and the algorithms run exactly as in ON — what is
missing is the right to write, because another subscriber (in practice, almost always a second
lab instance) is the hub's controller. Found and fixed together: writing the regression phase for
it (`test_pulsenest/udp_multiboard_test.py` phase 11) exposed that a refused client never asked for the
control again, so a lab that lost a race stayed read-only until restarted even after the rival
closed; `HubClient` now re-claims every `CTRL_RETRY_S` while it wants the control and lacks it.

### v1.60 — 2026-09-16

**The hub (§4.11): `pulsenest_hub.py` owns the data port and fans the boards' stream out to
read-only subscribers; the lab is its first subscriber and its controller.** A unicast datagram
reaches one socket, so until now every bench tool needed the lab closed and nothing could watch
the boards from another PC. The hub forwards each datagram verbatim behind an `@FROM <ip>` line;
one controller at a time (local only by default), everyone else read-only by construction; a
`$CFG` cache replayed to newcomers (live boards only) and on a board's return; ping/pong liveness,
never the data stream; no `SO_REUSEADDR`. `pulsenest/hub_client.py` is the shared client
(auto-starts a local hub, detached, with `python.exe`). In the lab, `_udp_reader` takes its
datagrams from the client and every UDP command goes through `_hub_send()`; an unsolicited `$CFG`
no longer lands in the Lab Capture notes. `udp_fw_versions.py` runs next to the lab now;
`udp_cmd_latency.py` and `tia_linearity_sweep.py` claim the control; new `tools/fleet_monitor.py`.
`test_pulsenest/hub_test.py` 27/27, `test_pulsenest/udp_multiboard_test.py` with the hub in the middle 93/93. The
5005/5006 unification is settled as "not on its own" (§4.11, last paragraph).

### v1.59 — 2026-09-16

**One source of truth for the UDP ports: `pulsenest/net.py` (§2).** `UDP_DATA_PORT` (5005, the
host's listening port) and `UDP_CMD_PORT` (5006, each board's) were copied by hand into five
programs — the lab, `tia_linearity_sweep.py`, `tools/udp_cmd_latency.py`, `tools/udp_fw_versions.py`
and `test_pulsenest/udp_multiboard_test.py` — and the firmware's copy sits in a gitignored file, so nothing
tracked held the number. All five import the module now; `python pulsenest/net.py` verifies the
local `wifi_config.h` against it. The lab's `UDP_DEFAULT_PORT` is renamed `UDP_DATA_PORT`: the
two are the listening port of each END of the link, and the old name hid that. Phase 0 of the
hub / read-only subscribers work (§4.11); no behaviour changes.

### v1.58 — 2026-09-16

**Why SPEC loses beats that BPF keeps: the threshold is referenced to zero (§5.3.0).** Alex saw it
on the HR1LAB rows and named the mechanism — the running max decays towards zero rather than
towards the floor of the waveform, so whatever DC the front end leaves behind modulates the
detection margin. Measured as `0.6 + 0.4 x b/A`: SPEC spans 0.27–0.685 of the pulse amplitude
across one capture, BPF 0.25–0.505. The nominal 0.6 is never 0.6 in either.

### v1.57 — 2026-09-16

**The forensics ground truth follows the rate, and τ is measured at 40 bpm (§5.3.3).** The
reference peak picker had a fixed 0.7 s refractory — an 85 bpm ceiling that halved the beat count
from 140 bpm up and turned the "extra detections" column into noise; it is now estimated from the
signal in two passes. `replay()` rejects unknown parameters instead of silently producing a flat
sweep. The 40 bpm capture that this made scoreable closes the last unmeasured cell of the τ table:
clean signal is indifferent to τ, the perturbed stretch would have lost 29 % of its beats at the
old 20 s, and 1.5 s stays as the default.

### v1.56 — 2026-09-16

**The Lab Capture progress bar reads in seconds as well as samples (§7.13).** Nothing about the
capture changes — it is still controlled, stored and reported in samples — but the bar now shows
`count / target  (s / s)` alongside. The trigger is the perturbed-MS100 campaign: the presses are
annotated in wall-clock seconds in the pre-notes, and the operator had no reading in those units
while recording. The rate comes from that capture's `$CFG` rather than a constant, so a board at
any PRF of the catalogue reports its own seconds.

### v1.55 — 2026-09-15

**HR1's running-max decay default follows lib v0.93: 20 s → 1.5 s (§5.3.0), and
`experiments/hr1_streak_forensics.py` is the forensics that closed it (§5.3.3).** Three boards recorded
the same subject for 30 s on clean signal and two of them lost `hr1_sqi` for one ~5.8 s run while
HR2/HR3 never flinched. Replaying SPEC off the capture puts the whole streak on a single missed
beat — 56 % of the previous beat's amplitude, reaching 85 % of a threshold still held up by a peak
4.5 s old — whose doubled RR interval then occupies the 5-interval buffer for five beats. The
board that never failed is the one whose beat-to-beat amplitude CV was 23 % against 37 % and 43 %
on the two that did. τ = 1.5 s recovers every missed beat on all three with zero extra detections,
which matches independently what the perturbed MS100 sweep measured on 2026-09-08. Only the
mirrored default and its tooltips change in the script; the algorithm is untouched.

### v1.54 — 2026-09-15

**Firmware 0.12: diagnostics in their own datagrams; `frm/dgram` over data datagrams (§4.8).**
Alex did not want `$TIMING`/`$TASK` sharing datagrams with the measurements, and named the two
risks: a diagnostic line growing past the MTU, and metrics silently assuming five data frames per
datagram. The analysis found the MTU covered by the slot size (288 B) and the `static_assert`,
and exactly one such assumption — `note_gap()`'s air/queue split — plus a stronger reason: the
burst took 5 of the 64 data slots and could make the firmware drop *measurements* when the queue
was near full. Firmware 0.12 gives the console tee its own queue, drained by `UDP_Task` into a
separate datagram right after each data batch (no new task, no network call on the acquisition
task, 2.3 kB RAM, +0.2 % datagrams). The invariant "a data datagram carries exactly
`UDP_BATCH_SIZE` frames, except a batch closed by the 12 ms timeout" now holds, so `partial` and
the gap classification are exact. Script: `data_datagrams` counter, `frm/dgram` divides by it
(reads 5.00). `# STAT` gains `diag_dropped=`. Checks: `udp_multiboard_test.py` 93/93.

### v1.53 — 2026-09-15

**`partial` stops counting the diagnostic lines (§4.8), and `$TASK` reaches the console (§7.5).**
Alex asked what the number after `partial` in `# NET` meant, having seen it climb by 4 every 10 s
on a link with `gaps air 0 queue 0 bad_chk 0`. It was not stuttering: the library emits five
diagnostic lines every 5 s and they share the data queue with the frames, so they take slots in
two consecutive datagrams. Measured over 25 s of three boards: 26 datagrams flagged, every one of
them with the full five lines, zero genuine short batches. The counter now needs `n_data > 0 and
n_lines < UDP_BATCH_SIZE`. Same class of fix as `dropped` → `not_active` in v1.49: a counter whose
name promises a fault it is not measuring costs attention on every read. Separately, `$TASK` and
`$TASKS_END` are now echoed to UDP COM like `$TIMING` — the three lines travel together and only
one of them was visible. Checks: `test_pulsenest/udp_multiboard_test.py` phase 10, 89/89.

### v1.52 — 2026-09-15

**UDP COM: the data line stops scrolling (§7.5).** Alex's proposal: a repeated measurement line
should overwrite the previous one instead of advancing. At ~500 frames/s the console held one
second of history, so the lines that are actually read — `# NET`, `$CFG`, `$ERR`, `$TIMING`, bad
checksums — were gone before they could be seen. A `VIEW` combo offers three modes instead of a
switch between old and new: `LIVE + EVENTS` (default, live line in a fixed field under the header,
console for events only, 2000 blocks ≈ hours), `LIVE AT BOTTOM` (live line rewritten as the
console's last row, events above it) and `SCROLL` (the pre-v1.52 behaviour, for reading frame by
frame). Only the last data frame per drain tick is displayed: one Qt operation per tick instead of
~100. Events are never diverted — `_is_data_line()` sends only `$M…` frames to the live line.
Checked offscreen in `test_pulsenest/udpcom_view_test.py` (19 checks).

### v1.51 — 2026-09-15

**ESP32 TIMING over UDP, with the SPI cost on its own row.** The ESP-IDF port of the firmware
exists to cut the SPI overhead of the sample read (Arduino: 4 × `SPI.transfer(uint8_t)` per
4-byte frame; IDF: one transmit), and nothing measured it: `cycle` lumps SPI with every
algorithm. Library v0.92 appends `spi_mean,spi_max` to `$TIMING` and firmware 0.11 tees the
library's console lines into the UDP data stream, so the window works on a bench with no
UART. Script: parser accepts 15 or 17 values, new `SPI (6 frames)` row in Task A, and
`$TIMING`/`$TASK`/`$TASKS_END` are taken from the ACTIVE board only (before, every board's
frame overwrote the window every 5 s).

### v1.50 — 2026-09-15

**Stream discontinuities — one event that restarts every buffer (new §4.10).** From Alex's
BACKLOG note: after a power cycle, the RESET ESP32 button or a change of UDP board "the plots
go crazy at the start". Three faults, one cause — nothing in the script knew the stream had
restarted: the LAB/TEST windows froze (no counter above the last seen) or re-processed the
whole 10 s buffer with another board's samples; PI LAB's time origin made time negative; the
restart was undetectable over UDP (the start banner is printed before WiFi is up). Now
`PPGMonitor._on_stream_discontinuity()` fires on a counter going back > 10 s (before
decimation; the signal that needs no `#` line), on the banner or `# RESET_REASON` of the
active source, and on any source change; it refills the monitor's 34 rolling buffers in place,
notes the event in a running LAB CAPTURE (post-notes, `# event @row N`), and calls
`on_stream_discontinuity()` on the ten windows that hold state. Parameters, gap counters and
the live frame mode are untouched. Test: `test_pulsenest/udp_multiboard_test.py` phase 9 (+15 checks).

### v1.49 — 2026-09-15

**`# NET`: the per-board counter `dropped` is renamed `not_active` (§4.8, §7.5).** Asked by Alex
on the first bench session with three boards at once: the ACTIVE board showed `dropped 101042`
and it read like packet loss. It never was — it counts the lines of a board that were received
while it was not the active source and therefore not forwarded to the algorithm pipeline
(decision D2), cumulative since registration. A counter whose name suggests a fault it does not
measure costs attention every time the line is read, so the name now says what it is. Snapshot
key and `test_pulsenest/udp_multiboard_test.py` renamed alike; behaviour unchanged. Same session, for the
record: first `# NET` reading with the bench on firmware 0.10 / library v0.91 — 100.3 dgram/s,
5.00 frm/dgram, `maxlen` 271/270/269 B, 0 gaps, 0 bad checksums on all three boards.

### v1.48 — 2026-09-14

**Text only: every remaining claim that the firmware boots in `$M3` corrected — no behaviour
change.** v1.47 moved the boot default to `$M4` but left nine comments and tooltips in the
script (MULTI CAPTURE START, the frame-mode combo, the live-recording header, the frame-mode
watchdog docstring, `send_cmd_to_ip()`, `start_multi_capture()`) and the §4.8 F3 paragraph saying
the opposite. Found while resolving a
three-way contradiction: the source says `$M4`; the boards on the bench still run a build older
than v1.47, so they really do boot in `$M3` — which is what the BACKLOG note "sometimes `$M3`
is sent by default" was observing; and the script text described the old default. The `$MODE`
sent to each board at MULTI CAPTURE start is kept: it is still what covers a board switched by
another host, or one not yet reflashed.

### v1.47 — 2026-09-10

**The firmware boots in `$M4` with HGAC on, and the script stops writing to the board on restart —
new §4.9, §4.2 and §6.5.1 updated.** Three decisions, taken together:

1. `g_incunest_frame_mode` boots at `$M4` instead of `$M3` (PulseNest's `main.cpp`, not the
   library). Verified on hardware with no script running: the first data frame after boot is `$M4`
   and 3005 of 3005 frames were `$M4`.
2. `start_incunest()` calls `afe.setHgacEnable(true)`, so the board decides. Verified by reading
   `hgac_enable=1` back from the board after a boot with nothing asking. The library default stays
   `false` for the clinical firmware.
3. The banner handler keeps its two queries and loses both writes; the `$LCFG?` query becomes
   unconditional. `_auto_enable_hgac()` is deleted rather than left unused — a function that writes
   to the board and nobody calls invites being wired back by accident. The frame-mode watchdog now
   only chases a mode the user asked for in this session.

### v1.46 — 2026-09-09

**Multi-board UDP, phase F3 — simultaneous capture (§4.8 F3, new §7.20).** New module-level
`LabCaptureWriter`, extracted from `PPGMonitor._write_lab_capture_row` and the `_lab_capture_*`
attributes, so the single capture and the new multi-board capture share one copy of the column
indexing; `is_lab_capturing` becomes a read-only property over it. New `MultiCaptureWindow` and
its sidebar button record several boards at once, one CSV per board, written from per-board
reader queues (`UdpBoard.capture_q`, bounded, overflow counted) by
`PPGMonitor._drain_multi_capture()` on the main thread — so the ACTIVE board is not special and a
source switch mid-run does not affect a capture. Every multi-board CSV carries `HOST_T_US`, the
arrival time of the datagram on this PC (D6). New module-level `frame_xor_ok()` validates the
checksum on that path, which the drain's inline check does not cover; rejected frames are counted
per board and never written. Starting a capture sends the requested frame mode to each selected
board (`send_cmd_to_ip()`), without which their 13 analog columns would all be `-1`.

**Fix: a capture asked for N samples wrote N + 5.** The auto-stop is deferred with
`singleShot(0)`, so the drain wrote out the frames already queued. Measured at exactly 605 rows
for a target of 600 on three runs each side of the refactor, so a pre-existing defect rather than
a regression. `LabCaptureWriter.write_row()` is now self-limiting and the row count is exact;
continuous captures (`target = 0`) are unaffected. Row formatting was verified identical to the
pre-refactor implementation over 54 real and synthetic frames × 2 column specs.

### v1.45 — 2026-09-09

**Multi-board UDP reception, phase F2 — SOURCE selector (§4.8 F2, §4.1, §6.1).** New combo under the
UDP button listing `SERIAL COMx` and every board seen on the UDP port with its state (ACTIVE /
PRESENT / LOST, colour-coded), rebuilt at 1 Hz from the board registry. Picking an item switches
the pipeline source (`_select_udp_source()` / `_select_serial_source()`); the previous board's queued
lines are discarded and HW CONFIG is refreshed via `$CFG?`. The chosen board is remembered by MAC
(`PPGMonitor/udp_preferred_mac`) and promoted automatically on a later start once it identifies
itself, unless the user has already picked a source by hand (`_udp_auto_promote()`, which also
carries the v1.44 DHCP follow). The UDP button gains a red **LOST** state mirroring the active
board (`_set_udp_button()` now paints OFF / LISTEN / ON / LOST). Test: phases 4–7 of
`test_pulsenest/udp_multiboard_test.py`.

### v1.44 — 2026-09-09

**Multi-board UDP reception, phase F1 — new §4.8.** `_udp_reader` demultiplexes datagrams by source
IP into a board registry (`UdpBoard`, `_udp_boards`, `udp_boards_snapshot()`), identifies each
board by the MAC in its `$CFG`, and forwards the **active board only** to `_udp_queue`. Other boards
are queried with `$CFG?` from the reader thread, counted and dropped before the pipeline. A silent
active board is flagged LOST and never replaced automatically; a board returning from a new DHCP
lease with the same MAC is followed. Per-board network counters (datagrams/s, frames per datagram,
kbit/s, longest frame, partial batches, gaps split into air-lost datagrams vs ESP32-queue drops,
bad checksums, not-active lines) posted every 10 s as `# NET` lines in UDP COM (§7.5). Gap detection
is now per board: with two boards on the port, 19.4 % of the shared counter's deltas crossed a
board boundary and were either counted as false gaps (counters close) or silently discarded
(counters far apart, the normal case), which made the detector blind to whole datagrams lost on the
air. Measured with `experiments/udp_gap_algo_compare.py`; see §4.8.
Constants `UDP_BATCH_SIZE`, `UDP_LOST_TIMEOUT_S`, `UDP_NET_SUMMARY_S`, `UDP_CFG_RETRY_S`,
`UDP_CFG_MAX_REQUESTS` (§3). Cross-references in §4.1 and §4.7. Test:
`test_pulsenest/udp_multiboard_test.py`.

**Fix: the crash handler (§2.1) opened `crash.log` with the console code page.** On Windows
(cp1252) any traceback containing an arrow or a Greek letter from a log message raised
`UnicodeEncodeError` inside the handler and the traceback it existed to record was lost. Now
`encoding="utf-8", errors="replace"`.

### v1.32 — 2026-09-04

**Fix: quick RF1/RF2 combos in the SIGNAL STATS header froze in frame modes `$M1`–`$M3`.**
`_on_cfg_frame_received()` only wrote `_last_hgac_rf` when it was still `None`, so `$CFG` acted
as a one-shot seed. In `$M4` that was invisible (fields 34/35 refresh it every sample), but in
`$M1`–`$M3` — where those fields do not exist — `$CFG` is the only source, so the header combos
stayed at the first value read while HW CONFIG (fed unconditionally by `update_from_cfg()`)
followed every RF change, whether from HGAC or a manual `$SET`. The `is None` gate is gone; see
§6.3.1 points 6 and 7.

Also in `_sync_quick_hw_controls()`: `_quick_rf_shown` is now advanced only when both combos
actually displayed the value, so a `findText()` miss is retried on the next render tick instead
of being recorded as shown.

**Fix: the sidebar frame mode was an assumption, never a measurement — new §6.5.1.** Reported as
"the board boots in `$M3` but the script says `$M4`". The script displayed `frame_mode` (from the
.ini, default `$M4`) while the ESP32 always boots in `$M3`, and every mechanism meant to reconcile
the two could fail silently:

- `_on_cfg_frame_received`'s sibling banner handler hardcoded `self.frame_mode = "M4"` **before**
  the block 22 lines below read `self.frame_mode` to "restore the saved frame mode" — so the
  restore always sent `$M4` and overwrote the saved setting, whatever the user had picked.
- `_send_frame_cmd()` returned silently when `_is_cmd_ready()` was false, leaving the combo
  advertising a mode never requested of anyone.
- `$MODE` has no checksum and its `# Frame mode: ...` confirmation was only logged, never checked:
  one lost datagram meant permanent divergence.
- If the `# incunest_afe4490 started` banner did not reach the **active** transport's queue
  (`_is_active`), the entire post-reset sequence was skipped — `$MODE`, `$CFG?` *and* the HGAC
  re-enable — with nothing in the log.
- Even on the happy path there was a ≥500 ms + RTT window per reset with the firmware in `$M3`
  and the UI claiming `$M4`. A Lab Capture started in that window silently records `-1` in every
  `$M4` column (`_write_lab_capture_row()`'s fallback for absent fields).

Now field 0 of every data frame is tracked as `_frame_mode_live`, the combo mirrors it, and a
mismatch persisting >1 s re-sends `$MODE` (max 5, logged) — which closes all of the above at once,
whichever message was lost. The hardcoded `"M4"` is gone, so the saved mode is genuinely restored.
Data parsing was never affected: it has always been driven by field 0 (`lib_id`).

Not done: `_post_reset_cfg_pending` (set on `_reset_esp32()`, cleared on the banner, **never
read**) is still dead code — it was the intended fallback for the missed-banner case, now covered
by the `$MODE` retry, but `$CFG?` and the HGAC re-enable still have no fallback of their own.

### v1.31 — 2026-08-26

**`SpO2LocalCalc` had drifted from the firmware it exists to replicate — found while tabulating
every EMA time constant in the library.** SPO2LAB compares `R_loc` against `R_fw` to derive the
calibration coefficients, so each of these made that comparison invalid:

| Constant | Was | Now | Firmware source |
|----------|-----|-----|-----------------|
| `_DC_IIR_TAU_S` | 1.6 s | **2.0 s** | `spo2_ema_mean_tau_s` |
| `_AC_EMA_TAU_S` | 1.0 s | **6.0 s** | `spo2_ema_var_tau_s` |
| `_WARMUP_S` | 5.0 s | **18.0 s** | `spo2_warmup_s` |

- **Seeding added** (`dc = x`, `ac2 = 0` on the first sample): the firmware has done this since
  lib v0.55 to remove a warmup bias that inflates AC² — the Python replica still ramped from
  zero. This was an algorithmic difference, not just a constant.
- Class docstring rewritten: it claimed `spo2_a=104, spo2_b=17` while the code already had
  114.9208 / 30.5547, and named `_update_spo2()` (renamed `_spo2_update()` in the library).
- `_SPO2_MIN_DC` documented as having **no firmware counterpart** (the DC gate moved to RSQM in
  lib v0.42); kept deliberately as a divide-by-small guard for replaying older captures.

Library side (`incunest_afe4490.h`): the SpO2 state comment still documented `τ_mean` as 1.6 s and
`τ_var` as 1.0 s — corrected to 2.0 s / 6.0 s, with the ISO 80601-2-61:2026 Annex JJ.2 d)
justification for the 6 s minimum added inline. Comment-only, no behaviour change, so no library
version bump; `incunest_afe4490_spec.md` already documented the correct values.

**Impact:** calibration points captured in SPO2LAB before this change are not comparable with new
ones — the local R was computed with a 1.0 s AC window instead of 6.0 s.

### v1.30 — 2026-08-24

**Quick HW controls in the SIGNAL STATS header: `HGAC`, `RF1`, `RF2` — see §6.3.1.** Alex wanted
the two RF values visible without opening HW CONFIG, and editable without a Set button. Two
findings shaped the result:

- The value was already tracked (`_last_hgac_rf`, from `$M4` fields 34-35) but **only while HW
  CONFIG was open** — the tracking block was inside `if self.hw_config_window is not None`, so
  the data was only followed when the window you wanted to avoid opening was open. Now tracked
  unconditionally; the coalesced `$CFG?` mirror into HW CONFIG's combos stays conditional.
- **A pair of RF combos alone would have been unusable.** `_auto_enable_hgac()` sends
  `$SET,hgac_enable,1` on every firmware start, and HGAC v1 is RF-only actuating on
  `APPLIED||AMB_SATURATING`, so any manual RF would revert within ~200 ms. Hence the third control:
  the `HGAC:` combo is what hands RF over to the user, and the RF combos grey out while HGAC
  owns them.

- New `PPGMonitor.send_set(key, value, log_prefix, suppress_cfg_note)`: single source of truth
  for the `$SET` payload + XOR checksum, previously duplicated in `HWConfigWindow._send_set()`,
  `LIBConfigWindow._send_set()` and `_auto_enable_hgac()`. `HWConfigWindow._send_set()` now
  delegates to it; `LIBConfigWindow._send_set()` deliberately left alone (different
  "not connected" message, confirms via `$LCFG`, and does not clear `_cfg_notify_lab_capture`).
  `suppress_cfg_note=False` exists for `$LCFG`-confirmed keys so the flag is not left cleared
  for an unrelated later `$CFG`.
- `_WheelBlockFilter` gained `always=False`; the quick controls use `always=True`.
- `$CFG` handler seeds `_last_hgac_rf` from `tia1`/`tia2` when unset, and re-evaluates the
  `ENSEPGAIN` gating of RF1. `$LCFG` handler caches `hgac_enable` into `_hgac_enabled`.
  (The "when unset" part was a bug — fixed in v1.32, see §6.3.1 point 6.)

### v1.29 — 2026-08-24

**`LabCaptureWindow` gains `RF1_OHM`/`RF2_OHM` — the `_COLS` list still stopped at
`CH_MASKS` (index 33) even though `main.cpp`'s `$M4` frame has carried the actual
per-sample RF (indices 34-35, string, e.g. `"500K"`) since lib v0.37.** Found while
deciding which columns to keep for a multi-subject capture database: without a per-sample
RF value there is no way to correlate a PPG/SpO2/HR transient with an RF change, and
`V_TIA`/`I_PD` alone can't be used to reconstruct it (`RF = V_TIA / I_PD` needs both, and
only `V_TIA_LED1/2` was being kept).

- `_COLS` gained `RF1_OHM`, `RF2_OHM` (indices 34-35, `FW_RF1_OHM`/`FW_RF2_OHM`). Optional,
  checked by default, same "-1" fallback outside `$M4` mode as the other `$M4`-only columns.
- §4.2 `$M4` frame table extended to document all 13 analog/RF fields (was documented as
  11, missing the 2 RF fields that were already being sent).
- **Caught before use (same session, Alex):** the first version of this change wrote the
  wire string (`"500K"`) straight to the CSV, like every other column does — but unlike
  every other column, that value is not a plain number, so no time-series/plotting tool
  can read it, which defeats the whole point of adding it. `_write_lab_capture_row()` now
  converts it to ohms via `_RF_STR_TO_OHM` before writing the row (see §7.13).
- **Also caught before use (Alex): the frame field itself was named `HGAC_RF1`/`HGAC_RF2`,
  wrongly implying HGAC always computes the value** — it's just the live RF config, which
  a manual `$SET` can set too. Renamed end-to-end: `incunest_afe4490.h`'s
  `AFE4490DebugData::hgac_rf_led1/led2` → `rf_led1/led2` (lib v0.81), `main.cpp`'s frame
  comments, and this CSV column (`HGAC_RF1/RF2` → `RF1_OHM/RF2_OHM`, keeping the `_OHM`
  suffix from the point above). The `$M4` wire field itself is now documented as `RF1`/`RF2`
  (§4.2) — same rationale, no HGAC implication.

### v1.28 — 2026-08-22

**`LabCaptureWindow` gains the 11 `$M4`-only columns — found missing while investigating the
switched-RC settling fix (lib v0.79).** Alex needed `OT_LED1` at full temporal resolution to
verify a 9-sample settling window and found it wasn't selectable anywhere: `SAVE DATA` has the
column in its header but the row data is decimated by `spin_decim` (documented behaviour, not a
bug — `_write_lab_capture_row()` runs *before* decimation, at the full 500 Hz, so it's the correct
tool, but its `_COLS` list predates `$M4`'s extra fields).

- `_COLS` gained `V_TIA_LED1/2/ALED1/2`, `I_PD_LED1/2/ALED1/2`, `OT_LED1/2`, `CH_MASKS` (indices
  23-33, matching `main.cpp`'s `$M4` frame layout). All optional, unchecked-by-default behaviour
  unchanged for the existing columns.
- These new columns read `"-1"` (the existing out-of-range fallback in `_write_lab_capture_row()`)
  when the active frame mode isn't `$M4` — noted in the class docstring and this section, since the
  generic per-checkbox tooltip ("Optional column: X") doesn't say so.
- No change to `SAVE DATA` — it remains decimated by design; `LabCaptureWindow` is the tool for
  full-rate, short-transient captures like a settling window.

### v1.27 — 2026-07-24

**Mirrors lib v0.45: new `ProbeState.PROBE_SATURATING = 3`, split out of `PROBE_NOT_APPLIED`.**

- `PROBE_SATURATING = 3` added to the local `ProbeState` ordinal mirror in `SpO2TestCalc`,
  `HR1TestCalc`, `HR2TestCalc`, `HR3TestCalc` (each already gates on `!= PROBE_APPLIED`, so no
  other code change needed in these classes — `PROBE_SATURATING` is excluded automatically,
  same as before).
- `AFESweepTestWindow._PROBE_STATES` combo gained the `(3, "PROBE_SATURATING")` entry, and its
  tooltip text updated, so the offline verification tool can select/check the new state.
- SIGNAL STATS `ProbeState` cell: new `_PROBE_SATURATING_BG` (orange `#7A3D00`), distinct from
  `PROBE_NOT_APPLIED`'s amber — a saturating channel means signal is present but out of range,
  a different diagnostic situation from "no probe applied" that previously shared the same
  amber color. *(2026-08-10: recolored to blue `#0050A0` at Alex's request.)*
- `ProbeState` row tooltip (SIGNAL STATS table) rewritten to document the new priority order
  (DISCONNECTED > SATURATING > NOT_APPLIED > APPLIED) and that SATURATING does not imply a
  patient is present.
- `rsqm_ot_thr` tooltip in `LIBConfigWindow` clarified: only checked once the channel is
  already known `CH_VALID_RANGE` — an invalid/saturated channel is `PROBE_SATURATING` regardless of
  this threshold.

### v1.26 — 2026-07-23

**Follow-up to v1.25: the SIGNAL STATS `ProbeState` tooltip was missed when `rsqm_ot_thr`'s
default was widened.** Found by Alex.

- `ProbeState` row tooltip (SIGNAL STATS table) still hardcoded the old `8.5×10⁻⁵` threshold
  in both the NOT_APPLIED and APPLIED descriptions. Updated to `1.0×10⁻⁴`, matching the
  current `rsqm_ot_thr` default (`incunest_afe4490.h:765`) and the `LIBConfigWindow` tooltip
  fixed in v1.25. APPLIED description also now explicitly notes `rsqm_ot_thr` is
  runtime-configurable via `$LCFG` (it wasn't clear from the old wording that this was a
  live-adjustable parameter, not a fixed constant).

### v1.25 — 2026-07-19

**Mirrors lib v0.44-experiment: `rsqm_ot_thr` tooltip updated for widened default.**

- `LIBConfigWindow._PARAMS` tooltip for `rsqm_ot_thr` updated: default widened 8.5e-5 → 1.0e-4.
  Reason: first real-HW test on the OT-domain experiment (CONTEC MS100 simulator, probe
  applied) found `probe_state` never reached PROBE_APPLIED at 8.5e-5 — the simulator is very
  sensitive to probe placement and OT frequently read above that value with the probe on.
  Practical mitigation, not an empirical calibration with a real probe/patient. The actual
  runtime default lives in firmware (`incunest_afe4490.h`); this is a display-only change —
  the spinbox default is populated from `$LCFG` readback, not hardcoded here.

### v1.24 — 2026-07-16

**Mirrors lib v0.42-experiment: same `probe_state` design as v1.23's SpO2 applied to
HR1TestCalc/HR2TestCalc/HR3TestCalc.**

- `HR1TestCalc.update()`, `HR2TestCalc.update()`, `HR3TestCalc.update()` all gain a
  `probe_state` parameter (RSQM's `ProbeState` ordinal, 0/1/2 = DISCONNECTED/NOT_APPLIED/
  APPLIED — same class constants added to all three: `PROBE_DISCONNECTED`/`NOT_APPLIED`/
  `APPLIED`) — consumed, never computed internally, matching §5.1's design exactly.
- While `probe_state != PROBE_APPLIED`: `reset()` runs every sample (idempotent, no stored
  "previous probe_state"), and `hr_bpm`/`hr_sqi` are forced to `nan`/`0` — unifying the `NaN`
  sentinel across all 4 mirror classes (SpO2/HR1/HR2/HR3). HR1's and HR3's gap-detection logic
  (via `sample_counter`) still runs regardless of `probe_state` — it tracks frame continuity,
  not finger presence, so it must not be gated by it.
- Call sites updated to thread `probe_state` through: `HR1TestWindow`/`HR2TestWindow`/
  `HR3TestWindow`'s `_process_csv_offline()` offline loaders (new `rows_probe_state` column
  parsed alongside `rows_ot_led1`); `HR2TestWindow.update_algorithms()` (new
  `data_probe_state` parameter, threaded from its `PPGMonitor` caller); the raw-frame live
  feeds — HR1's `$M4`-gated fast path, HR3's `$M3`/`$M4`/`$M2`/`$M1` branches (`$M1` carries no
  `ProbeState` field at all, so `PROBE_DISCONNECTED` is hardcoded there, matching
  `data_probe_state.append(0)` in the same branch).
- `HRFFTCalc`/`self.hr3_calc` (the separate "HR3LAB" diagnostics class — confirmed via code to
  have no inheritance relationship with `HR3TestCalc` despite similar naming) deliberately
  left untouched, out of scope, same as the OT-domain migration before it.
- Native test suite (`incunest_afe4490` lib v0.42): `test_hr1/hr2/hr3.cpp` each gained
  `test_hr1/hr2/hr3_not_applied_resets` (feeds a converged valid signal, forces
  `PROBE_DISCONNECTED` for 1000 samples, asserts `sqi=0`/`nan` + state reset, then asserts a
  fresh buffer/interval-count is required after returning to `PROBE_APPLIED`, and again for
  `PROBE_NOT_APPLIED`). 36/36 native tests (test_biquad pre-existing unrelated failure),
  `py_compile` clean. See §5.2–§5.4.

### v1.23 — 2026-07-16

**Mirrors lib v0.41-experiment: presence detection fully delegated to RSQM; `NaN` replaces
`-1.0f` as the invalid-output sentinel, unified across warmup/not-applied/division-guard.**

- `SpO2TestCalc.update()` gains a third parameter, `probe_state` (RSQM's `ProbeState` ordinal,
  0/1/2 = DISCONNECTED/NOT_APPLIED/APPLIED) — consumed, never computed internally. Removes
  `spo2_min_ot_dc` (the v1.22 "no-signal" floor) entirely: while `probe_state != PROBE_APPLIED`
  (both NOT_APPLIED and DISCONNECTED treated identically), internal state
  (`_dc_ir`/`_dc_red`/`_ac2_ir`/`_ac2_red`/`_sample_count`) resets every sample (idempotent —
  no "previous probe_state" stored), and `pi`/`spo2`/`spo2_r` become `nan`.
- `FW_SPO2_MIN_OT_DC`/`FW_SPO2_AC_DIV_EPS` collapsed into a single `FW_SPO2_DIV_EPS` (`1e-9`,
  not user-adjustable) — a purely numerical division-safety guard on `dc_ir`/`dc_red`/
  `rms_ac_ir` (the actual divisors), now that presence detection is `probe_state`'s job.
- Output contract unified: `sqi==0` now always means `spo2`/`spo2_r`/`pi` are `nan`, across all
  three invalid paths (warmup, not-applied, division guard) — previously only some paths
  produced `nan`, others left the dict's values from the last successful call.
- UI: the "Min OT DC [ppm]" spinbox (added in v1.22) removed entirely — no presence-detection
  parameter remains in SpO2TestWindow's panel, back to the original 5 (a, b, DC τ, AC τ,
  warmup). CSV loader and live feed now also read/pass `ProbeState` (already-parsed column)
  into `SpO2TestCalc`.
- Native test suite (`test_spo2.cpp`, `incunest_afe4490`): `test_spo2_low_dc_invalid` replaced
  by `test_spo2_not_applied_resets` (feeds a converged valid signal, forces
  `PROBE_DISCONNECTED` for 1000 samples, asserts `sqi=0`/`nan` outputs/EMA reset, then asserts
  a fresh warmup is required after returning to `PROBE_APPLIED`, and again for
  `PROBE_NOT_APPLIED`). 7/7 `test_spo2` + 33/33 other native tests, ESP32-S3 build OK.

### v1.22 — 2026-07-15

**Mirrors lib v0.40-experiment: removed the `spo2_min_i_pd_a` "no-finger" gate added in
v1.19.** Analysis showed it rarely detected an actual no-finger condition (a transmittance
probe with no finger shows HIGH OT, not low i_pd) and mostly duplicated, with a
weaker/uncalibrated criterion, RSQM's own `PROBE_DISCONNECTED` classification.

- `SpO2TestCalc.update()` simplified to `(ot_ir, ot_red, fs)` — no more `i_pd_ir`/`i_pd_red`.
- Replaced by `spo2_min_ot_dc` (A/A, `1e-6` placeholder default), applied only to
  `dc_ir`/`dc_red`. AC keeps a separate, non-user-adjustable numerical guard
  `FW_SPO2_AC_DIV_EPS` (`1e-9`, on `rms_ac_ir` only) — conflating the two into one shared
  threshold was tried first and broke 4/7 native `test_spo2` cases (AC legitimately gets tiny
  at low PI, e.g. PI=0.5% on typical DC gives AC≈7e-8, far below a physiologically-motivated
  DC floor).
- UI: "Min I_PD [µA]" spinbox → "Min OT DC [ppm]" (`_spin_min_ot_dc_ppm`), tooltip rewritten.
- CSV offline loader and live feed for SpO2TestWindow no longer read/pass
  `I_PD_LED1`/`I_PD_LED2` (still parsed/displayed elsewhere — SIGNAL STATS, AFESweepTestWindow
  — just no longer fed to `SpO2TestCalc`).
- Native test suite: `test_spo2.cpp` test 2 renamed `test_spo2_no_finger_invalid` →
  `test_spo2_low_dc_invalid`, now feeds flat OT below `spo2_min_ot_dc` instead of low i_pd.
  7/7 `test_spo2` + 33/33 other native tests pass (see incunest_afe4490_spec.md v0.40
  changelog for the library-side change).

### v1.21 — 2026-07-15
- SIGNALS2 (`PPGSignals2Window`): `spin_window_s` (the "Window (s)" duration spinbox)
  font-size increased 32px → 40px, then further to 56px (first bump read as still too small)
  + `setMinimumHeight(64)` so the larger glyphs aren't clipped. Slot-3 curve/dot color changed
  from pink `#FF66FF` to red `#FF4444` (`_SLOT_COLORS`) — same red tone already used elsewhere
  in the app for LED2/RED curves, for visual consistency.
- Clarified after the fact: the "font still too small" feedback was actually about the 9
  signal-selection combos (`_COMBO_STYLE`), not `spin_window_s`. Combo font-size doubled
  17px → 34px; each graph's combo-group column widened `setFixedWidth` 220px → 420px so
  long signal names (e.g. `V_TIA_ALED1`) aren't clipped at the larger size. Slot-1
  color changed from white `#FFFFFF` to yellow `#FFDD44` (`_SLOT_COLORS`) — same yellow tone
  used elsewhere in the app (e.g. SpO2 fw curve).
- Both sizes walked back down: `spin_window_s` font-size 56px → 37px (one third smaller);
  combo font-size 34px → 18px, with the combo-group column reverted 420px → 220px (18px is
  close enough to the original 17px that the wider column is no longer needed).
- Combo font-size nudged back up 18px → 28px; combo-group column widened 220px → 360px
  (scaled proportionally) so long signal names stay readable at 28px.
- `_COMBO_STYLE` (fixed constant) → `_combo_style(color)` (static method): each combo's own
  displayed text is now tinted with its slot's `_SLOT_COLORS` entry (yellow/cyan/red),
  matching its plotted curve. The dropdown list itself stays neutral `#E0E0E0` so all entries
  remain legible regardless of slot.

### v1.20 — 2026-07-15
- Added `faulthandler.enable(file=..., all_threads=True)` at module top (before any other
  import), writing to `faulthandler.log`. Diagnostic addition to investigate abrupt,
  untraceable process termination reported since SIGNALS2 was added — the existing
  `sys.excepthook`-based `_crash_handler` only catches unhandled **Python** exceptions
  (written to `crash.log`); it cannot catch a native-level crash (segfault, Qt/pyqtgraph C++
  abort), which is the leading hypothesis given `crash.log` was empty despite repeated
  crashes. See new §2.1. Suspected trigger (not yet confirmed): SIGNALS2's default preset
  (`_DEFAULTS`, `PPGSignals2Window`) mixes signals ~11 orders of magnitude apart (`LED1_SUB`
  raw ADC ~1e6 vs `OT_LED1` ~1e-5) on the same shared Y axis — a known edge case for
  pyqtgraph's axis autorange. Not fixed yet, pending confirmation via `faulthandler.log` on
  next crash.

### v1.19 — 2026-07-15

**Experiment (`experiment/ot-domain-inputs`): the 4 mirror classes migrated to OT-domain
input**, completing the Python side of the OT migration (firmware side was already done —
see `project_ot_domain_experiment_task.md`). See §5.2–§5.5 and §7.7–§7.10 for details.

- `SpO2TestCalc`, `HR1TestCalc`, `HR2TestCalc`, `HR3TestCalc`: `update()` now takes
  `OT_LED1`/`OT_LED2` [A/A] instead of raw `LED1_SUB`/`LED2_SUB`. `SpO2TestCalc` additionally
  takes `I_PD_LED1`/`I_PD_LED2` [A] for its no-finger gate (`spo2_min_i_pd_a`, replacing the
  counts-based `spo2_min_dc`); its numerical div-by-zero guard moved from a fixed `1.0` to
  `spo2_ot_div_eps` (`1e-9`). HR1/HR2/HR3 needed no threshold recalibration (invariant to a
  uniform input scale).
- All 4 `*TestWindow` classes now require frame mode `$M4` (`OT_LED1`/`OT_LED2`/`I_PD_*` only
  travel in `$M4`): live mode shows a status-bar warning and stops feeding the calc when not
  in `$M4`; [LOAD CSV] only accepts `$M4` rows (both `ppg_chk_*` and `ppg_data_raw_*` CSV
  formats) and raises a clear error on a file with none.
- `HR1TestWindow`'s full-rate (500 Hz, pre-decimation) live feed switched from listening for
  `$M1` frames to `$M4` frames, since `$M1` never carries `OT_LED1`.
- SpO2TestWindow's `DC`/`RMS AC` plots, legend, and value-table rows now display in ppm (×1e6,
  OT is A/A ~1e-5) instead of raw ADC counts — same convention as `OT_LED1 [ppm]`/`OT_LED2
  [ppm]` in SIGNAL STATS (v1.16). The "Min DC" parameter spinbox became "Min I_PD" (µA).
- Out of scope (intentionally left on raw `LED1_SUB`/`LED2_SUB`, analogous unmigrated mirrors):
  `SpO2LocalCalc`/SpO2LabWindow ("SPO2LAB"), `HRFFTCalc`/`self.hr3_calc` ("HR3LAB"), `PICalc`
  ("PILAB").
- **Pre-existing bug found and fixed as a side effect of this work:** the "raw" CSV format
  branch (`FrameMode` header, i.e. normal captures saved via the main [SAVE] button) of
  `_process_csv_offline()` in `SpO2TestWindow`, `HR1TestWindow`, and `HR2TestWindow` used to
  read the firmware reference columns (SpO2/R/SQI or HR1/HR2 + SQI) one column too early —
  e.g. SpO2TestWindow's `spo2_fw` actually read `PPG_DISP`, `R_fw` read `SpO2_SQI`, `sqi_fw`
  read `SpO2`. Rewriting these branches to require `$M4` used the correct `row[2+partsIdx]`
  mapping throughout, which incidentally fixed the pre-existing off-by-one (verified against
  a synthetic CSV row with one distinct value per column — see commit `ca14dbf`).
  `HR3TestWindow`'s equivalent code and the `is_chk` CSV format branch (all 4 windows) were
  already correctly indexed before this session.

### v1.18 — 2026-07-15
- SIGNALS2: font size increased for the 9 signal-selection combos (13px → 17px) and for the
  shared `Window (s)` label/spinbox and `PAUSE`/`CONTINUE` button (14/16/15px → 22/32/32px),
  so they stand out clearly from the rest of the controls. Verified visually via a forced
  `signals2_open=true` in `pulsenest_lab.ini` + screenshot capture.

### v1.17 — 2026-07-14
- New `PPGSignals2Window` (`SIGNALS2` button, next to `SIGNALS`): 3 freely-configurable plots,
  each with 3 slots individually selectable (via `QComboBox`) from any of the 30 signals
  currently parsed from `$M1`-`$M4` (raw channels, OT, V_TIA, I_PD, SpO2/HR/R/PI, RSQI,
  DiagCode, ProbeState, CH_MASKS) — unlike `PPGSignalsWindow` (`SIGNALS`), which is fixed to
  the 6 raw AFE4490 channels. Curve colors fixed per slot (white/cyan/magenta) across all 3
  graphs; plot titles show the selected signal names color-coded. Default selection on first
  launch: Graph 1 = LED1_SUB/OT_LED1/SpO2, Graph 2 = LED2_SUB/OT_LED2/R, Graph 3 =
  HR1/HR2/HR3 — a starting point for cross-checking the OT-domain input migration
  (`experiment/ot-domain-inputs`).
  - Layout: each graph's 3-combo group sits to the **left** of its own plot (3 stacked rows),
    with a shared top bar (window duration `spin_window_s` + `PAUSE`/`CONTINUE` button — same
    controls and pattern as `PPGSignalsWindow`).
  - The window duration is converted to samples with the board's AFE rate (`afe_fs()`), v1.109.
  - Each of the 9 slots keeps its own independent rolling buffer (up to `SIG_MAX_S` seconds,
    same sample-counter-diff accumulation as `PPGSignalsWindow`), cleared and re-seeded from
    current history whenever that slot's signal selection changes.
  - Selections, window duration, and geometry persisted in settings.
  - Note: signals of very different scale share one Y axis per plot (no auto dual-axis) —
    group similar-magnitude signals together.

### v1.16 — 2026-07-14
- SIGNAL STATS: `OT_LED1`/`OT_LED2` rows renamed `OT_LED1 [ppm]`/`OT_LED2 [ppm]` and their
  displayed value multiplied by 1e6 (A/A → ppm), 2 decimal places (was 6 dp, raw A/A). Display
  formatting only — the `$M4` wire protocol is unchanged (firmware still sends raw A/A in
  `%.4e`); the ×1e6 conversion happens in `_fmt()` at render time (§6.3).

### v1.15 — 2026-07-11
- SIGNAL STATS rows 0–3 (raw ADC): CLIPPED indication changed from gray background `#3A3A3A`
  to gray text `#5A5A5A` on neutral background `#121212` in the V_TIA/V_ADC cells (same
  convention as the analog-chain rows). The voltage gauge color is suppressed when CLIPPED —
  it would be computed from bound values and mislead. `_VTG_GRAY` constant removed.
- Resulting uniform rule: gray text = "this number is not real"; backgrounds reserved for
  semantic gauges (voltage ranges, SQI).

### v1.14 — 2026-07-11
- SIGNAL STATS validity gray-out refined (option B, physical criterion): gray now means
  **CLIPPED** (`adc_sat_pos` | `adc_sat_neg` | `tia_over_lin`), not "not CLEAN" — the
  `tia_over_fs` (OFF_SPEC) nibble is excluded because 1.0–1.8 V diff is empirically linear
  and the value is still real (graying it would lose information during HGAC sweeps).
- Gray text extended from OT rows to the whole analog chain: V_TIA_* (rows 20–23) and
  I_PD_* (rows 24–27) now gray when their own channel was CLIPPED during the stats window.
- Gray text color darkened: `#808080` → `#5A5A5A` (`_STATS_INVALID_FG`).
- Tooltips of the 10 analog rows + the 4 V_TIA/V_ADC column legends explain CLIPPED vs OFF_SPEC.

### v1.13 — 2026-07-11
- $M4 frame extended (requires firmware with lib ≥ v0.35 + CH_MASKS): fields 31–33 =
  `OT_LED1`, `OT_LED2` [A/A, `%.4e`] and `CH_MASKS` (`%04X` hex — validity masks packed in
  4 nibbles: adc_sat_pos / adc_sat_neg / tia_over_fs / tia_over_lin; bit = channel per
  `AFE4490Ch`). §4.2 rewritten to document all four frame modes ($M1–$M4) — previous text
  described the pre-2026-06-09 formats.
- SIGNAL STATS OT_LED1/OT_LED2 rows now **read from the $M4 frame** (firmware
  `_compute_analog_state()`), replacing the local `(I_PD_LED − I_PD_ALED)/I_LED` calculation
  from `$CFG` LED currents.
- CH_MASKS first consumer (closes project_vtia_gray_task): V_TIA/V_ADC cells gray
  background `#3A3A3A` when the channel was not CLEAN during the stats window; OT rows gray
  text `#808080` when a source channel was not CLEAN (mirrors library `otLedxValid()`).
  New deque `data_ch_masks`; accumulator `_stats_ch_masks_or` (OR per stats window).
- Serial COM / UDP COM / live-recording CSV headers: `+OT_LED1,OT_LED2,CH_MASKS`.
- §6.3 updated to current layout (30 signal rows; V_TIA/V_ADC are cols 1–2 — the
  previous "cols 7–8" text predated the column reorder).
- Firmware side (PulseNest `src/main.cpp`): `UDP_QUEUE_FRAME_SIZE` 256 → 288 (M4 ≈ 260 bytes;
  batch 5×288 = 1440 < 1472 MTU).

### v1.12 — 2026-07-11
- Tooltip texts updated for library v0.36 rename `RSQM_*` → `RSQM_DIAG_*` (DiagCode bits 13+):
  SIGNAL STATS DiagCode tooltip (now also notes the flags are anticipatory — intended consumer
  is the future HGAC; HW_SETTLING unreachable until HGAC exists) and LIB CONFIG
  `rsqm_signal_weak_std` tooltip. No functional changes.

### v1.11 — 2026-07-09
- AFE SWEEP TEST CSV: `OT1`/`OT2` renamed to `OT_LED1`/`OT_LED2` and moved to the end of the
  header (92 columns total, unchanged count). New computation: `(mean(I_PD_LED) − mean(I_PD_ALED))
  / I_LED` [A/A] from the $M4 I_PD buffers — same formula as firmware `_update_rsqm()` and the
  main window OT_LED columns. The old columns were always empty (legacy formula used
  `self.parent()`, which is `None` by the window-parenting rule) — bug fixed by the rewrite.
- Spec §7.18 output-file section rewritten to describe the real 92-column header (was stale at 40).

### v1.10 — 2026-07-08
- Fix: main window `closeEvent` crashed with `AttributeError` when `self.ser` was `None`
  (UDP-only sessions / serial never opened): `hasattr(self, 'ser')` guard replaced by
  `getattr(self, 'ser', None) is not None`. The exception aborted `closeEvent` before the
  subwindow-closing block, leaving all secondary windows open (they use `parent=None`)
  and the app running after the main window closed.
- Fix: `lib_config_window` (LIB CONFIG) added to the `closeEvent` subwindow-closing list
  (it was the only subwindow missing since v1.7).

### v1.9 — 2026-07-08
- V_TIA convention switched to DIFFERENTIAL (naming rule 4b): all `v_tia`/`V_TIA` identifiers,
  CSV columns, table headers and tooltips renamed to `v_tia`/`V_TIA`
  (V_TIA = 2 × I_PD × RF; per-branch = /2; bare `v_tia` forbidden).
- SIGNAL STATS V_TIA column (§6.3): local computation now includes the ×2 factor and the
  I_CANCEL (AMBDAC) term — matches firmware `_compute_analog_state()` (library v0.34).
  Color thresholds unchanged (they were already defined in the differential domain).
- $M4 CSV capture columns renamed: `V_TIA_LED1..V_TIA_ALED2` → `V_TIA_LED1..V_TIA_ALED2`.
  CSVs recorded before this version contain per-branch values (×0.5 vs new firmware).
- Requires firmware/library ≥ v0.34 ($M4 streams differential values).

### v1.8 — 2026-07-08
- Added `# RESET_REASON:` handling (§4.4): firmware now emits its reset reason once over UDP
  after every boot; the lab logs it as `[RESET] ESP32 rebooted — reason: <reason>`.
  Added to diagnose sporadic ESP32 resets triggered by `$SET` commands (~1 in 3-4 HW CONFIG changes).

### v1.7 — 2026-06-23
- Added LIBConfigWindow (LIB CONFIG): 7 RSQM parameters configurable at runtime via
  `$LCFG` frame and `$LCFG?` command (see git c45d0bb..dc2836d era).

### v1.6 — 2026-06-15
- Fixed startup port fallback bug (`_populate_ports`): when the saved `combo_port` is not in
  the available port list, the combo is now left unselected (index -1) instead of falling back
  to index 0. Prevents silent connection to the wrong port (e.g. Bluetooth COM ports), which
  caused the Windows Bluetooth driver to freeze Qt's message pump after ~30 s.
- Added heartbeat timer `_hb` (500 ms, writes `debug_hb.log`) for autonomous freeze regression
  testing via `freeze_test.py`.

### v1.5 — 2026-06-14
- Fixed UDP first-packet activation (§4.1): `_active_transport` stays `"serial"` until first UDP datagram arrives.
  `_connect_udp()` now shows `LISTEN` state; `_on_udp_active()` slot switches to `"udp"` on main thread.
  Fixes apparent app freeze when WiFi unreachable but USB connected.

### v1.4 — 2026-06-14
- Added `PICalc` class (§5.6): configurable 3-step PI pipeline (STEP1/STEP2/STEP3), firmware M1 defaults.
- Added PILabWindow (§7.11): 4 stacked plots, two always-visible config columns A/B, value table, help dialog.
- Updated sidebar (§6.1): LAB group (HR2LAB, HR3LAB, SPO2LAB, PILAB) and TEST group labelled explicitly.
- Updated throttle rates (§6.6): added `_PILAB_REFRESH_EVERY = 2` (10 Hz).
- Updated settings (§9): added `PILabWindow/geometry` and `PPGMonitor/pilab_open`.
- Updated tooltip convention (§10): `_make_tooltip` now accepts optional `src` parameter.

### v1.3 — 2026-05-27
- Added WiFi/UDP transport (§4.1, §4.7): `_udp_reader` thread, `_udp_queue`, `btn_udp` toggle, UdpComWindow.
- Added `$SET` / `$CFG` / `$TCFG` / `$DIAG` / `$ERR` protocol documentation (§4.3, §4.4).
- Updated SIGNAL STATS table (§6.3): expanded to 9 columns, IR-first row ordering, V_TIA/V_ADC columns with voltage-based color coding. *(V_TIA renamed V_TIA in v1.9.)*
- Added PPGSignalsWindow (§7.2), AlgoResultsWindow (§7.3), UdpComWindow (§7.5).
- Added HWConfigWindow (§7.16): real-time AFE4490 parameter control via $SET/$CFG.
- Added DiagnosticsWindow (§7.17): hardware diagnostic via $DIAG?.
- Added AFESweepTestWindow (§7.18): parametric sweep with _ComboSpin widget, "None" option, live combo count.
- Added PythonTimingWindow (§7.15): Python algorithm execution timing.
- Updated Esp32TimingWindow (§7.14): extended $TIMING format with hr2cmp/hr3cmp stats.
- Updated data flow (§4.7): two-timer architecture (_process_frames_tick + _render_timer).
- Updated main window sidebar layout (§6.1) with new buttons.
- Added `afe_sweep_YYYYMMDD_HHMMSS.csv` to file outputs (§8).
- Added naming conventions section (§11).
- Added dirty/clean indicator to display conventions (§10).

### v1.0 — 2026-04-14
- Initial spec. Documents the script as-shipped at the point of PulseNest repo separation
  from `acuesta-mow/incunest_afe4490_test`.
- Features covered: all subwindows, SpO2/HR1/HR2/HR3 algorithm replicas, LabCapture,
  SIGNAL STATS table (with gold cell highlighting and SQI colour coding),
  per-frame RED_Sub/IR_Sub integrity check, captures/ output directory,
  QMenu min-width fix, integer+thousands-separator formatting for raw ADC signals.
