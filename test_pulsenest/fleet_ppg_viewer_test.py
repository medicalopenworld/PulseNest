"""Offline checks for tools/fleet_ppg_viewer.py — the data behind the bands, and the window.

Feeds synthetic $CFG and $M4 datagrams into BoardTrace directly, so it needs neither a hub nor a
board, then builds the real Qt window offscreen to check a band appears per board and the curves
receive the points. Runs in a couple of seconds:

    python test_pulsenest/fleet_ppg_viewer_test.py

Covers what the viewer promises: PPG read from the right field, decimation, the window trimmed by
TIME (not by a point count), identity and colour by ProbeState, LOST after 2 s of silence, one
band per MAC across a DHCP change, and that a malformed line never raises.
"""
import math
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tools.fleet_ppg_viewer as V  # noqa: E402
import pulsenest.fleet_trace as T    # noqa: E402
import pulsenest.fleet_widgets as W  # noqa: E402

# Before anything constructs a Viewer: its closeEvent writes settings, and a test must never
# land in the user's real fleet_ppg_viewer.ini.
import tempfile  # noqa: E402
V.SETTINGS_FILE = os.path.join(tempfile.gettempdir(), "fleet_ppg_viewer_test.ini")
if os.path.exists(V.SETTINGS_FILE):
    os.remove(V.SETTINGS_FILE)

print(f"== {os.path.basename(__file__)} ==  offline checks of the PPG viewer")

ok = []


def check(cond, msg, detail=""):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + msg + (f"  [{detail}]" if detail and not cond else ""))


def frame(ppg, probe="2", mode="M4", spo2="97.5", spo2_sqi="0.99",
          hr3="61.0", hr3_sqi="0.99", extra=None):
    """A $M4 with the fields this viewer reads at their spec positions, junk elsewhere.

    `extra` is {field index: text} for the statistics rows, which read the whole frame.
    """
    p = [mode, "1000", "0"] + ["0"] * 33
    p[T.PPG_FIELD] = ppg
    p[T.PROBE_FIELD] = probe
    p[T.SPO2_FIELD], p[T.SPO2_SQI_FIELD] = spo2, spo2_sqi
    p[T.HR3_FIELD], p[T.HR3_SQI_FIELD] = hr3, hr3_sqi
    for idx, text in (extra or {}).items():
        p[idx] = text
    return ("$" + ",".join(p) + "*00\r\n").encode()


PI_FIELD = 13          # spec §4.2, the field the statistics test drives


def saved_zoom_text(key):
    """One board's entry in group zoom of the settings file ('' when it has none)."""
    from PyQt5 import QtCore as _qc
    return _qc.QSettings(V.SETTINGS_FILE, _qc.QSettings.IniFormat).value(f"zoom/{key}", "", type=str)


CFG = (b"$CFG,sr=500,board=incunest_V18,mac=10:51:DB:50:87:A4,fw=0.13,lib=0.93*00\r\n")
now = time.monotonic()

# ── the field it reads, and the decimation ────────────────────────────────────────────────
tr = T.BoardTrace("192.168.137.128", now)
tr.feed(CFG, now)
for i in range(T.DECIM):
    tr.feed(frame(f"{1e-5 * (i + 1):.6e}"), now)
check(len(tr.y) == 1, f"1 point kept per {T.DECIM} samples", f"{len(tr.y)} points")
check(tr.samples == T.DECIM, "every sample counted before decimation", str(tr.samples))
check(abs(tr.y[-1] - 1e-4) < 1e-9, "the value comes from PPG_DISP (field 9)", str(tr.y[-1]))
check(tr.probe == "APPLIED", "ProbeState read and named by its enumerator", tr.probe)
check(tr.label() == "50:87:A4 incunest_V18", "labelled by MAC tail and board", tr.label())

# ── the window is trimmed by time, not by a point count ───────────────────────────────────
old = T.BoardTrace("192.168.137.9", now - 60, window_s=2.0)
for k in range(30):                       # 3 points, spread over 30 decimated samples
    old.feed(frame("1.0e-05"), now - 3.0)
for k in range(30):
    old.feed(frame("2.0e-05"), now - 0.5)
before = len(old.y)
old.trim(now)
check(before == 6 and len(old.y) == 3,
      "trim() drops what fell out of the 2 s window and keeps the rest",
      f"{before} -> {len(old.y)}")

# ── state, colour and silence ─────────────────────────────────────────────────────────────
check(tr.state_colour(now) == T.GREEN, "APPLIED is green")
tr.feed(frame("1.0e-05", probe="4"), now)
check(tr.probe == "ONLY_LED_SAT" and tr.state_colour(now) == T.RED,
      "any other probe state is red", tr.probe)
check(not tr.is_lost(now) and tr.is_lost(now + 3),
      "LOST after 2 s of silence, not before")
check("LOST" in tr.title(now + 7) and "7 s" in tr.title(now + 7),
      "the title says how long it has been quiet", tr.title(now + 7))
fresh = T.BoardTrace("192.168.137.50", now)
check(fresh.state_colour(now) == T.GREY, "grey until a frame says what the probe is doing")

# ── the bedside numbers ───────────────────────────────────────────────────────────────────
num = T.BoardTrace("192.168.137.80", now)
num.feed(CFG, now)
num.feed(frame("1.0e-05", spo2="97.5", spo2_sqi="0.99", hr3="61.4", hr3_sqi="0.95"), now)
html = num.numbers_html(now)
check(">98<" in html or ">97<" in html, "SpO2 shown as whole digits", html[:200])
check("61</nobr>" in html, "HR3 shown as whole digits")
check(T.SPO2_COLOUR in html and T.HR_COLOUR in html,
      "both bright: each SQI is above the 0.9 threshold")
check("% SpO2" in html and "bpm HR3" in html,
      "the unit line names the measurement, so no separate label is needed", html[:200])
check(html.index("bpm HR3") < html.index("61</nobr>"),
      "the unit line sits above its digits, not under them", html[:200])
