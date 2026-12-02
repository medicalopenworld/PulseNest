# pulsenest_recorder — Specification v0.3 (draft for review)

What the robust recorder writes to disk: file types, formats, contents and metadata. Written
2026-09-19, before the tool exists, because the files outlive the tool and are the part that
cannot be fixed afterwards.

Part of the **PulseNest** project — Medical Open World.

Related: `captures/CAPTURE_SET_SPEC.md` (what a capture must contain to be usable),
`pulsenest_lab_spec.md` §4.11 (the hub and its subscribers), `docs/boards.md` (board inventory).

---

## 1. What this is for

A hospital campaign with **three boards on three babies at once**, each baby also wearing a
commercial pulse oximeter. The recorder runs headless for hours on the bench laptop, subscribed
to the hub, and must not lose data because a window painted badly. `pulsenest_lab.py` is not a
candidate: pyqtgraph's paint code has killed it 28 times.

Three independent sources of commercial-oximeter truth, by design — the first campaign is the
worst moment to depend on any single one of them:

| | Source | Rate | Written by |
|---|---|---|---|
| **1** | **VideoNest** `$VN1` frames over UDP (on-device OCR of the monitor screen) | 1–5 Hz | the phone, over the hub |
| **2** | VideoNest's periodic photos | per its own setting | the phone, locally |
| **3** | **Manual entry**: SpO2 combo (see §9) + `RECORD` in the recorder | when the operator looks | the recorder |

They are not redundant copies of one number. 1 is dense but can be wrong (the OCR is new and
still misreads); 3 is sparse but is a person reading a screen; 2 is the evidence that settles a
disagreement between the two. **All three are recorded, none is trusted over the others at
capture time**, and reconciling them is an offline job.

---

## 2. Two streams per board, and which one is the truth

The recorder writes **both**, live, in this order:

1. **`.pnraw`** — every datagram appended byte for byte with a host timestamp (§5).
2. **The capture CSV** — produced by `LabCaptureWriter`, the code the lab already uses, in the
   format every tool in this project reads.

**The CSV is the deliverable. The raw stream is a safety net, and it is optional (§2.3).**

### 2.1 Why both, when either alone would do

Writing only the CSV means every field is interpreted **on site, once**. A column table that is
wrong, a firmware field added last week, a frame mode nobody expected, a `$ERR` worth reading —
these are silently absent, or present as a well-formed row of garbage, which
`LabCaptureWriter`'s own docstring warns about. Nothing can be recovered afterwards, and the
discovery happens a week later, with the babies long gone.

Writing only the raw stream defers **all** verification. Bytes on disk that nobody has converted
are not yet known to be usable data; they are a promise that a tool — one that does not exist
yet — will read them. It is also unreadable by anyone outside this project, which in a hospital
is a real cost: a CSV can be opened by a colleague, by Excel, by the clinical team.

Together they cost little and cover each other. Two properties come out of the pairing that
neither has alone:

* **The live CSV is a test of the whole pipeline, running in front of you.** If it looks right at
  the bench, the session is known-good on the spot, not next week.
* **The two must agree.** Converting the raw stream offline must reproduce the live CSV **byte for
  byte**. If they differ, either the converter has a bug or the live writer dropped rows — a
  real-data regression test that needs no fixture and can be run on a bench session before the
  campaign.

### 2.2 Order of writing, and who may break whom

The raw record is written **first**, then the CSV row is attempted inside its own `try/except`,
per board. If parsing raises — a malformed frame, an unexpected field count, a bug of ours —
that board loses CSV rows and **the raw stream does not notice**. The priority lives in the order
of the statements, not in a comment.

When raw is off (§2.3) the CSV writer is the only writer, so it also becomes the only thing that
can fail: it keeps the same `try/except`, and every line it could not turn into a row is counted
and logged, never discarded silently.

### 2.2a `--csv-profile` : P1 | P5

Which columns the live CSV carries (capture_csv_format_spec.md §I). `P1` (default) writes everything the firmware sends; `P5` writes only `LED2,LED1,ALED2,ALED1,ProbeState,OT_LED1,OT_LED2,CH_MASKS`. Snapshots, anchors and events are identical. The choice is stored in `session.json` (`host.csv_profile`) and the converter regenerates the same CSV from it; the CSV header says `# profile=`. Console and GUI take the same argument.

### 2.3 `--raw` : full | exceptions | off

The raw stream is expensive and, most days, never read again. It is therefore a **mode**, chosen
per session:

| Mode | What is written to `.pnraw` | Cost per board |
|---|---|---|
| `full` | every datagram | ≈ **0,5 GB/h** |
| `exceptions` *(recommended once the pipeline is trusted)* | only what the CSV cannot represent: `$CFG`, `$TCFG`, `$LCFG`, `$TIMING`, `$TASK(S)`, `$ERR`, `# STAT`, unparseable or corrupt frames, and **any measurement frame whose field count is not the one expected** | **240 kB/h** (measured 2026-09-20, three V18, 2 min: 38 datagrams kept of 12 037) |
| `off` | nothing; `raw/` is not created | 0 |

`exceptions` is the mode this design is really aiming at, and the reason it works is worth
stating: with every column enabled, the capture CSV already carries **all 36 fields** of an `$M4`
frame — everything but the frame tag and the checksum. The gigabytes are spent on measurement
datagrams that the CSV represents perfectly well. What the CSV cannot represent is the rest, and
the rest is a few kilobytes an hour.

Measured on the bench 2026-09-20, `--raw exceptions` against the three V18 for two minutes:
**11 999 of 12 037 datagrams skipped per board, 8 kB written — 240 kB/h against 500 MB/h**, a
factor of about 2 000. What it kept was the diagnostic traffic (`$TIMING`, `$TASK`, `$TASKS` at
about one every 5 s, `# STAT`, and the three configuration frames), and **not one measurement
frame**: today's firmware emits exactly 36 tokens in every `$M4`, which is itself worth knowing.

The field-count check is what makes `exceptions` safe against the failure that motivated raw in
the first place. A firmware that grows a 37th field produces frames the CSV would quietly
truncate; comparing the field count against the expected one turns that silent truncation into a
recorded exception plus a log line, at the cost of one `len()` per frame.

**Default: `full` for the first campaigns**, while the pipeline has not yet been exercised on
real hospital data, then `exceptions`. `off` exists for the bench.

Compression is **not** applied while recording — only when the session is closed (D2). A plain
append-only file is the thing most likely to survive a laptop dying mid-session, and that
survival is the whole point of the file.

---

## 3. One directory per session

```
captures/sessions/<SUBJECT>/<SESSION_ID>/
    session.json                  metadata, the only hand-edited file (§7)
    session.toml                  the .toml the session was launched with, verbatim (2026-10-16)
    session_events.csv            operator marks and manual readings (§6)
    pulsenest_recorder.log        the tool's own log: connections, errors, disk, splits
    SUBJ01_HOSP01_20260926_101500_p01.csv   the live capture CSV, one per board, in parts (§2)
    reference_spo2.csv            the commercial monitor's reading, by OCR and by hand (§10)
    raw/                          only when --raw is full or exceptions (§2.3)
        board_<MAC>_0001.pnraw    one stream per board, split into parts (§5)
        board_<MAC>_0002.pnraw
        aux_vn_<IP>_0001.pnraw    VideoNest's $VN1 stream, same format
    derived/                      produced OFF-SITE, never during the session
        SUBJ01_HOSP01_20260926_101500_p01.csv   rebuilt from raw by the converter; must equal the live one
        reference_spo2.csv                      rebuilt from raw; must equal the live one
        replay_lib0.96/                         tools/offline_runner: the parts re-run through the
            SUBJ01_HOSP01_..._p01_replay.csv    library on a PC, one folder per library version
                                                (and `_ot<thr>` when the threshold is overridden)
```

`SESSION_ID` = `<SUBJECT>_<SITE>_<YYYYMMDD>_<HHMMSS>` — the same shape as the live CSV names — in a
folder per subject (Alex, 2026-10-16: in a flat chronological list the sessions of one baby were
scattered among the others'; the baby is the unit of everything that follows — analysis, consent,
archive — so it is the one grouping key; not the day, which would split a baby followed for two
days, nor the site, which a subject belongs to anyway). `UNBOUND` stands for the subject when none
is known at start, which with a `.toml` never happens. `SITE` is a short code. **The 18 sessions
recorded before (2026-09-23, 2026-10-13) were rewritten to this id on 2026-10-16** (Alex: one
convention for all, now that there are 18 sessions and one person, never cheaper): moved into
their subject's folder first, then the id replaced inside every file that holds it — the first
line of each `.pnraw` part (rewritten as a new first line, the rest streamed and checked by
SHA-256), the `# session_id=` line of each live CSV part, column 1 of `session_events.csv`, the
`# session=` line of `reference_spo2.csv`, `session.json` (which keeps the old id as
`former_session_id`), the recorder and replay logs (a line appended says what was done), the pairs
CSVs and the two scripts of the `_ANALYSIS` folders — and the folder renamed; the seconds come
from `session.json started.iso`, whose minute agreed with every old name. Then every session was
rebuilt from its raw by `pulsenest_convert` and compared byte for byte with the live CSVs. A full
copy sits in `captures/sessions_backup_20261016/` until Alex drops it. **Not touched**: the CSV
file names (the 2026-09-23 ones still carry the condition, as recorded), `derived/replay_lib*/`,
`captures/v04_corpus` (its old ids are its acceptance test, so the converter keeps reading both
shapes), and the copies of SUBJ08/SUBJ09 on the external backup disk, which keep the old names:
same data, former ids. The hand-made `<date>_<SITE>_Phone_<id>` folders stay at the top level:
one phone serves several subjects. A
replay keeps the record's own id and lands directly in the folder it is given
(`<session>/derived/<SESSION_ID>/`), with no subject level.