# The heart is beside the rate and nowhere else: SpO2 has no pulse to announce.
check(T.HEART in html and html.index(T.HEART) < html.index("61</nobr>"),
      "a heart to the left of the rate", html[:200])
check(T.HEART not in html.split("bpm HR3")[0], "and no heart beside the SpO2")
check(T.RED in html, "the heart is red while the reading is good")
# A table cell's valign, not a span's vertical-align: Qt accepts the latter into the char
# format and paints the glyph on the baseline regardless (measured in pixels, 2026-09-19).
check("valign='top'" in html, "and it rides at the top of the digits, not on the baseline")
check("align='right'" in html, "its table is floated right, or the line stops being flush")
# Counting <div>s was the first version of this check and it counted wrong (7, not 5) while
# the HTML was right. Assert the thing that matters instead: one big line and one unit line
# per measurement, and no trace of the 11pt label that used to sit above them.
check(html.count("44pt") == 2 and html.count("12pt") == 2 and "11pt" not in html,
      "two lines per measurement, not three: the small label above is gone", html[:200])

# A firmware -1.00 is not a measurement: a monitor shows --, never the sentinel and never the
# last good value.
num.feed(frame("1.0e-05", spo2="-1.00", spo2_sqi="0.00", hr3="-1.00", hr3_sqi="0.00"), now)
html = num.numbers_html(now)
check(html.count("--") == 2 and "-1" not in html,
      "an invalid reading shows -- , never the -1.00 sentinel", html[:200])
check(T.DASH_COLOUR in html and T.SPO2_COLOUR not in html,
      "and it is greyed, not coloured as if it were a reading")

# Below the SQI threshold the digits dim: still shown, visibly less trustworthy.
num.feed(frame("1.0e-05", spo2="95.0", spo2_sqi="0.40", hr3="61.0", hr3_sqi="0.99"), now)
html = num.numbers_html(now)
check(T.SPO2_DIM in html and T.HR_COLOUR in html,
      "a low-SQI SpO2 dims while a good HR3 stays bright", html[:200])

# A board that fell silent must not keep displaying its last numbers.
check(num.numbers_html(now + 9).count("--") == 2,
      "once LOST, both numbers go to --")

# ── the statistics panel ──────────────────────────────────────────────────────────────────
st = T.BoardTrace("192.168.137.70", now)
st.feed(CFG, now)
for i in range(T.DECIM):                       # a ramp 1..10 in PI, one full decimation group
    st.feed(frame("1.0e-05", extra={PI_FIELD: f"{i + 1}.0"}), now)
check(st.stats_shot == {} and st.stats_rows_text()[1][1:] == ["---"] * 4,
      "before the first window closes there is no statistic, and the panel says ---",
      str(st.stats_rows_text()[1]))
check(st.maybe_snapshot(now + 0.5) is False, "the window does not close early", "0.5 s")
check(st.maybe_snapshot(now + T.STATS_WINDOW_S) is True,
      f"it closes after STATS_WINDOW_S ({T.STATS_WINDOW_S} s), on its own clock and not the redraw")
mean, sd, lo, hi = st.stats_shot[PI_FIELD]
# The point of doing this before the decimation gate: 10 samples went in, 1 point reached the
# curve, and the statistic must describe the signal, not the 50 Hz picture of it.
check(abs(mean - 5.5) < 1e-9 and lo == 1.0 and hi == 10.0 and len(st.y) == 1,
      "mean/min/max come from every sample, not from the decimated ones",
      f"mean={mean} min={lo} max={hi} points={len(st.y)}")
check(abs(sd - math.sqrt(sum((v - 5.5) ** 2 for v in range(1, 11)) / 10)) < 1e-9,
      "SD is the population one (/n), as SIGNAL STATS computes it", str(sd))
check(st.stats[PI_FIELD].n == 0, "and the accumulator restarts for the next window")

# Nothing arrives in the next window: the panel must go back to --- rather than keep showing a
# second-old mean as if it were current. This is what a silent board looks like.
st.maybe_snapshot(now + 2 * T.STATS_WINDOW_S)
check(all(row[1:] == ["---"] * 4 for row in st.stats_rows_text()[1:]),
      "a window with no samples shows ---, never the previous one",
      str(st.stats_rows_text()[1]))

# One table, always the four statistics.
for i in range(4):
    st.feed(frame("1.0e-05", extra={PI_FIELD: "2.0", 4: "1048576", 31: "1.2300e-05"}), now)
st.maybe_snapshot(now + 3 * T.STATS_WINDOW_S)
full = st.stats_rows_text()
check(len(full) == len(T.STATS_ROWS) + 1,
      f"one table with all {len(T.STATS_ROWS)} signals (plus a header), no mode to choose",
      str(len(full) - 1))
check(full[0] == ["signal", "mean", "sd", "min", "max"],
      "mean, SD, min and max, always the four", repr(full[0]))
check(len({len(row) for row in full}) == 1,
      "every row has the same cells", str(sorted({len(row) for row in full})))
check(all(len(c) <= len(T.VAL_CHARS) for row in full[1:] for c in row[1:]),
      "and no cell is longer than the width its column was measured for",
      str([c for row in full[1:] for c in row[1:] if len(c) > len(T.VAL_CHARS)]))
by_label = {row[0]: row[1:] for row in full}
check(by_label["PI %"] == ["2.00", "0.00", "2.00", "2.00"],
      "a steady signal reads mean=min=max and SD 0", str(by_label["PI %"]))
check(by_label["OT1 ppm"][0] == "12.30", "OT is shown in ppm, as the lab does",
      str(by_label["OT1 ppm"]))
check(by_label["LED1"][0] == "1048576", "raw ADC rows keep every digit",
      str(by_label["LED1"]))

# The markup: a real <table>, because the font SIGNAL STATS asks for is proportional here and
# padded spaces do not align in a proportional font.
label_w, value_w = 90, 70
html = st.stats_html(label_w, value_w)
check(html.count("<tr") == len(T.STATS_ROWS) + 1 and "<pre" not in html,
      "every signal is a table row, not a padded line", html[:80])
check(html.count(f"width='{value_w}'") == 4 * (len(T.STATS_ROWS) + 1)
      and html.count("align='right'") == 4 * (len(T.STATS_ROWS) + 1),
      "the four value columns are a measured width and right-aligned")
check(T.STATS_HEAD_BG in html and T.STATS_BODY in html,
      "and it wears SIGNAL STATS's colours")
# Boxed cells (2026-10-20): by row label, toggled, and every cell keeps a border so nothing moves.
check(T.STATS_HILITE not in html and html.count("border:2px solid") == 5 * (len(T.STATS_ROWS) + 1),
      "nothing boxed: every cell has a border in its own background colour, none gold")
check(st.toggle_highlight("PI %", 1) is True and st.toggle_highlight("signal", 4) is True,
      "a click boxes a cell, header included")
html_b = st.stats_html(label_w, value_w)
check(html_b.count(f"border:2px solid {T.STATS_HILITE}") == 2
      and html_b.replace(T.STATS_HILITE, "").count("border:2px solid") == html.count("border:2px solid"),
      "two boxed cells, gold, and the table otherwise unchanged")
check(st.toggle_highlight("PI %", 1) is False and st.highlighted == {("signal", 4)},
      "a second click removes the box", str(st.highlighted))

# ── one band per MAC across a DHCP change ─────────────────────────────────────────────────
traces = {}
a = traces["192.168.137.7"] = T.BoardTrace("192.168.137.7", now - 30)
a.feed(CFG, now - 30)
check(T.merge_by_mac(traces, a) is None, "nothing to merge with a single board")
b = traces["192.168.137.99"] = T.BoardTrace("192.168.137.99", now)
b.feed(frame("1.0e-05"), now)
check(T.merge_by_mac(traces, b) is None and len(traces) == 2,
      "without a MAC yet, the new address is its own band")
b.feed(CFG, now)
gone = T.merge_by_mac(traces, b)
check(gone == "192.168.137.7" and set(traces) == {"192.168.137.99"},
      "its $CFG arrives: same MAC, so the old band goes", f"{gone}, {set(traces)}")
check(b.moved_from == "192.168.137.7", "and it remembers where it came from", str(b.moved_from))

# ── a malformed line must never take the viewer down ──────────────────────────────────────
junk = T.BoardTrace("192.168.137.60", now)
for bad in (b"$M4,broken\r\n", b"$M4," + b"," * 40 + b"\r\n", b"$M4,1,2,3,x,y,z*00\r\n",
            b"\r\n", b"rubbish", b"$CFG,mac=\r\n"):
    junk.feed(bad, now)          # must not raise
check(True, "malformed lines are skipped, never raised")

# ── the real window, offscreen: a band per board, curves fed ──────────────────────────────
from PyQt5 import QtCore, QtWidgets  # noqa: E402

app = QtWidgets.QApplication([])
V.HubClient.connect = lambda self, timeout=1.0: False      # no hub in a test
win = V.Viewer(("127.0.0.1", 15999), 15.0)
t0 = time.monotonic()
for ip, mac in (("192.168.137.1", "AA:AA:AA:AA:AA:01"), ("192.168.137.2", "BB:BB:BB:BB:BB:02")):
    tr = win.traces[ip] = T.BoardTrace(ip, t0)
    tr.feed(CFG.replace(b"10:51:DB:50:87:A4", mac.encode()), t0)
    for _ in range(T.DECIM * 5):
        tr.feed(frame("1.5e-05"), t0)
win.redraw()
check(len(win.bands) == 2, "one band per board", str(len(win.bands)))
check(all(len(b[1].getData()[0]) == 5 for b in win.bands.values()),
      "each curve got its 5 decimated points",
      str([len(b[1].getData()[0]) for b in win.bands.values()]))
xs = win.bands["192.168.137.1"][1].getData()[0]
check(all(x <= 0 for x in xs), "x is seconds AGO: never positive", str(xs[:3]))
# Reported by Alex: at SpO2 100 and at a 3-digit rate the digits wrapped and the rows fell
# out of line. The property to hold is that the panel's HEIGHT does not depend on the value.
band = win.bands["192.168.137.1"]
heights, shown = {}, {}
for spo2, hr3 in (("97.0", "61.0"), ("100.0", "155.0"), ("-1.00", "-1.00")):
    tr = win.traces["192.168.137.1"]
    tr.feed(frame("1.0e-05", spo2=spo2, spo2_sqi="0.99", hr3=hr3, hr3_sqi="0.99"), time.monotonic())
    win.redraw()
    heights[(spo2, hr3)] = round(band[2].item.boundingRect().height(), 1)
    shown[(spo2, hr3)] = band[2].item.toPlainText()
check(len(set(heights.values())) == 1,
      "the numbers panel is the same height at 2 digits, 3 digits and --", str(heights))
# Read inside the loop: the first version of this check looked at the panel AFTER the loop,
# by which point the invalid case had overwritten it, and asserted "100" against "--".
check("100" in shown[("100.0", "155.0")] and "155" in shown[("100.0", "155.0")],
      "and the three-digit values really are displayed",
      repr(shown[("100.0", "155.0")]))

titles = [b[0].titleLabel.text for b in win.bands.values()]
check(all("APPLIED" in t for t in titles), "the band titles carry the probe state", str(titles))
check(all("SpO2" in b[2].item.toHtml() for b in win.bands.values()),
      "every band got its numbers panel next to the plot")
# ── bands appear while running, and a dropped one must not free its row ──────────────────
# Found by reading the code for Alex's question: rows were numbered len(self.bands), so after
# a band was dropped the next board landed on a row that was still occupied and was drawn on
# top of it. Boards change IP here daily, so this was reachable.
rows_before = {id(b[0]): win.layout_widget.ci.items[b[0]][0][0] for b in win.bands.values()}
third = win.traces["192.168.137.3"] = T.BoardTrace("192.168.137.3", time.monotonic())
third.feed(CFG.replace(b"10:51:DB:50:87:A4", b"CC:CC:CC:CC:CC:03"), time.monotonic())
third.feed(frame("1.0e-05"), time.monotonic())
win.redraw()
check(len(win.bands) == 3, "a board that appears while running gets its band, no restart",
      str(len(win.bands)))