**Vocabulary (decided 2026-09-24).** A **session** is one start/stop interval of the recorder and
covers at most **one subject**. Subjects measured at the same time are separate sessions from
separate recorder instances: each subject carries its own board(s), probe, reference monitor and
VideoNest phone, so the coincidence in time/place/laptop carries almost no analytical value, while
everything that matters differs per subject. The 2026-09-23 cross-reference bug (SUBJ09 recorded
with SUBJ08's phone) is what an accidentally shared scope costs. A **campaign** is the set of
sessions of **one subject** at one site on one day:
`CAMPAIGN_ID` = `<YYYYMMDD>_<SITE>_<SUBJECT>` — 2026-09-23 was two campaigns,
`20260923_HOSPNAV_SUBJ08` and `20260923_HOSPNAV_SUBJ09`. A campaign has no file or directory of
its own: it is derived from the session ids
(`ls captures/sessions/<SUBJECT>/<SUBJECT>_<SITE>_<YYYYMMDD>_*`); if campaign-level metadata is ever
needed, add it then, not now.

**`SITE` is a code, not a description** (decided 2026-09-20, the same rule §2.7 of
`CAPTURE_SET_SPEC` already applies to people). A place name plus a date plus "a baby" identifies
a person even when no name is written anywhere, so the site is coded and what it means lives
**outside the repository**, in the private file that maps `SUBJnn` to a person.

**The code itself is free** (decided 2026-09-24: `HOSPNAV`, used in the first campaign, stays,
and each new hospital/site gets whatever identifier is decided for it — the earlier rule of
numbered `HOSP01`/`SITE01` prefixes was too restrictive and is dropped). Two rules survive:
`BENCH` keeps its meaning (our own bench: no subject, or an adult from the team — identifies
nobody), and a code must not identify the place on its own (no names, no city). The
code → site mapping lives in the same private file as `SUBJnn`.

No names, no ward, no room, no city, no street — see §11. What *is* worth recording, because it
is measurement context and identifies nobody, goes in `session.json`'s `notes`: indoors or out,
the kind of lighting, fluorescent tubes overhead, anything that shapes the ambient channel.

The writer only sanitises (upper case, letters and digits, 12 characters, `SITE` if what is left
is empty); the discipline is the operator's.

**The directory is created and `session.json` is written before the first datagram is recorded.**
A session directory that exists but is empty is a sound state; data without metadata is not.

**One directory is one session.** The recorder refuses to open a directory that already exists
(`SessionExists`, "not starting") rather than append to it: appending restarts `event_id` at 1 and
writes a second set of rows under the first set's ids, which is what a session of 2026-10-14 looked
like when the id was still the minute of the start and a STOP and a START inside the same minute
named the same directory. With the second in the id the refusal is the net, not the rule.

---

## 4. Clocks

Three clocks are recorded, never one:

| Field | Source | Property | Use |
|---|---|---|---|
| `t_mono_us` | `time.monotonic()` | never jumps, never goes back; arbitrary origin | ordering and intervals **within** a session, aligning boards with each other |
| `t_epoch_us` | `time.time()` | absolute, can jump (NTP, DST, manual change) | aligning with photos, with `$VN1`'s own stamp, with the monitor's clock |
| `t_src` | inside the datagram | the source's own clock (`Ts_us` on a board, `timestamp_ms` on `$VN1`) | source-side gaps, and phone-clock drift |

Both host clocks are stamped on **every** datagram, at reception. The reason to carry both is
that they fail differently: a laptop that resyncs its clock mid-session leaves `t_epoch_us` with
a step in it, and only `t_mono_us` still says what happened before what.

`host_t_us` in today's multi-board capture (`pulsenest_lab.py:14622`) is monotonic with an
arbitrary origin — enough to align boards on the bench, **not** enough here, where the whole
point is to line our signal up against a photograph of someone else's screen.

`session.json` records the offset between the two at start and at close, so a drift is visible.

---

## 5. `.pnraw` — the raw stream format

Append-only. One record per datagram. A record is a header line, then the datagram verbatim,
then a newline:

```
@D <seq> <t_mono_us> <t_epoch_us> <ip> <len>\n
<len bytes, exactly as received>\n
```

* `seq` counts records from 1 in a source's first part and never resets on a split within that source (so a
  gap in `seq` is a dropped record, which the recorder never does silently — it logs it).
* `len` is the byte count of the datagram, so the reader never has to guess where it ends.
  This is what keeps the **5 measurements per datagram** invariant intact (spec §4.8): the
  batching is part of the data, not an accident of line breaks.
* The datagram is **not** unescaped, reordered, validated or checksum-checked. A corrupt frame
  is data about the session.
* `@FROM` is stripped: the hub's tag is redundant with the header's `<ip>` field, and keeping
  both invites them to disagree.

Two other record types share the file, so that a raw stream is self-contained:

```
@E <t_mono_us> <t_epoch_us> <event_id> <kind> <text>\n     an operator event (§6), copied into
                                                            every open raw stream
@M <t_mono_us> <t_epoch_us> <text>\n                        a recorder note: part split, board lost,
                                                            source back on a new IP, disk warning
```

File header, first line of every file:

```
@PNRAW1 session=<SESSION_ID> source=<MAC|IP> part=<NNNN> started=<ISO8601 local, with offset>\n
```

`PNRAW1` is the format version. A reader that does not recognise it must refuse to convert
rather than guess.

**Who wrote a line: `@` is the answer.** The authoritative rule is structural — the `<len>`
bytes after a `@D` are the source's, everything outside those blocks is the recorder's — and a
reader that follows the lengths is never in doubt. But the reason this format is text at all is
that a person can `head` it and `grep` it, and by that reading `#PNRAW1` (the tool) and
`# STAT ...` (the firmware) looked alike. Hence the header starts with `@` like every other line
the recorder writes:

| Starts with | Written by | Examples |
|---|---|---|
| `@` | **the recorder** | `@PNRAW1`, `@D`, `@E`, `@M` |
| anything else | **the source, verbatim** | `$M4`, `$CFG`, `$ERR`, `# STAT`, `$VN1` |

`#` is therefore left to the firmware, which already uses it. `@` does not collide: neither the
firmware nor VideoNest emits it, and the hub's own `@FROM`/`@STATUS` never reach the file.
A grep-level rule, not a guarantee — a source that one day emitted a line starting with `@`
would fool the eye but not a length-following reader, which is the one that converts.

A complete example file, with real frames and real lengths, is `docs/pnraw_example.pnraw`.

**Why a text framing and not a binary one.** Everything on this wire is ASCII; a text file can be
read with `head`, searched with `grep` and repaired by hand if its tail is torn, which a binary
container cannot. The length prefix buys exactness without giving that up.

**Splitting into parts.** A new part on every **10-minute boundary of the local wall clock** (10:30:00, 10:40:00 …), or at **256 MB**, whichever comes first (D4, closed 2026-09-20). In Spanish *partir el fichero*; not "rotate", Unix log jargon that says nothing about what happens: the current part is closed (fsync) and the next one opened, recording never stops, `seq` continues.

**Why the boundary and not "N minutes after this part opened".** A part then *spans a readable stretch of the clock a person in the room reads*: part 0004 of any session covers 10:30 to 10:40, so a photo taken at 10:37 is found by filename with no index, and every board's parts line up with every other board's — which elapsed-time splitting does not give, since each board opens its first part whenever its first datagram arrives. Local, not UTC: the boundary has to match the clock on the wall, including the half-hour offsets some regions use.

**Why 10 minutes.** Not a measured figure in v0.1 — it was 15 because 15 is a round number. What the period does *not* change is how much data a dying laptop costs: that is fixed by the 10 s fsync (§8), whatever the part size. What it does change is the unit of damage if one file is corrupted or copied badly, how soon a closed part is available to copy or compress, and the size of a file someone has to open or `grep`: **83 MB at 10 min against 125 MB at 15**, per board at 500 Hz. The cost of splitting is one fsync, one close and one open — about a millisecond, no frame lost, `seq` unbroken — and 144 files instead of 96 for three boards over 8 h. Ten also reads better than a quarter of an hour on a clock. The 256 MB ceiling stays as the net for a rate high enough to fill a part early; at 500 Hz it never fires. A closed part can
be copied or compressed while the session runs, and a file lost to a bad write costs one part,
not the session.

**Naming by MAC, not IP.** Identity is the MAC everywhere in this project (IPs change daily). The
hub asks a new source for `$CFG?` immediately, so the MAC normally arrives within milliseconds:
the recorder **buffers up to 3 s in memory** waiting for it, then opens `board_<MAC>_0001.pnraw`.
If no `$CFG` arrives, it opens `unknown_<IP>_0001.pnraw` and keeps buffering nothing — data is
never dropped for want of a name — and `session.json` records the `ip → mac` mapping with the
times each was seen.

---

## 6. `session_events.csv` — what only a person knows

The one file whose content exists nowhere else. Written with **flush + fsync on every row**
(events are rare and each one is expensive to lose), and mirrored as an `@E` record into every
open raw stream so that each stream stands alone.

```csv
session_id,event_id,t_mono_us,t_epoch_us,iso_local,kind,subject,board_mac,value,value2,source,confidence,note
```

| Field | Meaning |
|---|---|
| `session_id` | the session this row belongs to, repeated on every row — see below |
| `event_id` | monotonic within the session; the join key for the `@E` copies |
| `kind` | `REF_SPO2`, `MARK`, `NOTE`, `PROBE_SITE`, `CARE`, `ALARM`, `CLOCK_ANCHOR`, `META`, `CORRECT`, `RETRACT`, `ANOMALY_START`, `ANOMALY_END`, `SESSION_START`, `SESSION_END` |
| `subject` | `SUBJ01`… or `*` for a session-wide event |
| `board_mac` | the board this concerns, or `*` for all (a `MARK` is normally `*`) |
| `value` | for `REF_SPO2`, the SpO2 % read on the commercial monitor; empty otherwise |
| `value2` | optional second number (pulse rate, if the operator also read it) |
| `source` | `keyboard` (manual), `videonest`, `photo`, `serial` — how the value was obtained |
| `confidence` | free scale for automatic sources; empty for `keyboard` |
| `note` | free text, **no personal data** (§11) |

**Why `session_id` is a column and the filename is not prefixed** (Alex, 2026-09-20). This is the
one file in a session directory that travels on its own: it gets opened in Excel, copied, and its
rows pasted beside another session's to compare. It was also the only one that could not say where
it came from — the `.pnraw` says so in its `@PNRAW1 session=…` header, `session.json` in its
`session_id` field, `pulsenest_recorder.log` in its first line. Prefixing every filename with the
session id was considered and rejected: it would have to reach the `.pnraw` too
(`20260920_1812_SOAK_board_1051DB508850_0001.pnraw`), and it would not help the commonest case
anyway, which is rows merged into one sheet where no filename survives. A column does. It costs
~19 bytes on a file with a few dozen rows per session.

**Reading the flagged stretches (2026-10-16).** `pulsenest/session_events.py` is the one reader of
this file for an analysis: `events(dir)` returns the rows; `anomaly_intervals(dir, subject)` pairs
each `ANOMALY_START` with the next `ANOMALY_END` of the same subject (`*` = session-wide, returned
for every subject) into `[(t_start_us, t_end_us)]` on the host epoch clock, a stretch left open
closing at `SESSION_END` or running to `math.inf` when there is none (a crash: nothing after the
flag is trusted); a second START while open and an END with nothing open are ignored and reported
through `warn`, never silently; `covered_fraction(intervals, t0, t1)` is how much of a window they
cover, overlaps counted once. The bias analyses of the 2026-09-23 campaign (`r_vs_ref_analysis.py`
in each `*_ANALYSIS` folder) write it as the `anomaly_frac` column of `pairs.csv` and a window is
`usable` only at 0.0; the column stays so a re-analysis can honour the flag or ignore it, as the
`flag` help promises. No hospital session so far has a flag (four campaigns); the first real
stretch is a bench press of 2026-10-16 and is the test's fixture. Test: `session_events_test.py`.

*Files written before 2026-09-20 have no `session_id` column*; a reader takes the session from the
directory name. Recorded files are not rewritten to add it — append-only applies to what was
recorded, not only to the recording.