win.drop_band("192.168.137.2")                       # as a DHCP merge would
fourth = win.traces["192.168.137.4"] = T.BoardTrace("192.168.137.4", time.monotonic())
fourth.feed(CFG.replace(b"10:51:DB:50:87:A4", b"DD:DD:DD:DD:DD:04"), time.monotonic())
fourth.feed(frame("1.0e-05"), time.monotonic())
win.redraw()
used = [win.layout_widget.ci.items[b[0]][0][0] for b in win.bands.values()]
check(len(used) == len(set(used)),
      "after dropping one, a new board does not land on an occupied row", str(sorted(used)))
del win.traces["192.168.137.3"], win.traces["192.168.137.4"]
for ip in ("192.168.137.3", "192.168.137.4"):
    win.drop_band(ip)

# ── the statistics panel in the real window ───────────────────────────────────────────────
check(all("signal" in b[3].widget().toPlainText() for b in win.bands.values()),
      "every band got a statistics panel too")
check(all(b[3].widget().isReadOnly() for b in win.bands.values()),
      "and it is read-only, like everything else in this window")
# Alex: the rows that do not fit must be reachable, not dropped. The panel is a widget with a
# real scrollbar, so every row is always in the document whatever the band's height.
check(all(b[3].widget().toPlainText().count("RSQI") == 1 for b in win.bands.values()),
      "every row is in the panel, however short the band -- the scrollbar reaches them")
check(all(b[3].widget().verticalScrollBarPolicy() == QtCore.Qt.ScrollBarAsNeeded
          for b in win.bands.values()),
      "with a vertical scrollbar when there is more table than band")
# Alex: the bands stopped being equal once the tables appeared. They must not depend on what
# their panel contains -- that was a feedback loop (taller band -> one more row -> taller band).
heights = [round(b[0].geometry().height()) for b in win.bands.values()]
check(max(heights) - min(heights) <= 1, "and every band is the same height", str(heights))
# Reported by Alex: no rows in any of the three tables. The content was there -- the column
# was. Claiming a minimum width for the layout (panel + 4 columns + a floor for the waveform,
# 1272 px) put the statistics past the right edge of a 1200 px window, behind a horizontal
# scrollbar, which reads as an empty panel. Nothing may claim a width the window has to scroll.
check(win.centralWidget() is win.layout_widget,
      "the plots are the central widget: nothing to scroll, nothing hidden behind a bar")
check(win.layout_widget.minimumWidth() == 0 and win.layout_widget.minimumHeight() == 0,
      "the layout claims nothing: no scrollbar can hide a panel behind it",
      f"{win.layout_widget.minimumWidth()}x{win.layout_widget.minimumHeight()}")
# The panel columns are fixed width, so a window narrower than they are does not squeeze them
# -- it overflows, and what is past the edge is simply not drawn. The WINDOW carries the
# minimum instead, which makes that state unreachable rather than merely detectable.
check(win.minimumWidth() >= W.panel_width() + W.stats_width(),
      "the window cannot be made narrower than its own panels",
      f"min {win.minimumWidth()} px vs panels {W.panel_width() + W.stats_width()} px")
win.resize(400, 900)                     # refused down to the minimum
win.show()                               # a window that was never shown has no layout pass,
app.processEvents()                      # and then every geometry below is the pre-layout one
win.redraw()
right_edge = max(b[3].geometry().right() for b in win.bands.values())   # the proxy item
check(right_edge <= win.layout_widget.width() + 1,
      "every statistics panel ends inside the window, at any size",
      f"panel right {right_edge:.0f} px, window {win.layout_widget.width()} px")
check(all(b[0].geometry().width() > 100 for b in win.bands.values()),
      "and the waveform still has room to be a waveform",
      str([round(b[0].geometry().width()) for b in win.bands.values()]))
# Rows in struct AFE4490Data order, then AFE4490AnalogState (= $M4 field order; Alex 2026-10-20),
# with R_METHOD2_REG_CORR (field 36) right below R.
fields = [r[1] for r in T.STATS_ROWS]
check(fields == [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 36, 37, 13, 14, 15, 16, 17, 18, 19, 20, 23, 24, 27, 28, 31, 32],
      "rows follow struct AFE4490Data, then AFE4490AnalogState, fields 36 and 37 below R", str(fields))
heights = [round(b[0].geometry().height()) for b in win.bands.values()]
check(max(heights) - min(heights) <= 1,
      "still equal after a resize, with the panels unchanged", str(heights))

# ── the SECONDS ON SCREEN selector (2026-10-17) ───────────────────────────────────────────
check(win.window_combo.currentData() == 15 and [win.window_combo.itemData(i)
      for i in range(win.window_combo.count())] == list(V.WINDOW_CHOICES_S),
      "the selector starts at the window the viewer was opened with, among the presets",
      str(win.window_combo.currentData()))
win.window_combo.setCurrentIndex(list(V.WINDOW_CHOICES_S).index(60))
app.processEvents()
xr = [b[0].viewRange()[0] for b in win.bands.values()]
check(win.window_s == 60.0 and all(tr.window_s == 60.0 for tr in win.traces.values())
      and all(abs(r[0] + 60.0) < 1e-6 and abs(r[1]) < 1e-6 for r in xr),
      "choosing 60 s retrims every trace and rescales every band", str(xr))
win.window_combo.setCurrentIndex(list(V.WINDOW_CHOICES_S).index(15))
app.processEvents()

# ── reordering the bands (2026-12-02) ─────────────────────────────────────────────────────
def top_to_bottom(w):
    app.processEvents()
    return sorted(w.bands, key=lambda ip: w.bands[ip][0].geometry().y())