`CLOCK_ANCHOR` is the event written when the operator films the laptop's clock (§7), so the
video can be tied to `t_epoch_us` without trusting that two devices agree.

Manual readings land here with `source=keyboard`. VideoNest's `$VN1` frames do **not**, and as of
2026-09-21 they land nowhere readable at all: measured, five frames produced zero events and zero
rows, existing only as raw bytes in `aux_vn_<id>_0001.pnraw` — and not even there under
`--raw off`. **Resolved 2026-09-22**: they are rows of `reference_spo2.csv`, written live, beside
the operator's own readings — see §10. Only the phone declared as this baby's reference
(`videonest <id>`) contributes rows, because every phone on the wire reaches every session and one
filming another cot is not a reference for this one.

---

## 7. `session.json` — the metadata

Written at start, updated at close, hand-editable afterwards (it is the `truth.csv` of a
session: the part no machine can produce). Proposed shape:

```jsonc
{
  "schema": "pulsenest_session/1",
  "session_id": "20260926_093000_HOSP01",
  "site_code": "HOSP01",
  "operator": "AC",                     // initials or role, never a full name
  "started": { "iso": "2026-09-26T09:30:12+02:00", "t_mono_us": 812345678,
               "t_epoch_us": 1790000000000000 },
  "closed":  { "iso": "...", "t_mono_us": 0, "t_epoch_us": 0,
               "clock_drift_us": 0 },   // (epoch-mono) at close minus at start
  "host": { "hostname": "...", "recorder_version": "0.1", "hub_version": "...",
            "python": "3.13.x", "timezone": "Europe/Madrid" },
  "sources": [
    {
      "kind": "board",
      "mac": "10:20:BA:14:75:60",
      "ips": [ { "ip": "192.168.137.62", "from": "...", "to": "..." } ],
      "board_rev": "V17",               // from docs/boards.md
      "firmware": { "build": "7770c6c", "elfsha": "a60928ae2b710aab", "lib": "v0.93",
                    "cfg_raw": "$CFG,..." },   // verbatim, as cached by the hub
      "subject": "SUBJ01",
      "condition": "RESTING",
      "probe_site": "left foot",
      "files": [ "raw/board_1020BA147560_0001.pnraw", "..." ],
      "reference_monitor": {
        "make_model": "unknown (first visit)",
        "averaging_s": null,            // Masimo defaults to 8 s; Nellcor normal/fast
        "probe_site": "right hand",     // pre- vs post-ductal matters, see below
        "notes": ""
      },
      "subject_info": { "gest_age": "30w+2d", "age": "14d", "weight_g": 1500, "skin": 3 }
                                        // the [subject] table / `subj` command (2026-10-14), see §9
    },
    { "kind": "videonest", "ips": [...], "app_version": "...", "frame_format": "VN1",
      "watching_subject": "SUBJ01", "files": [ "raw/aux_vn_192.168.137.45_0001.pnraw" ] }
  ],
  "notes": ""
}
```

Two fields are not bureaucracy and should be filled even when everything else is rushed:

* **`probe_site` for both probes.** In a neonate with a patent ductus arteriosus, preductal
  (right hand) and postductal (foot) SpO2 differ by several points. If the two sites are not
  recorded, that physiological difference will be read later as *our* error.
* **`averaging_s` of the commercial monitor.** It sets the window our own SpO2 has to be averaged
  over before the two numbers can be compared at all.

Everything about the boards that the firmware already knows (`$CFG`) is copied in **verbatim and
unparsed**, and also stays in the raw stream. It is a convenience, not a source of truth:
`CAPTURE_SET_SPEC` §2.3 ranks per-sample columns above any header, and this file is a header.

---

## 8. Durability, and how the recorder behaves when things go wrong

* **Append only.** No file is ever rewritten, truncated or reopened for writing.
* **Flush** every 1 s; **fsync** every 10 s and on every split; **fsync immediately** for
  `session_events.csv`.
* **One writer per source, each with its own try/except.** An exception writing one board's
  stream must not stop the other two: it is logged, counted, and that source is retried.
* **Free space** is checked at start (refuse to start below a configurable floor) and every
  minute (warn loudly, then stop cleanly rather than fill the disk).
* **A source going silent is normal** (a board reboots, the phone locks) and is recorded as an
  `@M` note, never as an error that stops anything. A board returning on a new IP continues in
  the same file if its MAC matches.
* **The recorder never writes to the boards.** Read-only subscriber (`HubClient(control=False)`),
  so no `$SET` and no `$MODE` can leave it by construction. Configuration is done beforehand from
  the lab.
* **HGAC OFF is shown, never fixed (2026-10-17).** The boards boot with the library's gain
  control on; only a host's `$SET,hgac_enable,0` turns it off (LAB CAPTURE's "Disable HGAC during
  capture", restored only if that capture closes normally), and a board left that way keeps its
  RF wherever it was — on the bench this locked a V18 at 500K with both LEDs clipping and the
  finger never seen as APPLIED, and the `alg:` snapshots show SUBJ08 (2026-09-23) and SUBJ10/11
  (2026-10-13) recorded all day with `hgac_enable=0`, unnoticed. The recorder reads
  `hgac_enable` from each board's `$LCFG` (`Source.hgac_enable`: None until heard), writes
  **HGAC OFF** in red in that board's header and `HGAC=off` in `status`, logs a warning and puts an
  `@M` note in the raw stream at the moment it is first seen, so a session says when the gain
  control was off. Fixing it is a person's job (reset the board, or re-enable HGAC from the lab):
  the read-only rule above stands.
* **Stopping** is explicit (a key, or SIGINT), writes `SESSION_END`, closes every file, updates
  `session.json` and prints where everything is.

---

## 9. The manual-entry panel

A numeric SpO2 selector and a `RECORD` button, per the third system. Details worth fixing now:

* **Range 50–100 %**, step 1, not 60–100: a neonatal desaturation goes below 60, and a value the
  operator cannot enter is a value that gets written in a notebook and lost. An optional pulse
  rate field beside it (`value2`), skippable.
* **Built for a finger, not a mouse** (Alex, 2026-10-15): `RECORD` is three times a button's
  height, the SpO2 box is as high, and its own arrow buttons (14 × 16 px, Qt's glyph stays 7 px
  whatever a stylesheet asks, and the CSS-triangle trick draws a bar) are replaced by two push
  buttons beside it, ▲ and ▼ as text, each half the box's height and 44 px wide, auto-repeat on
  hold, no focus so the box keeps the keyboard. Before: 27 px for `RECORD`. The PR box and the
  correction dialog keep the plain size; they are not the thing done again and again.
* **Keys `+`, `-` and `R`** (same day) step the SpO2 box and press `RECORD` from anywhere in the
  window: the operator looks at the monitor, not at which widget is current. An application-level
  event filter in `RecorderWindow` sees the key before the focused widget does (a `QShortcut`
  would not: a line edit swallows printable keys); typing into NEW EVENT keeps its `r`, `+`, `-`.
  With several boards in one window the keys act on the row holding the focus, else the first
  that can record. Said on a dim line under the buttons and in the three tooltips.
* **Which board/subject the reading belongs to** is chosen on the panel — with three babies, an
  unattributed reading is nearly worthless. Default: the last one used.
* **The panel must not show our own SpO2.** A person reading a screen while a second number sits
  next to it does not record the first one — they record the difference they expect. Keeping our
  estimate off the panel is the cheapest thing that can be done for the quality of this reference,
  and it costs nothing.
* **The timestamp is the instant of the click.** The monitor averages over seconds, so the lag
  between reading and clicking is irrelevant; no correction is applied, and none should be
  invented later.
* **Process isolation — decided the other way, 2026-09-21.** The first draft put the panel in a
  separate process talking to the recorder over local UDP, so that a GUI crash could not stop a
  recording. Built instead as **`tools/pulsenest_recorder_gui.py`, in-process**: the window
  imports `Recorder` and feeds it from a Qt timer, and every control ends in `rec.console(...)`,
  the same call the headless console makes. Why: a local channel adds the failure of believing a
  click arrived when it did not, and a second window is exactly the kind of thing an operator
  alone at a cot side loses track of. The cost is stated in the file's docstring: the waveform is
  pyqtgraph, and a crash there stops the recording. Mitigations: the `.pnraw` is flushed per
  datagram, a `PLOTS` button removes the waveform, and the 10-minute parts make a restart a
  continuation. The headless console remains, so a session can still run with no GUI at all.