before = win.shown_order()
check(len(before) >= 2 and top_to_bottom(win) == before,
      "shown_order() is the order on screen, top to bottom", str(before))
win.move_band(before[0], -1)
check(win.shown_order() == before, "the top band does not move up")
win.move_band(before[-1], -1)
after = before[:-2] + [before[-1], before[-2]]
check(win.shown_order() == after and top_to_bottom(win) == after,
      "the down-most band moved up one place, on screen too", str(top_to_bottom(win)))
check(all(abs(b[0].geometry().y() - b[3].geometry().y()) <= 1
          and abs(b[0].geometry().y() - b[2].geometry().y()) <= 1
          and abs(b[0].geometry().y() - win.movers[ip].geometry().y()) <= 1 for ip, b in win.bands.items()),
      "the statistics, the numbers and the buttons moved with their waveform")
heights = [round(b[0].geometry().height()) for b in win.bands.values()]
check(max(heights) - min(heights) <= 1, "and the bands are still the same height", str(heights))
used = [win.layout_widget.ci.items[b[0]][0][0] for b in win.bands.values()]
check(len(used) == len(set(used)), "no two bands share a layout row after a move", str(used))
saved_order = QtCore.QSettings(V.SETTINGS_FILE, QtCore.QSettings.IniFormat).value("band_order", "", type=str)
check(saved_order == ";".join(V.Viewer._mac_key(win.traces[ip].mac) for ip in after),
      "the order is written to the .ini at the move, by MAC", saved_order)
reo = V.Viewer(("127.0.0.1", 15999), 15.0)
t1 = time.monotonic()
for n, ip in enumerate(before):                       # the boards appear in the OLD order
    tr = reo.traces["10.0.0.%d" % n] = T.BoardTrace("10.0.0.%d" % n, t1 + n)
    tr.feed(CFG.replace(b"10:51:DB:50:87:A4", win.traces[ip].mac.encode()), t1 + n)
    tr.feed(frame("1.0e-05"), t1 + n)
new = reo.traces["10.0.0.9"] = T.BoardTrace("10.0.0.9", t1 - 5)      # seen first, not in the file
new.feed(CFG.replace(b"10:51:DB:50:87:A4", b"EE:EE:EE:EE:EE:05"), t1)
new.feed(frame("1.0e-05"), t1)
reo.redraw()
check([reo.traces[ip].mac for ip in reo.shown_order()] == [win.traces[ip].mac for ip in after] + ["EE:EE:EE:EE:EE:05"],
      "the next run comes up in the saved order, and an unknown board goes below",
      str([reo.traces[ip].mac for ip in reo.shown_order()]))
reo.close()

# ── six boards on one screen (2026-12-02) ─────────────────────────────────────────────────
# Reported by Alex with six boards: the sixth band was almost out of sight. The numbers panel
# would not be shorter than its text at full size, so five rows took 188 px each and the last
# was left with its 60 px minimum, below the edge. The panel now shrinks to the band it has.
six = V.Viewer(("127.0.0.1", 15999), 15.0)
six.resize(1500, 900)
six.show()
t6 = time.monotonic()
for n in range(6):
    tr = six.traces["10.0.6.%d" % n] = T.BoardTrace("10.0.6.%d" % n, t6 + n)
    tr.feed(CFG.replace(b"10:51:DB:50:87:A4", ("AB:AB:AB:AB:AB:%02d" % n).encode()), t6)
    tr.feed(frame("1.0e-05", spo2="100.0", hr3="155.0"), t6)
for _ in range(3):
    six.redraw()
    app.processEvents()
heights = [round(b[0].geometry().height()) for b in six.bands.values()]
bottom = max(b[0].geometry().bottom() for b in six.bands.values())
check(max(heights) - min(heights) <= 1 and min(heights) > 60,
      "six bands are the same height, none squeezed to its minimum", str(heights))
check(bottom <= six.layout_widget.height() + 1, "and the sixth ends inside the window",
      f"{bottom:.0f} of {six.layout_widget.height()}")
check(six._numbers_scale_now < 1.0 and "44pt" not in six.bands["10.0.6.0"][2].item.toHtml(),
      "because the numbers panel shrank to fit its band", str(six._numbers_scale_now))
# ── PI on the right axis (2026-12-02) ─────────────────────────────────────────────────────
pi_tr = six.traces["10.0.6.0"]
for v in ("2.50", "2.40", "-1.00"):
    for _ in range(T.DECIM):
        pi_tr.feed(frame("1.0e-05", extra={T.PI_FIELD: v}), time.monotonic())
check(list(pi_tr.pi)[-3:-1] == [2.5, 2.4] and pi_tr.pi[-1] != pi_tr.pi[-1] and len(pi_tr.pi) == len(pi_tr.t),
      "the trace keeps PI beside the waveform, and an invalid PI is a gap, not a value", str(list(pi_tr.pi)[-3:]))
six.redraw()
app.processEvents()
pi_view, pi_curve = six.pi_parts["10.0.6.0"]
plot0 = six.bands["10.0.6.0"][0]
check(len(pi_curve.getData()[0]) == len(pi_tr.t) and plot0.getAxis("right").isVisible()
      and plot0.getAxis("right").linkedView() is pi_view,
      "PI is drawn against the right axis, which belongs to its own view")
check(abs(pi_view.viewRange()[0][0] - plot0.viewRange()[0][0]) < 1e-6
      and abs(pi_view.sceneBoundingRect().top() - plot0.getViewBox().sceneBoundingRect().top()) <= 1,
      "and that view shares the band's X range and sits exactly over the waveform")
# ── R on a second right axis (2026-12-03) ─────────────────────────────────────────────────
for v in ("0.6500", "0.6400", "0.0000"):
    for _ in range(T.DECIM):
        pi_tr.feed(frame("1.0e-05", extra={T.R_FIELD: v}), time.monotonic())
check(list(pi_tr.r)[-3:-1] == [0.65, 0.64] and pi_tr.r[-1] != pi_tr.r[-1] and len(pi_tr.r) == len(pi_tr.t),
      "the trace keeps R beside the waveform, and R = 0 (none yet) is a gap", str(list(pi_tr.r)[-3:]))
six.redraw()
app.processEvents()
for _ in range(3):
    six.redraw()
    app.processEvents()      # the new axis changes the plot's inner layout: let it settle
r_view, r_curve, r_axis = six.r_parts["10.0.6.0"][:3]
check(len(r_curve.getData()[0]) == len(pi_tr.t) and r_axis.linkedView() is r_view and r_axis.isVisible()
      and r_axis is not plot0.getAxis("right") and plot0.getAxis("right").linkedView() is pi_view,
      "R is drawn against a second right axis of its own; the PI keeps the first")
_gp, _gr, _gv = (i.mapRectToScene(i.rect()) for i in (plot0.getAxis("right"), r_axis, plot0.getViewBox()))
check(_gr.left() >= _gp.right() - 1 and _gp.left() >= _gv.right() - 1
      and abs(r_view.viewRange()[0][0] - plot0.viewRange()[0][0]) < 1e-6
      and all(abs(v.sceneBoundingRect().left() - _gv.left()) <= 1 and abs(v.sceneBoundingRect().top() - _gv.top()) <= 1
              for v in (r_view, pi_view)),
      "that axis is to the right of the PI's, and the R and PI views sit exactly over the waveform",
      f"{_gp} {_gr} {_gv} {r_view.sceneBoundingRect()} {pi_view.sceneBoundingRect()}")
r_view.setYRange(0.5, 0.9, padding=0)
check(six.manual_zoom("10.0.6.0").get("r") == (0.5, 0.9), "a manual R range is one of the saved zoom parts",
      str(six.manual_zoom("10.0.6.0")))
six.reset_zoom("10.0.6.0")
check("r" not in six.manual_zoom("10.0.6.0") and r_view.autoRangeEnabled()[1], "and the A button puts R back on automatic")
check(V.Viewer.decode_zoom("r=0.5:0.9;pi=1:3") == {"pi": (1.0, 3.0), "r": (0.5, 0.9)}, "the zoom text carries r")
# ── the WAVEFORM selector: PPG_DISP, or OT IR + OT RED on one axis (2026-12-03) ───────────
for _ in range(T.DECIM):
    pi_tr.feed(frame("1.0e-05", extra={T.OT_IR_FIELD: "8.0e-05", T.OT_RED_FIELD: "6.0e-05"}), time.monotonic())
short = T.BoardTrace("10.0.6.99", time.monotonic())
for _ in range(T.DECIM):
    short.feed(("$" + ",".join(["M3", "1", "0"] + ["1.0e-05"] * 20) + "*00\r\n").encode(), time.monotonic())
check(abs(pi_tr.ot_ir[-1] - 80.0) < 1e-6 and abs(pi_tr.ot_red[-1] - 60.0) < 1e-6
      and len(pi_tr.ot_ir) == len(pi_tr.ot_red) == len(pi_tr.t)
      and len(short.ot_ir) == len(short.t) == 1 and short.ot_ir[-1] != short.ot_ir[-1],
      "the trace keeps the two OT in ppm beside the waveform, and a frame without them is a gap",
      f"{list(pi_tr.ot_ir)[-1:]} {list(pi_tr.ot_red)[-1:]} {list(short.ot_ir)}")
red_curve = six.ot_curves["10.0.6.0"]
left0, box0, curve0 = plot0.getAxis("left"), plot0.getViewBox(), six.bands["10.0.6.0"][1]
six.redraw()
check(six.view == V.VIEW_PPG and six.view_combo.currentData() == V.VIEW_PPG and not red_curve.isVisible()
      and list(curve0.getData()[1]) == list(pi_tr.y),
      "a first run draws PPG_DISP, and the red OT curve is not shown")
six.set_view(V.VIEW_OT)
for _ in range(3):
    six.redraw()
    app.processEvents()
check(list(curve0.getData()[1]) == list(pi_tr.ot_ir) and list(red_curve.getData()[1]) == list(pi_tr.ot_red)
      and red_curve.isVisible() and red_curve.getViewBox() is box0 and left0.label.isVisible()
      and six.view_combo.currentData() == V.VIEW_OT,
      "the OT view draws OT IR and OT RED in the same view, against the one left axis")
_lo, _hi = box0.viewRange()[1]
check(box0.autoRangeEnabled()[1] and _lo <= 60.0 and _hi >= 80.0,
      "and the automatic scale holds both levels", f"{_lo} {_hi}")
plot0.setYRange(40, 90, padding=0)
six._zoom_touched("10.0.6.0")
six._flush_zoom()
check(six.manual_zoom("10.0.6.0") == {"ot": (40.0, 90.0)} and saved_zoom_text("ABABABABAB00") == "ot=40:90",
      "a manual range in the OT view is saved as ot, not as PPG_DISP's y",
      f"{six.manual_zoom('10.0.6.0')} {saved_zoom_text('ABABABABAB00')}")
six.set_view(V.VIEW_PPG)
app.processEvents()
check(box0.autoRangeEnabled()[1] and not red_curve.isVisible() and len(red_curve.getData()[0] or []) == 0
      and not left0.label.isVisible() and six.manual_zoom("10.0.6.0") == {"ot": (40.0, 90.0)},
      "back on PPG_DISP the axis is automatic again, the red curve is gone and the OT range is kept aside",
      str(six.manual_zoom("10.0.6.0")))
plot0.setYRange(-1e-5, 1e-5, padding=0)
six.reset_zoom("10.0.6.0")
check(box0.autoRangeEnabled()[1] and saved_zoom_text("ABABABABAB00") == "ot=40:90",
      "the A button resets what is on screen and leaves the other view's range", saved_zoom_text("ABABABABAB00"))