* **What the window holds (phase 1, c147310).** One row per board that folds to its header
  line (title coloured by ProbeState, subject or `UNBOUND`, datagrams, gaps, CSV rows, part, and
  an amber/red warning field: no subject, gaps, SILENT, restarts). The body:
  waveform, SIGNAL STATS, then the **session panel** — everything the session was launched with,
  in the `.toml`'s own order (Alex, 2026-10-14): FILE (the `.toml`'s base name, full path in the
  tooltip, also in the title bar — Alex, same day: with one window per cot, the file is how they
  are told apart before a subject is bound), LOCATION, OPERATOR, BOARD, PROBE, SUBJECT, GEST AGE,
  AGE, WEIGHT, SKIN (the `[subject]` table, 2026-10-14, see §7), NOTE
  (the launch note, read-only), MONITOR, REFERENCE — with, on its own row under the control that names
  the phone, **what that phone last sent** (Alex, 2026-10-15: the window did not say whether VideoNest
  was sending, nor what): its SpO2 and OCR confidence and how long ago, green while frames keep
  coming, amber until the named phone is heard, red once quiet for `AUX_SILENT_S` (30 s), the
  last reading kept on the line. The Recorder keeps each phone's last good frame
  (`Source.vn_last_*`, checksum verified, every phone whether named or not, nothing written);
  the tooltip says it is not a number to type into RECORD — and, in the right-hand box, the
  **reading entry** (SpO2 spinbox 50–100, optional PR, `RECORD`) with NEW EVENT under its table
  (the file it feeds is `session_events.csv`; what is typed becomes an event of kind NOTE). **CONDITION left the window the
  same day**: what the operator typed there was stored in four places (a `cond=` META event,
  `session.json`, the CSV header's `condition`, `index.csv`) and read by nothing — the experiments
  select captures by the condition in `truth.csv`, authored afterwards. The console `cond`
  command, the event and the header column stay as they are, so the format is unchanged. Every control is disabled until a
  subject is bound, which is the `UNBOUND` guard rail in its cheapest form. **What was given at
  launch is read-only in the panel** (Alex, 2026-10-14): **SUBJECT is a plain label** showing
  what the file says (Alex, same day: no box, no menu, no format check in the window — the
  Recorder checks the code, at launch and on its `subject` command, and a window launched
  without one stays locked: the subject goes in the file); `--ref-videonest` locks REFERENCE the
  same way; the panel shows it so
  a typo is visible, and changing it means stopping the session and relaunching with the right
  file. A window started without a subject keeps the box, since binding has to happen somewhere.
  **Five widths are the operator's to drag** (Alex, 2026-10-15): the row's body is a
  `QSplitter` of plot | SIGNAL STATS | session panel | readings box, and inside the readings box a
  second one of entry | table, NEW EVENT under both. Nothing collapses (a pane dragged to nothing
  would be a control that vanished) and each pane keeps its minimum (`MIN_PLOT_W`, the stats
  width — now a floor, not a fixed width —, the session panel's monitor-line floor, the table's
  columns). A drag in one row moves every row (three cots, one set of columns), the two states
  are kept in the window and written to `pulsenest_recorder_gui.ini` at close (`split_body`,
  `split_readings`) beside `geometry`, and a new window starts its rows from them. Handles are
  6 px, blue under the mouse.
  **One row per board, also across addresses** (2026-10-16). Rows are keyed by MAC once the
  board has said who it is, by address before; a board back on a new address (a reboot onto
  another network, a new lease) sends datagrams before its `$CFG`, so a row keyed by the new
  address can exist when the MAC's row already does. It folds into the MAC's row and the old
  address's trace is dropped; until then that second row stayed, frozen, beside the live one
  (Alex, same day: "a veces aparece una nueva fila").
  **The bottom line** names the session folder as a link that opens it in the file manager, three
  points larger than the body text (Alex, 2026-10-15: it was dim and small and could not be
  clicked); console replies and hints have a dim line of their own under it, so a reply never
  hides the folder.
  The session bar carries free disk, `CLOCK ANCHOR`, `PLOTS` and `STOP SESSION`, which asks
  before closing; so does the window's close button, and Ctrl+C no longer exists. Pending for phase 2:
  the annotation list with edit and delete, implemented as *correcting events* over the
  append-only files (an edit writes a new `REF_SPO2` that names the event it supersedes; a delete
  writes a retraction), so the operator sees the effective list and the file keeps both.
* **The subject code is validated where it is SET (2026-09-21).** Alex asked why the window's
  SUBJECT box was a closed list while CONDITION accepted free text, and the answer uncovered two
  holes. `_SUBJ_RE` guarded `mark`, `note` and `refs` but **not `subject` itself**, the one command
  that assigns the value: `subject 7560 Maria` would have written a real first name into
  `session_events.csv`, every `.pnraw`, every CSV header and the canonical filename — in the tool
  whose first rule (§11) is coded identifiers in every file. And the window capped its list at
  `SUBJ12` with no way to type, so a campaign could not have recorded its thirteenth baby at all.
  Now: `normalise_subject()` accepts `SUBJ<digits>` only, zero-padded to two (`subj7` → `SUBJ07`,
  so `SUBJ7` and `SUBJ07` cannot become two babies) and returns nothing for anything else; the
  console refuses with a message naming what a subject code is; the window's box is **editable and
  validated**, its menu a shortcut rather than a ceiling, and a refusal is said out loud instead of
  swallowed. `safe_condition()` does the matching job for the condition, which reached a filename until 2026-09-29
  and was only upper-cased: `RESTING/FEEDING` made a path, not a name.
* **A session is one baby, not one run of the script (Alex, 2026-09-21).** The original model
  tied a session to the process, so three probes on three babies shared one session -- and since
  the three do not start or finish together, changing one baby meant stopping all three. Worse,
  rebinding the subject in place was silently wrong: measured, 500 rows of `SUBJ01` and 500 of
  `SUBJ04` landed in **one file named `SUBJ04_...`**, the first baby's rows relabelled as the
  second's, with no warning. Wrong data, not missing data.
  So **one window per baby**: `--board <MAC suffix>` records only that board, `--subject SUBJnn`
  binds the code before the first row is written. The recorder already meant "session = process",
  so this is a filter rather than new cut-and-reopen machinery inside the writer, which is where a
  bug costs data. It also isolates the pyqtgraph crash risk that this window adds: one crash now
  stops one baby's recording instead of three.
  Three details it has to get right, all tested: an **ambiguous suffix is refused**, not resolved
  by taking the first match; a board that is not streaming yet is **waited for**, not an error;
  and the session directory carries the subject (`20260923_103000_HOSP01_SUBJ01`) because three
  windows launched in the same second would otherwise share a directory and overwrite each other's
  `session.json`. Verified on the bench: three windows, three boards, three directories, ~20 000
  rows each and no source in any of them but its own.
  **Room-wide events are not implemented and are not planned** -- Alex, same day: phototherapy is
  per-baby, and so is everything else that happens at a cot.
* **Editing and deleting readings over append-only files (phase 2).** The GUI's annotation list
  offers *edit* and *delete*, and nothing on disk is ever rewritten: an edit writes a **`CORRECT`**
  event (`value`/`value2` = the new SpO2/PR, `note=corrects=<event_id>`) and a delete writes a
  **`RETRACT`** (`note=retracts=<event_id>`). The reading keeps its **original time** — the click
  happened when it happened; only the number was mistyped. `Recorder.readings()` is the effective
  list (corrections applied, retractions removed) and is what the GUI shows; a consumer of
  `session_events.csv` must apply the same two rules, in file order. `DELETE LAST` retracts the
  most recent effective reading of that subject. Console: `correct <id> <spo2> [pr]`,
  `retract <id>`.
* **The live CSV splits with the `.pnraw`, on the same wall-clock boundary (2026-09-21).** It did
  not, and 48 minutes of three boards on the bench showed what that costs: `.pnraw` parts of
  ~84 MB cut correctly at 12:10, 12:20 … beside **three CSVs of 412 MB that never split**. At
  **8.7 MB per minute per board** a four-hour hospital session ends with a 2 GB CSV, which defeats
  the only reason the live CSV exists — Flow CSV Viewer reads `.csv` and not `.pnraw`. Now each
  part is `<MAC>_<date>_<time>_pNN.csv` (R16 already reserved `_pNN`), cut on the same instant as
  the `.pnraw`, so part 3 of each covers the same ten minutes and the two pair without being read.
  A 10-minute part is ~87 MB; `--split-min` is the knob, on the window as well as the console. At
  close **every part is renamed** to the canonical stem, all of them or none: one canonical name
  beside one provisional name in the same directory reads as two different captures.
  *Since 2026-09-29 the provisional name is the exception*: with the subject bound at launch the
  part opens under its final name (§2, **Filename**).
* **What a crash costs, measured (2026-09-21).** The 48-minute session above was killed outright
  (`taskkill /F`) to find out. **Kept**: every `.pnraw` part and every CSV, both ending on a
  complete record — the `.pnraw` is flushed per datagram and the CSV is line-buffered, so no
  half-written row. **Lost**: the `SESSION_END` event, the `closed` block of `session.json` (and
  with it the clock drift), each CSV's closing `# rows=… gaps=…` note, and the rename to canonical
  names — the files keep their provisional `<MAC>_…` names. A laptop that dies mid-session costs
  metadata, not data; the recovery is to note by hand which subject each MAC belonged to.
  (Since 2026-09-29 a session launched with `--subject`/`--config` has nothing to rename: its
  parts open under their final names.)
* **No reference class, no tick boxes (Alex, 2026-09-22).** For two days there was a T0–T3
  class, first typed, then ticked as a set of references, then derived at close. Each step made it
  smaller and it never earned its place: Alex asked what it meant twice, and the capture-set spec
  turned out to hold cells from two incompatible orderings of the same four letters. Removed under
  the project's rule — less is more. What replaces it is evidence, not a label: a simulator is the
  subject `SIM`; a commercial oximeter is rows in `reference_spo2.csv`; the one control left on the
  panel is the one that changes what this window records — `VideoNest UDP` and which phone.
* **`--note` and `--ref-*`, and `ABNORMAL CONDITION` (Alex, 2026-09-22).** Two more fields the
  window used to have no way to set, resolved the same way: not a live control, because they do
  not change during a session and a live control for them would sit idle. First built as `--cond
  RESTING` (a short, sanitised word); the same day, reviewing it, Alex judged a controlled-vocab
  condition was not important enough to deserve its own launch flag, and that a free-text note
  should determine the starting condition instead. So **`--note`**: written verbatim as a real
  `NOTE` event (nothing is lost past 24 characters the way `--cond` used to lose it). Until
  2026-09-29 its sanitised form *also* seeded the starting CONDITION, and through it the CSV's
  name: the HOSPNAV campaign of 2026-09-23 shipped `SUBJ09_PROBE-PLACED-IN-THE-LEFT_…` beside
  `1051DB508850_…` for SUBJ08, whose note had not been given. **Superseded (Alex, 2026-09-29):**
  the note is a NOTE event and nothing else; the condition is set in the window or with `cond`,
  and neither reaches the filename (§2, **Filename**). `--ref-model`/`--ref-avg`/
  `--ref-probe-site`/`--ref-note` (renamed from `--ref-site`, clearer about what it names) are
  typed on the command line the same way, applied once the subject is known through the ordinary
  `ref` console command, and shown **MONITOR** in the panel, read-only — visible so a typo is
  caught, not editable from the window.
  A fifth control, `ABNORMAL CONDITION`, is the one Alex asked for after ruling out a pause
  button: a toggle that writes `ANOMALY_START`/`ANOMALY_END` around a stretch of questionable
  validity — probe loosely applied, motion, an alarm interfering — **without stopping the
  recording**. The reasoning against a pause: it turns a known fact into a silent gap
  indistinguishable from a crash, and its worst failure (forgetting to resume) loses data that was
  fine. A wrong flag costs nothing to reverse; a dropped interval cannot be recovered. Console:
  `flag on|off [SUBJ01]`.
* **`--config <file>.toml` (Alex, 2026-09-22).** The fields above are typed once, per baby,
  the night before a campaign, not on the day at the cot side. `load_session_config()` /
  `apply_session_config()` read `location, operator, board, subject, note, probe` and a `[ref]`
  sub-table (`model, avg, probe-site, videonest, note`) — `docs/session_configs/example.toml` is
  the template. Deliberately **not** `--hub`/`--out`/`--raw`/`--split-min`/`--duration`: those are
  how the tool behaves, identical across all three cots, not who a session is about.
  **One argument set for both tools (Alex, 2026-09-29).** The console and the window used to
  declare their arguments separately and had drifted: `--site` (required) on one, `--location`
  on the other, `--config` and the long help texts only in the window, `--split-mb` only in the
  console. Now `pulsenest_recorder.add_session_args()` declares them once, with
  `CONFIG_FIELDS`/`load_session_config()`/`apply_session_config()` beside it, and both `main()`s
  call it; the console adds only `--event-port`. `--site` is gone: it is `--location`, as in the
  `.toml`. The console refuses to start without a location (flag or file); the window asks.
  **Full substitution, refused rather than merged** (2026-09-29 to 2026-10-16): typing any of
  these alongside `--config` exited with an error naming which flags conflicted. **The flags are
  gone (Alex, 2026-10-16: "quita los flags").** `--config` is required in both recorders and is
  the only way to say who and what a session is about; `load_session_config()` reads the file and
  `recorder_kwargs()` hands its fields to the `Recorder` (whose keyword arguments stay: the tests
  and the converter's replay use them). The fifteen flags (`--location --operator --board
  --subject --note --probe --gest-age --age --weight-g --skin --ref-*`) were used by nobody — the
  launcher only ever passed `--config` — and were a second source of truth to keep in step with
  the file, which is now also copied into every session as `session.toml`. The flags that remain
  describe the tool: `--out --hub --csv --csv-profile --raw --min-free-gb --split-min --split-mb
  --duration`, and the console's `--event-port`. A malformed or missing file is a named exception
  (`ValueError`, `OSError`, `tomllib.TOMLDecodeError`), reported in a dialog by the window and by
  `ap.error()` by the console, never a bare traceback. So is a `[subject] id` that is not a
  `SUBJnn` code (`MS100`, 2026-10-19): `Recorder()` refuses it with `ValueError`, and the window
  reports it in the same "not starting" dialog rather than closing with nothing on screen. A
  window built without a file (only the tests do) shows `FILE (no file)`.
* **`probe` and `--probe` (Alex, 2026-09-22).** ISO 80601-2-61 calibrates a **monitor+probe
  pair**, never a monitor alone. Our monitor is the incunest board running `incunest_afe4490`;
  which physical sensor is clipped onto the baby is a fact the library has no way to know —
  nothing electrical distinguishes one probe model from another, only a person can say. New
  console command `probe SUBJ01 <model>`, mirroring `site` (WHERE our probe is) but naming WHICH
  probe it is; new `--probe`/`probe=` launch field, top-level (not inside `[ref]`, which is about
  the commercial monitor, not ours), applied the moment the subject is known, shown **PROBE**
  read-only beside MONITOR. Named `probe_model` internally, never bare `probe`: `BoardTrace.probe`
  in `pulsenest/fleet_trace.py` (until 2026-10-13 in `fleet_ppg_viewer.py`) already means the firmware's real-time ProbeState
  (APPLIED/DISCONNECTED/…), an entirely different concept the two must never be confused with.
  Written into the CSV header as `# probe=<model>`, next to the identity notes and ahead of the
  raw `from-board:` evidence line — `capture_csv_format_spec.md` R23/R26 already designed this
  exact key two days earlier (`# probe=Medle-neo` in the Appendix B worked example); this closes
  the gap between that design and the tool actually recording sessions this week.
* **`videonest` lives in `[ref]`, in the file only (Alex, 2026-09-22).** Thinking ahead to
  possibly asking the hospital for two commercial oximeters on the same baby: a phone films a
  monitor's screen, so which phone belongs with which monitor rather than being a separate fact
  about the baby. Analysed, not built: real support for two physical monitors on one subject is a
  larger feature — a list of monitors, manual readings tagged with which one, a column in
  `reference_spo2.csv` naming the source device — none of which exists (`Source.reference` is one
  dict, `ref` addresses no monitor index, `spo2` tags no monitor). What moved is only the TOML's
  shape: `[ref]` now groups `model, avg, probe-site, videonest`, the natural base for `[[ref]]` —
  an array of tables, one per monitor — if that feature is ever built, without reshaping the file
  twice. The `--videonest` command-line flag is unchanged and stays flat: a command line has no
  nesting to solve, so renaming it there would only be churn.
  **Superseded 2026-09-23 (Alex):** renamed to `--ref-videonest`, grouped in `--help` with the
  other four `--ref-*` flags — the flat/nested distinction above was reasonable, but a flag
  documented one screen away from `--ref-model`/`--ref-avg`/`--ref-probe-site`/`--ref-note`, and
  described in the same `[ref]` TOML table, that does not share their prefix reads as a typo. Also
  the day this flag stopped being a mere starting value: a two-phone campaign's first real session
  (`conversation_log.md`, 2026-09-23) had a window silently adopt the OTHER cot's phone as its
  reference, 0.56 s after hearing it first, 9.3 s before the correct phone was even heard.
  `Recorder.expected_videonest_id` fixes it: once given, `--ref-videonest`/`[ref].videonest` is
  locked for the whole session — not a default the window (or a GUI shortcut) can drift away from.
* **`[subject]` table and the `subj` command (Alex, 2026-10-14).** The subject code moves from a
  top-level `subject = "..."` to `[subject] id = "..."` (the old shape is refused with the new one
  spelt out), and the table gains the four covariates the SpO2 bias analysis stratifies by, which
  until then travelled as words inside `note`: `gest_age` (at birth, as the chart writes it,
  `"30w+2d"`), `age`, `weight_g` (current), `skin` (Monk Skin Tone scale 1–10). Same machinery as
  `[ref]`: `--gest-age/--age/--weight-g/--skin`, the console command `subj SUBJ01 <field> <value>`
  (so a value learnt after START still lands structured; `subj` and not `subject` because
  `subject <MAC> SUBJ01` already binds a board), a META event `subject.<field>=<value>`,
  `session.json` `launch.subject_info` (what was launched) and `sources[].subject_info` (what the
  board holds now), four read-only rows in the window after SUBJECT, and the converter replays
  them. Checked where set (`parse_subject_value`); a bad launch value refuses the launch.
  **Ages carry their unit** (Alex, same day: a later campaign may measure children or adults):
  a number and `d`/`w`/`m`/`y`, joined with `+` when needed — `14d`, `30w+2d`, `6m`, `34y` —
  kept as typed once checked; `age_to_days()` turns one into days for the analysis (month =
  365.25/12). Ranges: `gest_age` 20–45 weeks, `age` 0–130 years, `weight_g` 300–300 000, `skin`
  1–10. The name is `subject_info`, not `baby`, for the same reason. **`skin` is the Monk Skin
  Tone (MST) scale**: ten swatches published by Google with Dr Ellis Monk (Harvard, 2022), free
  at https://skintone.google; 1 the lightest, 10 the darkest; judged on the **dorsal side of the
  probe site, where the LEDs sit** (top of the foot on a newborn, skin behind the nail on a
  finger), never the sole, the palm or the face: palm and sole are light in everyone, and the
  face is not what the light crosses (2026-10-16; until then the text said "the foot", which
  has two very different sides). Daylight or white room light, swatch against the skin, closest
  number recorded; nail polish, a false nail or a pigment band at the site go in `note`; per
  session because a newborn's pigmentation darkens over the first weeks -- how fast, and how
  in a preterm, is an open question for the project (BACKLOG). MST and not
  Fitzpatrick because Fitzpatrick grades sun reactivity with few dark tones and the FDA's
  January 2025 draft guidance for pulse-oximeter clinical studies asks for MST (a source, not a
  certification). The same text is in `example.toml`, in `help subj` and in the SKIN tooltip.
  Why structured and not `note`: a free-text note is re-read by a person per session; a value is
  read by the converter and lands in the corpus. Why these four: gestational and postnatal age
  set the fetal-haemoglobin fraction and with it the R curve; weight approximates the tissue the
  probe sees in a preterm foot; skin tone is the best documented SpO2 bias. `probe-site` in
  `[ref]` stays, optional: Alex asked whether to drop it (the monitor's probe is always on a
  foot in this campaign); kept because absent it costs nothing, removing it would touch the
  format of recorded sessions, and the pre-/postductal distinction is real when it occurs.
* **The window's two boxes (Alex, 2026-10-14).** The left box is titled "TOML session
  configuration" and only shows; NEW EVENT moved to the right box, "Readings from the monitor,
  and events", under the readings table and full width — what the operator does, in one place.

---

## 10. What the converter produces (off-site)

**Exists since 2026-09-22: `tools/pulsenest_convert.py <session dir> [--csv auto|on|v04] [--out DIR]`.**
It is not a second implementation of anything: it constructs the same `Recorder` with a clock
that reads the `.pnraw` stamps, feeds it the recorded datagrams and re-issues the events of
`session_events.csv`, so the CSVs it writes are the live writer's output by construction. `--csv
auto` (default) rebuilds in the format the live files are in and compares each board CSV with the
live one byte for byte — verified on the frozen bench corpus in both formats — while `--csv v04`
and `--csv on` produce that format whatever the live one (the comparison runs only when it is the
live format). Until 2026-10-14 the default was `on`, the pre-v0.4 format, and the comparison ran
only then: every hospital session is recorded in v0.4 (the recorder's default since 09-22), so the
default run rebuilt the wrong format and reported DIFFERS; aligned the day Alex asked.
Output under `<session>/derived/`.
The replay `Recorder` takes the record's own `session_id` rather than stamping a new one: the id
is a header key in every CSV, and a record from before 2026-10-14 carries the minute form (§3).

Run after the session, never during it. Input: a session directory. Output: `derived/`.
With the live CSV in place (§2) the converter is no longer on the critical path: its first job is
to **verify** — rebuild each board's CSV from raw and compare it byte for byte with the live one —
and only then to produce what the live writer could not. With `--raw exceptions` there is nothing
to rebuild and it reports on the exceptions instead; with `--raw off` it only handles the
reference streams below. **A key added since (2026-10-16).** The comparison tolerates one thing
besides a renamed key (`KEY_SYNONYMS`): a snapshot line (`# @row N alg: ...`) of the rebuilt file
carrying a key the live one lacks, with every shared key equal and in the same order and every
other line byte-identical — reported as `identical (+key)`, not `DIFFERS`. The live file simply
predates the key: the 2026-10-13 sessions were written by a recorder that did not know
`afe_settle_freeze_enable` (in `$LCFG` since 10-08) and every verify since said DIFFERS for that
alone, as it would for each key that enters `$LCFG` (`keys_added_since()`).

* **One CSV per board**, in the existing capture format — the same columns, the same
  `# ...` note lines, the same `# event @row N: ...` lines that `LabCaptureWriter` writes, so
  every tool that reads a capture today reads these unchanged.
  **The board's own `#` lines are labelled.** In a capture CSV, `#` has so far meant "written by
  a person about this capture" (pre-notes, `# event @row N:`, post-notes). The firmware also
  emits lines beginning with `#` (`# STAT frame_dropped=...`), and dropping those in raw would
  make the two indistinguishable — the same ambiguity as the `.pnraw` header, one floor down.
  So the converter writes them as **`# from-board: # STAT ...`**, and any consumer can tell an
  annotation from a message. Named exactly as the live file (§2, **Filename**), from
  `session.json`, so nobody types a long filename in a hospital. `verify()` pairs a rebuilt
  file with its live twin on subject-or-MAC plus `<date>_<time>_pNN`, so sessions named under
  the pre-2026-09-29 rule (`SUBJ01_RESTING_…`) still verify byte for byte; for those, the
  converter also replays the condition the launch note used to seed (`Recorder.want_condition`).
* **`reference_spo2.csv`** — **written live since 2026-09-22, not by the converter**: what the
  commercial monitor showed, read two ways, in one file. `source` is `videonest` (OCR) or
  `operator` (typed); `id` is the device id or who typed; `kind` is `reading`, `correction` or
  `retraction`, and `supersedes` names the event a correction refers to, so nothing is ever
  rewritten. Columns: `t_epoch_us, iso_local, source, id, kind, spo2, pr, conf, seq, phone_ts,
  drift_ms, checksum_ok, event_id, supersedes, emit_ts, offset_ms, ntp` — a column that does not apply to a source is
  blank, never a zero. `phone_ts` is the phone's own clock **verbatim**, because that string is
  also the timestamp in the photograph's filename. Phone rows come only from the phone declared
  as this baby's reference. It is one measurement read twice, and the whole reason to have both
  is to compare them: side by side, sorted by time, that is two columns. The converter rebuilds it
  from the `.pnraw` and `session_events.csv` and must produce the same bytes.
* **A reconciliation report**: manual vs VideoNest at matching instants, which is what says
  whether the OCR can be trusted for the next campaign.

**Acceptance test for the converter**: feed it a raw stream recorded from a board and compare its
CSV byte for byte with what `LabCaptureWriter` produces from the same datagrams. Equal, or the
converter is wrong.

---

## 11. Personal data

Captures are health data, and several subjects are minors (`CAPTURE_SET_SPEC` §2.7).

* Coded subject identifiers only (`SUBJ01`), in every file, including free-text notes. The
  mapping to real people lives **outside** this repository.
* **Coded site identifiers too** (`BENCH`, `HOSP01`, `SITE01` — §3): the same reasoning, since a
  place and a date narrow down a person as effectively as a name. The code→place mapping lives in
  the same private file as the subject mapping.
* `captures/` is not committed (`.gitignore`), and **session directories are not committed
  either** — not even `session.json`, which names sites and operators.
* VideoNest's photos are part of the same body of data: same storage rules, and the phone's
  cloud sync must be off before the campaign.
* **Consent is not a field of this tool (removed 2026-09-21).** It was a session state with a
  command and a dropdown, none of which enforced anything, and Alex had not asked for it. It lives
  where he put it in the first place: the `consent` column of `captures/truth.csv`
  (`CAPTURE_SET_SPEC` §2.5, §2.7), filled in by hand, away from the cot side. A dropdown nobody is
  blocked by is a label that makes a tool look careful without making it careful.

---

## 12. Open decisions

| # | Question | Recommendation |
|---|---|---|
| D1 | Hub: `$VN1` as an auxiliary source | **Closed 2026-09-20: done.** `pulsenest_hub.AUX_PREFIXES` classifies on the first datagram; an aux source is forwarded like any other, never asked `$CFG?`, counted apart in `@PONG` and shown as `aux <kind>` in `@STATUS`. `fleet_monitor.py` and `fleet_ppg_viewer.py` import the same table and give it no row and no band. Verified against the three real boards plus a phone. |
| D2 | Compress closed `.pnraw` parts automatically? | Not during the session. Offer `--compress-on-close`, default off for the first campaign. Text compresses ≈ 8×, so it is the cheap way to keep `full` affordable if `exceptions` is not trusted yet. |
| D3 | ~~Live thin CSV?~~ **Closed**: the full live capture CSV (§2) replaces it — a once-per-second summary is not needed beside a file that is the deliverable. |  |
| D4 | Split period and alignment | **Closed 2026-09-20: 10 min on the local wall-clock boundary**, 256 MB ceiling. Reasoning in §5. |
| D6 | ~~Drop the T0–T3 class altogether?~~ **Closed 2026-09-22: dropped.** Alex asked what it meant twice in two days; the capture-set spec held cells from two orderings of it. Filename is `<SUBJECT>_<CONDITION>_…` (since 2026-09-29 `<SUBJECT>_<LOCATION>_…`, §2); a simulator is subject `SIM`; a commercial reference is rows in `reference_spo2.csv`. | closed |
| D5 | Should `session_events.csv` also be mirrored to a plain `.txt` log in operator-readable form? | The `@M`/`@E` lines in `pulsenest_recorder.log` already cover it. |

---

## 13. Implementation status — `tools/pulsenest_recorder.py` v0.1 (2026-09-20)

The first implementation, written for the campaign of the week of 2026-09-21. **Raw stream
first**: it implements §3, §4, §5, §6, §7, §8 and the console half of §9, and defers the live
capture CSV (§2) and the converter (§10). The reasoning: the CSV that will be written is now the
v0.4 format of `capture_csv_format_spec.md`, whose prerequisites (the column and key dictionary,
a new writer, a firmware notice when HGAC moves RF) do not fit before the campaign — while the
raw `$M4` frames carry every field, RF per sample included, so nothing recorded raw is lost and
the converter can produce the v0.4 CSV, `afe:` snapshots included, off-site afterwards.

Verified 2026-09-20: `test_pulsenest/pulsenest_recorder_test.py`, **80 offline and in-process checks**, plus the 15 of `test_pulsenest/capture_csv_test.py`
(a fake clock drives the core; then the real hub on a spare loopback port with two fake boards),
a 25 min session on the bench with the three V18 boards (the three split at 18:20:00.000, .008 and .014 — a 14 ms spread, which is the alignment the wall-clock boundary buys), and an earlier 8 s session: identified by MAC at once from the
hub's cache replay, 500,3 samples/s per board, 0 counter gaps, 5 frames per `@D`, 0,50 GB/h per
board — the figure §2.3 estimated.

What the implementation fixed in this document's wording, or added:

* **Split period: 10 min, aligned to the local wall clock** (D4 closed, §5). `next_wall_boundary_us()`
  computes the next multiple from the top of the hour, so a part that opens at 10:23:45 closes at
  10:30:00, and every board's parts line up. `--split-min` changes it; `--split-mb` is the ceiling.
* **The sample counter is followed, so the operator learns what the file alone would not.**
  A 25 min bench session on 2026-09-20 lost **40 samples on one board at 18:15:47** — real WiFi
  loss, four minutes away from any split — and nothing on screen said so. The recorder now reads
  the counter of each measurement frame (**only** the counter: what lands in the `.pnraw` is still
  the datagram verbatim, §5, and an unparseable line is skipped) and keeps, per source, `samples`,
  `gaps`, `samples_lost` and `restarts`. A forward jump is a gap; a counter going **backwards** is
  a **board restart**, not a gap. Both become `@M` notes, a warning in `pulsenest_recorder.log`, columns in
  `status` and fields in `session.json`. The authoritative per-frame check stays with the CSV
  writer (`capture_csv_format_spec` R12a); this is situational awareness at the cot side.
* **Session metadata is typed, not hand-edited** (§7): `subject <MAC suffix> SUBJnn`,
  `cond`, `videonest <id>`, `probe SUBJnn <model>` (WHICH probe, ISO's other half of "monitor") and
  `ref SUBJnn model|avg|site|note`. Each writes a **`META` event** (a kind added to §6's list) as
  well as updating `session.json`, so the metadata is auditable and survives in the `.pnraw` even
  if `session.json` is lost. `ref` covers the block §7 calls non-negotiable: the commercial
  monitor's model, its averaging in seconds and **its** probe site.
* **A runbook for the person at the cot side**: `docs/hospital_runbook.md` — the order of
  commands at the start, what to type during the session, how to close it, and a table of what
  to do when something looks wrong.
* **VideoNest, measured end to end for the first time (2026-09-20).** The phone at
  192.168.1.143 sending to the bench PC's LAN address on :5005 — the hub binds every interface, so
  the phone does not have to be on the hotspot with the boards. 30 s recorded alongside the three
  V18: **42 frames (≈1,4 Hz), 0 bad NMEA checksums, 0 sequence gaps**, classified `aux` by the hub
  and written to `raw/aux_vn_192.168.1.143_0001.pnraw`. Frame seen:
  `$VN1,314,96,0,0.98,1789927282311*23` (the build-7 shape; **build 8 dropped the `pr` field**,
  see below).
  Two numbers worth keeping. **The phone's timestamp runs 164–350 ms behind host arrival (median
  206)** — that is clock offset *plus* OCR and send time, and it is exactly what §10's `drift_ms`
  column is for; at the accuracy a video frame needs (tens of ms) it must be corrected, not
  ignored. And **the pulse rate field was 0 in every frame** while SpO2 read 96 at confidence
  0.98: whatever the camera was pointed at, PR was not being recognised. Worth settling before the
  campaign, since `value2` of a manual `REF_SPO2` is then the only pulse-rate reference.
* **`help` lists the commands, `help <command>` explains one** (Alex, 2026-09-20). The detail is
  where the *reason* lives, because an operator at a cot side has no spec to hand: `help spo2`
  carries the two rules that protect that reference (read the monitor's own screen, never correct
  for delay), `help site` explains why our probe site and the monitor's are different fields, and
  `help mark` says that a subject in free text is a subject no query will find. A test walks the
  `console()` source and fails if a command exists without an entry, or an entry without a
  command — help that drifts from the code is worse than none.
* **Who an event belongs to, and where its copies go** (Alex's question, 2026-09-20). Every
  event carries a `subject` and a `board_mac`. `spo2` and `site` always name a subject;
  `cond` takes an optional trailing one; `anchor` is session-wide by nature. **`mark`
  and `note` now take an optional LEADING `SUBJnn`** — `mark SUBJ02 nappy change` is attributed,
  `mark phototherapy on` stays session-wide (`subject=*`, `board_mac=*`). Before this the only way
  to say which baby a mark concerned was to write it in the free text, where no query will ever
  find it: the first rehearsal contains a literal `mark handling: nappy change SUBJ02`, which is
  the mistake this fixes. A first word is read as a subject only when it matches `SUBJ<digits>`,
  so `mark subject moved` is still a session-wide note about a probe.
  **The copies are deliberate and do not follow the attribution**: an event is mirrored into
  *every* open `.pnraw` as `@E` (§6) and into *every* open CSV as `# event @row N:`, whoever it
  names. A file that stands alone is worth more than a slightly shorter one — the row says whom it
  concerns, and a reader of one board's capture can still see that the lamp went on, or that the
  baby next door desaturated at the same instant.
* **`tier` → `truth` → gone** (2026-09-21 → 2026-09-22). Renamed once, reordered once, ticked
  once, derived once, then removed: see §9 and D6. The history is kept in `conversation_log.md`;
  the spec records only the outcome.
* **The live capture CSV is written (§2), and it writes TODAY's format, not v0.4** (Alex,
  2026-09-20). The reason it could not wait: **Flow CSV Viewer, one of the tools used most here,
  reads `.csv` and not `.pnraw`** — and §2.1's other argument held too, that a fault in a capture
  must be visible at the bench, not a week later. Today's format is what Flow and every tool in
  this project already read, and the `.pnraw` keeps everything needed to regenerate a v0.4 file
  later, so the column dictionary leaves the critical path entirely.
  The writer was **extracted** from `pulsenest_lab.py` into `pulsenest/capture_csv.py`
  (`CaptureCsvWriter`, `CAPTURE_COLS`): it lived inside a 16 000-line module that imports Qt,
  which the recorder exists to avoid. That is R3 of the CSV spec made true rather than
  aspirational — the lab, the recorder and the converter now index the frame with the same table,
  the one place where a mistake is silent. Checked by `test_pulsenest/capture_csv_test.py`, 15 offline
  checks of exactly that: each column reading its own field, `$M1`/`$M2` fallbacks, RF converted
  to ohms from a closed table, and a `$CFG` or `# STAT` refused instead of written as a
  well-formed row of garbage.
  Per board: `HOST_T_US` plus all 35 columns, pre-notes naming the session and carrying the
  board's `$CFG` verbatim as `# from-board:`, operator events as `# event @row N:`, and post-notes
  with the row and skip counts. Written **after** the `.pnraw` record and in its own `try/except`
  (§2.2): a parsing bug costs rows in the CSV and leaves the raw stream untouched, and
  `csv_errors` counts them separately in `session.json`.
  **Filename (Alex, 2026-09-29): `<SUBJECT>_<LOCATION>_<YYYYMMDD>_<HHMMSS>_pNN.csv`** —
  `SUBJ08_HOSPNAV_20260923_114230_p01.csv`. Subject first, as in R16 of
  `capture_csv_format_spec.md`, so files of several campaigns in one flat folder group by baby;
  location beside it, the same code as the session directory. Nothing typed as free text reaches
  it: not the note, not the condition (both stay in the header and in `session_events.csv`).
  No MAC: one session records one board (`--board`), and `# source_mac=` names it. With the
  subject bound at launch (`--subject`, `--config`, always in a hospital) the part **opens under
  its final name**, so a crash leaves it named. Only a board still unbound opens as
  `<MAC>_<date>_<time>_pNN.csv`, and every part is renamed at close to the subject it has then.
  *Before 2026-09-29* the name was `<SUBJECT>_<CONDITION>_…`, reached only at close and only if a
  condition had been set — which the launch note did silently — so one campaign could hold both
  shapes. Recorded files are not renamed (append-only applies to what was recorded).
  **Cost, measured:** 2,85 MB per board per 20 s = **~510 MB/h**, on top of the 0,5 GB/h of
  `.pnraw`: about **1 GB/h per board**, 24 GB for three boards over eight hours. That is the
  argument for `--raw exceptions` (240 kB/h, §2.3) as soon as the pipeline is trusted — the live
  CSV is precisely what earns that trust. `--csv off` turns it off; **`--csv v04` (2026-09-22)**
  writes the v0.4 container of `capture_csv_format_spec.md` instead — same rows, keys instead of
  notes, the configuration as `afe:`/`timing:`/`alg:` snapshots, clock anchors instead of the
  `HOST_T_US`/`FW_SmpCnt`/`FW_Ts_us` columns, RF in the snapshot rather than a column. **`v04` is
  the default since 2026-09-22** (Phase 5: a full 10-minute part opened in Flow CSV Viewer, both
  parts reproduced byte for byte by the converter); `--csv on` keeps the pre-v0.4 format available.
* **An auxiliary source is judged silent on its own timescale** (measured 2026-09-20, second
  rehearsal). A board emits 100 datagrams/s, so `SOURCE_SILENT_S = 5` is already 500 lost. A phone
  emits when its OCR has a reading: **0,81 Hz measured, median gap 0,9 s, p90 2,7 s, longest 6,5 s
  — and its sequence numbers were continuous throughout**, so nothing was lost; it simply speaks
  slowly and irregularly. At 5 s it tripped the alarm three times in four minutes for behaving
  normally. `AUX_SILENT_S = 30` (about four times the longest normal gap) in
  `pulsenest_recorder.py`, `AUX_LOST_S = 30` in `fleet_monitor.py`. The reasoning is not
  cosmetic: an alert that cries wolf stops being read, and the one time the phone is really dead
  nobody will look.
* **A phone names itself, and we treat that name as we treat a MAC** (agreed with Alex,
  2026-09-20). The contract, for VideoNest to implement:

      $VN1,<seq>,<spo2>,<conf>,<phone time>,<id>*<checksum>                       (2026-09-20)
      $VN1,<seq>,<spo2>,<conf>,<capture_ms>,<emit_ms>,<ntp>,<id>*<checksum>      (2026-09-22, option E)

  `<id>` is **appended, never inserted**: a reader written for build 8 keeps working unchanged,
  and the two shapes coexist — the same rule R18 of the CSV dictionary applies to its own columns.
  It is a short label **the operator sets in the app and tapes to the phone's case**, 1–8 ASCII
  letters, digits, `_` or `-`; a label a person chose beats one derived from the hardware, because
  it is readable on the device and because a phone's hardware identifier is personal data in a way
  a board's MAC is not (§11). The checksum is the XOR of the new body, as always.

  **Why it matters, and it is not cosmetic:** until now a phone was identified by its IP alone.
  With two or three phones, nothing said which one watched which baby except an address that is
  valid for one session; and a phone whose lease changed mid-session started a *second* file with
  nothing linking the two, where a board in the same situation continues in the same file because
  its MAC matches. With the id, `pulsenest_recorder.py` names the stream `aux_vn_<ID>`, merges the
  same phone across an IP change (`@M source moved … vn_id=…`), and records `vn_id` per source in
  `session.json`; `fleet_monitor.py` shows an `ID` column in its SOURCES block. **A frame without
  an id is still recorded**, named by IP exactly as before.
* **The fourth field is the phone's LOCAL TIME as text, not epoch milliseconds (2026-09-22).**
  Measured against the real phone: `$VN1,1,89,0.95,2026-09-22 00:21:26.261,J6plusACM*3D`. The
  spec described `<ts_ms>` from an earlier build, and the first live recording rejected **every
  frame, 14 of 14**, while the synthetic fixture passed — a fixture written by the same hand as
  the parser proves nothing. Both shapes are read now (bare digits = epoch ms), and the field is
  written to the CSV **verbatim**, because that string is also the timestamp in the photograph's
  filename: the row already says which picture to open.
* **The phone's clock runs about 2 s behind arrival here, and it is probably not the clock.**
  34 frames: mean drift **−2 023 ms**, from −2 356 to −1 951, a spread of 405 ms. A clock offset
  would be constant to the millisecond; 405 ms of spread says this is **elapsed time inside the
  phone** — the instant stamped is when the picture was taken, and the OCR and the send happen
  after. It matters: 2 s at 500 Hz is a thousand samples, so a reading placed on our timeline by
  this stamp lands two seconds early. The earlier figure of 164–350 ms was measured on the old
  epoch field and is not comparable. **Closed 2026-09-22 (option E, implemented on the phone the
  same day):** the frame carries a second stamp, the emission time, taken just before `sendto`.
  `emit − capture` is the phone's processing (measured 260–620 ms); `arrival − emit` is network
  (1–20 ms on the local WiFi) plus the clock offset — so `offset_ms` in `reference_spo2.csv` is
  the offset between the two clocks, per frame, and a reading is placed at `capture − offset`.
  Both stamps are epoch ms (UTC), no longer local-time text. The CLOCK ANCHOR photograph stays
  as an independent check of the same number, not as the way to obtain it.
* **VideoNest build 8 (2026-09-20) drops `pr` from the frame**: `$VN1,<seq>,<spo2>,<conf>,<ts_ms>`,
  four fields where there were five, and the NMEA checksum is over the new, shorter body. It read 0
  in every frame anyway (measured above). **Nothing in this repository had to change to keep
  working**: the hub matches the four-byte tag and never parses the body, the recorder classifies on
  the same prefix, and the checksum is verified by the converter, which does not exist yet — the
  decision in §5 not to interpret what is recorded is what made a wire-format change a
  documentation task. What did change: the fixtures, the reference file's columns (§10, no `pr` from the phone),
  and one defensive fix — `_watch_counter` matched any `$M` tag when reading a board's sample
  counter and now matches `$M1,`…`$M4,` in full, because **another source on this wire may use a
  `$Mn` tag** (build 8 names one `M5`) and reading its sequence number as our sample counter would
  invent gaps and restarts. **Closed the same day**: `$M5` is an option in VideoNest to send that tag instead of
  `$VN1`, and it will not be used. The rule it settles is worth stating once: **`$Mn` is the
  boards' namespace** — `$M1`…`$M4` exist, `$M5` was a name our own firmware had considered —
  and a source that is not a board must not take a name from it. If one ever did, the hub
  would classify the phone as a board again (its `AUX_PREFIXES` holds `$VN1` only), query it
  three times, and draw it in both fleet tools; adding `$M5` to `AUX_PREFIXES` instead would
  permanently hand a name of ours to something that is not a board. The guard in
  `BOARD_FRAME_TAGS` stays regardless: it costs nothing and it is simply more correct.
* **`session_id` as the first column of `session_events.csv`** (§6), rather than a session-id
  prefix on every filename.
* **`session_events.csv`, not `events.csv`** (Alex, 2026-09-20). It pairs with `session.json`, so
  everything at session level shares a prefix, and it reads as *the* events of this session rather
  than some events. The word `events` stays, because it is already the vocabulary of the `@E`
  record, the `event_id` column, `EVENT_KINDS` and the `# event @row N` line of the CSV format —
  renaming it to "annotations" would break that chain for nothing. Deliberately **not**
  `<SESSION_ID>_events.csv`: the directory is the unit that gets copied (§3), and if files ever
  need to identify themselves outside it, all three must, not one.
* **The log is named after the program that writes it**: `pulsenest_recorder.log`, not
  `recorder.log` (Alex, 2026-09-20), the convention `pulsenest_hub.log` and
  `fleet_ppg_viewer_faulthandler.log` already follow — inside a session directory the reader
  should not have to guess who wrote a file.
* **Vocabulary: "split" / "part"**, never "rotate": in Spanish *partir el fichero* / *parte* (Alex, 2026-09-20). CLI `--split-min`, `--split-mb`; code `_split_if_due()`.
* **`seq` continues across parts** within a source (it does not restart at 1 in part 0002): a
  gap in `seq` anywhere in a source's parts is a dropped record. §5's "per file from 1" meant
  "from 1 in the source's first file".
* **A torn tail is reported, not returned as data.** `read_pnraw()` — the reader the converter
  will build on — follows every `@D`'s `<len>`, and refuses a file whose last line has no
  newline (`truncated tail`) or whose last `@D` is short (`truncated @D <seq>`), as well as a
  file that does not start with `@PNRAW1`.
* **Console commands** (§9, no GUI): `spo2 SUBJ01 96 [pr]` (range 50–100 enforced), `mark
  [text]`, `note <text>`, `anchor` (CLOCK_ANCHOR), `site SUBJ01 <text>` (PROBE_SITE, also into
  `session.json`), `subject <MAC suffix> SUBJ01` (binds a board to a subject so a `REF_SPO2`
  carries its `board_mac`), `status`, `quit`. The same lines are accepted on `--event-port` (a
  local UDP port) for the panel process of §9; the panel itself is not written yet.
* **`--raw off`** writes no `raw/` at all but still keeps `session_events.csv`, `session.json` and the
  log, so a bench run with the lab doing the CSV loses nothing of the operator's.
* **`--raw exceptions`** judges a datagram as a whole: it is skipped only when every line is a
  `$M4` with exactly 36 tokens (tag included, the count `pulsenest_lab.py` checks); `$CFG`,
  `$TCFG`, `$LCFG`, `$TIMING`, `# STAT`, `$ERR`, a short frame, a 37th field or a frame mode
  other than `$M4` keep the whole datagram. `session.json` counts what was skipped per source.
* **Identity**: the MAC is taken from the first `$CFG` of an IP; the identity fields (`board`,
  `fw`, `lib`, `build`, `libsha`, `elfsha`, `idfver`) and the `$CFG` line verbatim land in
  `session.json` under `firmware`. A later `$CFG` from the same IP refreshes them (an OTA
  mid-session). `$VN1` as first datagram makes the source `videonest` (§12 D1 still open on the
  hub's side: the recorder classifies on its own).
* **A board back on a new IP** (same MAC) is merged into the owner source: its datagrams
  continue in the same part, `ips[]` in `session.json` gets the new lease with `from`/`to`
  times, and an `@M source moved ip=… -> …` note marks the row.
* **Silence** ≥ 5 s is noted once (`@M source silent for 5 s`) and its end too (`source back
  after silence`). Neither stops anything (§8).
* **`session.json`** is rewritten atomically (temp file + `os.replace`) at open, whenever a
  stream opens or a subject/site changes, and at close with `closed{}` including
  `clock_drift_us` = (epoch − mono) at close minus at start.
* **Free space**: refused at start below `--min-free-gb` (default 2 GB) — checked *before* anything
  is created, so a refused start leaves no empty session directory, and reported as two lines on
  stderr with exit code 2 rather than a traceback — checked every minute,
  warns below twice the floor and stops cleanly below it (`SESSION_END reason=disk`).
* Files are opened unbuffered (`buffering=0`), so §8's "flush every 1 s" is implicit; fsync
  every 10 s, on every split and on close; `session_events.csv` fsyncs on every row.

Not yet: the live CSV (§2), the converter (§10), the panel process (§9), `--compress-on-close`
(D2), and the hub-side classification of the phone (D1).


---

## 14. The session launcher — `tools/pulsenest_session.py` (2026-10-14)

**What it is for.** The runbook (§2) asked the person at the cot side to open a terminal and type
one `--config` line per cot, and to check the day before, on paper, that the boards run the same
firmware, that the phones send, that the disk and the clock are right. For anyone who is not the
author the terminal is the hard part. The launcher is that checklist, checked live, with a START
button per cot. It was proposed as a function of `pulsenest_lab.py` and deliberately is not one:
the lab is the controller (it can `$SET` a board), it is the program pyqtgraph has crashed, and
nothing a session depends on may depend on it. The lab's **SESSION** button only starts the
launcher, as a detached process.

**What it shows.** (a) *Boards on the air*: IP, MAC, `fw`, `lib`, `build`, `elfsha`, datagram
rate, live/SILENT (5 s, the recorder's own threshold; red past 60 s), merged by MAC as the
recorder binds them; one line says whether every identified board runs the same image (`fw` +
`elfsha`), amber if not. (b) *Phones heard*: a table of the VideoNest device ids seen in `$VN1`
frames, with IP, frame rate, the same live/SILENT ageing, the `offset ms` of the last frame
(arrival − emission, the CSV's `offset_ms`; blank for the one-stamp shape) and the last frame
itself, raw, as it arrived — the one place to see what the phone sends (the hub replays nothing
for phones, so a phone is listed once it has sent since the launcher opened). The three tables sit in a
vertical splitter and every column is sized to its contents (Alex, 2026-10-14).
(c) *Disk*: free space where sessions are written, as hours of recording for the boards on the
air at 17 MB/min each (§1 of the runbook); red below the 2 GB floor at which the recorder refuses
to start. (d) *The clock*, large, for the CLOCK ANCHOR photograph. (e) *Cots*: one row per
`.toml` in `docs/session_configs` (Alex, 2026-10-14: the files stay there and are edited by
hand), read with the recorder's own `load_session_config`, so a file the recorder would refuse is
shown with its error instead of a START. Per row: subject, `board` suffix, the live MAC it
matches (amber *not on the air*, red *AMBIGUOUS* naming both — the recorder would stop on it;
a matched board that has gone quiet shows `SILENT n s` instead of staying green), the declared
phone as *heard n s ago* (green, amber past 5 s, red past 60 s) or *NOT heard*, and the state of
the process started from here.

**What it does.** START runs **exactly** the runbook's command line —
`pythonw tools/pulsenest_recorder_gui.py --config <file>` (`--hub` only when not the default) —
as a detached process: a new process group, no inherited stdio, the same flags with which
`hub_client.launch_hub` starts the hub. So one process per baby survives, the launcher can be
closed or crash, and FULL substitution holds (nothing from the launcher is merged into a cot).
A running cot cannot be started twice; a cot that ended says how (see below) and can be
started again. The `.toml` files are watched (name, mtime, size polled once a second, which an
editor that saves by rename cannot fool): a new, edited or removed file changes the table by
itself, and a running cot keeps its process across a re-read -- and the values it was started
with, since the recorder reads its `.toml` once, at START (the box is titled "SESSION / SUBJECT
config files (.toml in <folder>) -- a session reads its file once, at START", Alex 2026-10-15).
CHANGE FOLDER… (same day) points the table at another folder, remembered in the launcher's
`.ini`; `--configs` on the command line still wins. It is a file dialog filtered to `*.toml`, not
a folder dialog: the system's folder dialog shows no files, so the operator could not tell the
right folder by its contents (Alex); any `.toml` inside is picked and its folder taken. Every column header, button and status
label carries a tooltip: the launcher is the operator's only screen before START. A cot is started
one at a time, from its row: START ALL COTS stood beside the table until 2026-10-15, when Alex
removed it because one click could open a session on every file in the folder, wanted or not.
**START SELECTED / STOP SELECTED (2026-12-02, Alex: six boards on one subject are six files).** Every
file that reads, except the template, carries a tick in its first column (unticked at every start of
the launcher; not remembered). START SELECTED does what each ticked row's own START does, for those
not running: nothing starts that was not ticked, which is what START ALL lacked. The starts are
spaced `START_GAP_MS` (2 s) apart, top to bottom, the first at once: a session directory is named
`<subject>_<site>_<date>_<time to the second>` and the recorder refuses one that exists, so six files
on one subject started together would give one session and five refusals. Two seconds rather than
one because what must differ is the second in which each recorder creates its session, after Python
and Qt have loaded, and that time varies. While it waits the button reads `STARTING… n to go` and is
disabled; a file unticked, removed or started by hand meanwhile is skipped. STOP SELECTED asks
ONE question naming the sessions, then creates each one's stop file: the launcher hands every recorder
it starts `--stop-file <path>` (a unique path in the temp folder), and the recorder window, on its 1 s
tick, removes the file, stops with reason `launcher` (SESSION_END `reason=launcher`) and closes
without its own question -- the same way out as `--duration`. Never a kill: a killed recorder leaves
no SESSION_END. Only sessions started from this launcher in this run of it can be stopped from it;
any other is stopped from its own window. Two buttons rather than one START/STOP: with some ticked
sessions running and some not, a single button could not say which it would do. Each shows in
brackets how many sessions it would act on and is disabled at zero.
PULSENEST LAB took its place and starts `pulsenest_lab.py` detached (the engineer's tool, not
needed for a session; one copy at a time from here). FLEET MONITOR starts
`tools/fleet_monitor.py` under console python in a console of its own; PPG VIEWER starts
`tools/fleet_ppg_viewer.py` detached. EDIT and the folder link above the table (OPEN CONFIGS
FOLDER until 2026-10-15) hand the file or the folder to the system (no editor of ours). A process
that is no longer running is described in words from its return code -- ended (0), cancelled (1),
refused to start (2, the recorder's own "not starting"), crashed (anything else) -- not as
`exited rc=N`, which meant nothing at the cot side (Alex, same day).

**What it cannot do.** It is a read-only hub subscriber, like the fleet monitor: no `$SET`, no
`$MODE`, by construction. It has no pyqtgraph. It writes nothing but its window geometry
(`tools/pulsenest_session.ini`, per machine).

**Test.** `test_pulsenest/pulsenest_session_test.py`: the model with synthetic `$CFG`/`$M4`/`$VN1`
datagrams and a temporary configs folder (matching, ambiguity, a new DHCP lease, a broken file,
the command lines), then the real window offscreen with a fake hub client and a fake spawner
(START once, never twice, no START ALL, the ticks with START / STOP SELECTED, the lab button, RELOAD keeping a process, the monitor's own
console, the client closed and the processes left alone at close).

**The network (2026-10-16).** Every board and phone sends to `192.168.137.1`, the address Windows
gives the Mobile Hotspot; in a hospital there is no internet to share, so the hotspot shares the
KM-TEST loopback adapter (`scripts/hotspot.ps1`, runbook §1 bis). The launcher watches whether the
laptop has that address (`laptop_ips()`, standard library, every 2 s) and says so on a NETWORK
line: green up; red, with **TURN ON in3wifi…**, when down **and nothing is on the air**; amber,
no button, when sources arrive by another network (the lab's router: turning the hotspot on would
move them, since a board tries in3wifi first). The dialog (`hotspot_offer_text()`) says what
changes, what does not, that no internet, no administrator and no install are involved, and asks;
only on Yes does a worker thread run `hotspot.ps1 on` (`run_hotspot()`, exit codes 0 on / 3 off /
2 no adapter / 1 failed, fixed in the script's header so no prose is parsed). It opens by itself
once per run; the button stays. A missing loopback adapter is **never installed by the launcher**
(a device install from a session launcher is what a hospital's IT rightly fears): it is said in
red and, on request, `hdwwiz.exe` is opened elevated with the steps in the dialog (Alex,
2026-10-15/16: "siempre solicitando la aprobación del usuario antes del cambio y explicando qué se
va a cambiar y por qué"). Since fw 0.23 the boards come back by themselves when the hotspot does.

**One row per board (2026-10-16).** The boards table is keyed by address, but a board is its MAC:
when a `$CFG` arrives with a MAC already listed under another address (a reboot, a new lease, a
board reset from the home router onto in3wifi), the old row is dropped, not left `SILENT` for
ever beside the live one (Alex, same day).

**The sessions folder (2026-10-16).** A property of the laptop (an external SSD at 1 GB per board
and hour), not of the cot, so it is the launcher's: a line under the free space, `sessions in
<folder>` as a link that opens it, **CHANGE FOLDER…** beside it (a folder dialog: the folder is
the thing), remembered in `pulsenest_session.ini` as `sessions_dir`, `--sessions DIR` on the
command line winning over it, and handed to every recorder started from here as `--out` (omitted
while it is the recorder's own default, so the cot's command line stays the runbook's). The free
space is measured there, at the folder or its nearest existing ancestor. A chosen folder is proven
writable first (created if need be, a temporary file written and removed) or refused with the
reason; a remembered folder that is not there at start falls back to the default **and says so in
amber** -- an unplugged disk must not silently become the internal one. Not in the `.toml` (per
cot: it would scatter a campaign) nor in the recorder's `.ini` (each window would read its own,
and the launcher would not know which disk to measure).