plot0.setYRange(-1e-5, 1e-5, padding=0)
six._zoom_touched("10.0.6.0")
six._flush_zoom()
six.set_view(V.VIEW_OT)
check(tuple(box0.viewRange()[1]) == (40.0, 90.0) and saved_zoom_text("ABABABABAB00") == "y=-1e-05:1e-05;ot=40:90",
      "and the OT view gets its own range back; the file holds one range per view", saved_zoom_text("ABABABABAB00"))
nxt = V.Viewer(("127.0.0.1", 15999), 15.0)
ntr = nxt.traces["10.0.8.0"] = T.BoardTrace("10.0.8.0", time.monotonic())
ntr.feed(CFG.replace(b"10:51:DB:50:87:A4", b"AB:AB:AB:AB:AB:00"), time.monotonic())
ntr.feed(frame("1.0e-05"), time.monotonic())
nxt.redraw()
nbox = nxt.bands["10.0.8.0"][0].getViewBox()
check(nxt.view == V.VIEW_OT and nxt.view_combo.currentData() == V.VIEW_OT and nxt.ot_curves["10.0.8.0"].isVisible()
      and tuple(nbox.viewRange()[1]) == (40.0, 90.0),
      "the next run comes up in the saved view with that board's OT range", f"{nxt.view} {nbox.viewRange()[1]}")
nxt.set_view(V.VIEW_PPG)
check(all(abs(a - b) < 1e-12 for a, b in zip(nbox.viewRange()[1], (-1e-5, 1e-5))) and not nbox.autoRangeEnabled()[1],
      "and switching it to PPG_DISP brings that view's saved range", str(nbox.viewRange()[1]))
nxt.close()
six.reset_zoom("10.0.6.0")              # still on the OT view: its range
six.set_view(V.VIEW_PPG)
six.reset_zoom("10.0.6.0")
check(six.manual_zoom("10.0.6.0") == {} and saved_zoom_text("ABABABABAB00") == "",
      "the A button in each view leaves the board with no saved zoom", saved_zoom_text("ABABABABAB00"))
check(V.Viewer.decode_zoom("ot=40:90;y=1:2;ot_red=1:2") == {"y": (1.0, 2.0), "ot": (40.0, 90.0)},
      "the zoom text carries ot, and a part it does not know is dropped")
# ── a manual zoom is remembered per board (2026-12-02) ────────────────────────────────────
def saved_zoom():
    s = QtCore.QSettings(V.SETTINGS_FILE, QtCore.QSettings.IniFormat)
    s.beginGroup("zoom")
    out = {k: s.value(k, "", type=str) for k in s.childKeys()}
    s.endGroup()
    return out

check(V.Viewer.decode_zoom(V.Viewer.encode_zoom({"pi": (0.5, 3.0), "x": (-12.5, -2.0)})) == {"x": (-12.5, -2.0), "pi": (0.5, 3.0)}
      and V.Viewer.decode_zoom("y=3:1;pi=a:b;x=1;q=1:2;y=nan:1") == {},
      "zoom ranges round-trip through the file's text, and a malformed one is dropped")
check(six.manual_zoom("10.0.6.1") == {} and saved_zoom() == {}, "a band nobody zoomed has no manual range and no entry")
z_plot, z_pi = six.bands["10.0.6.1"][0], six.pi_parts["10.0.6.1"][0]
z_plot.setYRange(-5e-5, 5e-5, padding=0)
z_pi.setYRange(1.0, 3.0, padding=0)
six._zoom_touched("10.0.6.1")
six._flush_zoom()
check(saved_zoom() == {"ABABABABAB01": "y=-5e-05:5e-05;pi=1:3"},
      "a manual Y on the waveform and on the PI is saved under the board's MAC, X left out", str(saved_zoom()))
z_plot.setXRange(-8.0, -2.0, padding=0)
six.close()
check(saved_zoom() == {"ABABABABAB01": "x=-8:-2;y=-5e-05:5e-05;pi=1:3"}, "closing saves a manual X too", str(saved_zoom()))
zoo = V.Viewer(("127.0.0.1", 15999), 15.0)
tz = time.monotonic()
for n in (1, 2):
    tr = zoo.traces["10.0.7.%d" % n] = T.BoardTrace("10.0.7.%d" % n, tz + n)     # other addresses, same MACs
    tr.feed(frame("1.0e-05"), tz)
zoo.redraw()
check(zoo.bands["10.0.7.1"][0].getViewBox().autoRangeEnabled()[1], "before its MAC is known a band is automatic")
for n in (1, 2):
    zoo.traces["10.0.7.%d" % n].feed(CFG.replace(b"10:51:DB:50:87:A4", ("AB:AB:AB:AB:AB:%02d" % n).encode()), tz)
zoo.redraw()
near = lambda got, want: all(abs(g - w) <= 1e-9 + 1e-6 * abs(w) for g, w in zip(got, want))
zv, zp = zoo.bands["10.0.7.1"][0].getViewBox(), zoo.pi_parts["10.0.7.1"][0]
check(near(zv.viewRange()[0], (-8, -2)) and near(zv.viewRange()[1], (-5e-5, 5e-5)) and near(zp.viewRange()[1], (1, 3))
      and not zv.autoRangeEnabled()[1] and not zp.autoRangeEnabled()[1],
      "the next run puts the three ranges back on that board, on whatever address it has",
      str((zv.viewRange(), zp.viewRange()[1])))
ov = zoo.bands["10.0.7.2"][0].getViewBox()
check(ov.autoRangeEnabled()[1] and zoo.pi_parts["10.0.7.2"][0].autoRangeEnabled()[1] and near(ov.viewRange()[0], (-15, 0)),
      "and leaves the other board automatic")
zoo.bands["10.0.7.1"][0].autoBtn.clicked.emit(zoo.bands["10.0.7.1"][0].autoBtn)
check(saved_zoom() == {} and zv.autoRangeEnabled()[1] and zp.autoRangeEnabled()[1] and near(zv.viewRange()[0], (-15, 0)),
      "the band's A button puts the three back on automatic and forgets them", str(saved_zoom()))
zv.setYRange(0, 1, padding=0)
zv.setXRange(-9, -1, padding=0)
zoo.set_window_s(30)
check(saved_zoom() == {"ABABABABAB01": "y=0:1"} and near(zv.viewRange()[0], (-30, 0)),
      "another SECONDS ON SCREEN resets X and keeps a manual Y", str(saved_zoom()))
zoo.close()
six.drop_band("10.0.6.0")
check("10.0.6.0" not in six.pi_parts and pi_view.scene() is None, "a dropped band takes its PI view with it")
check("10.0.6.0" not in six.r_parts and r_view.scene() is None, "and its R view")
six.close()

odd = V.Viewer(("127.0.0.1", 15999), 7.0)
check(odd.window_combo.currentData() == 7 and odd.window_combo.findData(7) >= 0,
      "a --window outside the presets is added to the list, not silently replaced",
      str(odd.window_combo.currentData()))
odd.close()
if os.path.exists(V.SETTINGS_FILE):
    os.remove(V.SETTINGS_FILE)   # odd.close() saved 7 s; the size checks below expect a first run

# ── a real click on a real panel (2026-10-20) ─────────────────────────────────────────────────
from PyQt5 import QtGui as _QtGui, QtTest as _QtTest  # noqa: E402
box_ip = sorted(win.bands)[0]
edit = win.bands[box_ip][3].widget()
edit.resize(edit.width(), 600)
app.processEvents()
def table_rect():
    """The statistics table's own rectangle in the document (not the document, whose width
    follows the viewport and the scrollbar)."""
    frames = edit.document().rootFrame().childFrames()
    return edit.document().documentLayout().frameBoundingRect(frames[0])
win._render_stats(win.bands[box_ip][3], win.traces[box_ip])   # same state as after a click
app.processEvents()
rect_before = table_rect()
# centre of the 'R' row's mean cell, found through the document layout like a mouse would
r_row = 1 + [r[0] for r in T.STATS_ROWS].index("R")
table = None
for _f in edit.document().rootFrame().childFrames():
    table = _f
cell_cur = table.cellAt(r_row, 1).firstCursorPosition()
pt = edit.cursorRect(cell_cur).center()
_QtTest.QTest.mouseClick(edit.viewport(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, pt)
app.processEvents()
check(win.traces[box_ip].highlighted == {("R", 1)}, "clicking the R mean cell boxes it",
      str(win.traces[box_ip].highlighted))
check(T.STATS_HILITE in edit.toHtml().lower() or T.STATS_HILITE.lower() in edit.toHtml().lower(),
      "and the box is on screen at once, not at the next second")
check(table_rect() == rect_before, "the table does not move when a box appears",
      f"{rect_before} -> {table_rect()}")
other = [ip for ip in win.traces if ip != box_ip][0]
check(not win.traces[other].highlighted, "the other board's table is untouched")
_QtTest.QTest.mouseClick(edit.viewport(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, pt)
app.processEvents()
check(not win.traces[box_ip].highlighted, "clicking it again removes the box")
# Saved per MAC at every click, like the lab (2026-10-20)
import configparser as _cp  # noqa: E402
def saved_boxes():
    c = _cp.ConfigParser(interpolation=None); c.read(V.SETTINGS_FILE, encoding="utf-8")
    # QSettings quotes a value that holds "=" or ";": strip the quotes, read it as QSettings would
    return ({k: v.strip('"') for k, v in c["stats_highlighted"].items()}
            if c.has_section("stats_highlighted") else {})
box_key = V.Viewer._mac_key(win.traces[box_ip].mac).lower()     # configparser lower-cases keys
check(box_key not in saved_boxes(), "an unboxed board leaves no key in the .ini", str(saved_boxes()))
_QtTest.QTest.mouseClick(edit.viewport(), QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, pt)
app.processEvents()
check(saved_boxes().get(box_key) == "R=1", "a box is written to the .ini at the click, by MAC",
      str(saved_boxes()))
check(V.Viewer.decode_boxes("R=1;PI %=3;signal=0;gone row=2;R=9;junk") == {("R", 1), ("PI %", 3), ("signal", 0)},
      "reading back drops unknown rows, out-of-range columns and junk")

# ── the settings file: a first run sizes itself, and the choice survives ──────────────────
check(win.height() > 400, "a first run takes its height from the screen, not a fixed 800 px",
      f"{win.width()}x{win.height()}")
win.resize(1400, 1234)
app.processEvents()
win.close()                      # closeEvent writes the geometry
check(os.path.exists(V.SETTINGS_FILE), "closing writes the settings file")

again = V.Viewer(("127.0.0.1", 15999), 15.0)
# the box saved above comes back on the next run, once the board's $CFG names its MAC
_t = time.monotonic()
back = again.traces["192.168.137.9"] = T.BoardTrace("192.168.137.9", _t)
again.redraw()
check(not back.highlighted, "no MAC yet: nothing to restore")
back.feed(CFG.replace(b"10:51:DB:50:87:A4", win.traces[box_ip].mac.encode()), _t)
again.redraw()
check(back.highlighted == {("R", 1)}
      and T.STATS_HILITE.lower() in again.bands["192.168.137.9"][3].widget().toHtml().lower(),
      "the next run restores the board's box as soon as its MAC is known", str(back.highlighted))
check(again.height() == 1234 and again.width() == 1400,
      "and the next run comes up the size it was left",
      f"{again.width()}x{again.height()}")
again.close()

check(V.AUX_PREFIXES.get(b"$VN1") == "videonest" and b"$M4," [:4] not in V.AUX_PREFIXES,
      "$VN1 is an auxiliary prefix, so a phone never gets a band of its own",
      str(V.AUX_PREFIXES))

print(f"\n{sum(ok)}/{len(ok)} checks passed — {'OK' if all(ok) else 'FAILURES'}")
# _exit skips Qt's teardown, which can hang on a window that never had an event loop — but it
# also skips flushing, and redirected to a file that swallowed the whole report the first time.
sys.stdout.flush()
sys.stderr.flush()
os._exit(0 if all(ok) else 1)
