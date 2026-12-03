"""One live PPG band per board — the window you open to see whether a probe has moved.

A read-only subscriber of the hub (spec §4.11), like tools/fleet_monitor.py and with the same
guarantee: it holds no control, so no $SET and no $MODE can leave it, by construction. Where the
fleet monitor shows numbers, this shows the waveform: one band per board, stacked, so a probe
that slips shows up as the shape going wrong at a glance — usually before any number moves.

    python tools/fleet_ppg_viewer.py [--hub IP[:PORT]] [--window 15] [--opengl]

The window size, the seconds on screen and the size of the statistics panel are remembered in
`tools/fleet_ppg_viewer.ini`. The seconds on screen can also be changed live from the SECONDS ON
SCREEN selector at the top of the window (2026-10-17).
(per machine, not versioned), so the first-run defaults — a size taken from the screen rather
than a fixed number of pixels that cannot know how many bands there will be — only ever matter
once.

Deliberately narrow. It does not capture, does not command a board, carries no algorithms and no
configuration; all of that lives elsewhere. If it dies, it is relaunched and nothing else notices
— which is the whole point of being a separate process hanging off the hub.

**It is also a controlled experiment.** pyqtgraph's paint code has killed pulsenest_lab.py 28
times (`faulthandler.log`, `project_signals2_crash_investigation_task`), and the one lead never
tested is `useOpenGL=True`, which the lab sets and pyqtgraph's own authors flag as a source of
segfaults. This viewer starts with **OpenGL off** and `--opengl` turns it on, with faulthandler
writing to its own file. Left running for hours it answers the question either way, and it can
crash as often as it likes without costing a capture.

What it draws, and why those choices:

- **`PPG_DISP`** (field `p[9]` of `$M*`): already band-passed and negated for display by the
  library, so the band shows a pulse the way a person expects to see one.
- **One Y axis per band, never shared.** Amplitudes differ by orders of magnitude between boards
  and probe sites; a shared axis would flatten every trace but the largest.
- **A common X axis in seconds-ago**, from the datagram's arrival time at this PC. Each board has
  its own clock and its own sample counter, so arrival time is the only thing comparable across
  boards — the same reasoning behind `host_t_us` in multi-board capture (§4.8 F3). A board that
  goes quiet stops advancing and leaves a growing gap at the right edge, which is itself the
  signal that something is wrong.
- **Decimated to ~50 Hz** (1 sample in 10). The pulse shape needs nothing faster, and it keeps
  the redraw cheap — which, given what this program is testing, is not a detail.
- **Identity by MAC, not IP**, as everywhere else: a board back on a new DHCP lease keeps its
  band instead of growing a second one.
- **Title and frame coloured by ProbeState** (green APPLIED, red anything else, and LOST after
  2 s of silence). The state often names the problem before the waveform shows it.
- **Two large numbers beside each band**, in the idiom of a bedside oximeter (Masimo, Nellcor,
  Philips): SpO2 in cyan, pulse rate in green, each as digits under a small unit line that
  also names the measurement (`% SpO2`, `bpm HR3`) — two lines, not three, because with a
  separate label as well the panel ran out of vertical room and pushed the rows out of line.
  A small red heart sits to the left of the rate, as on the machines this borrows from, and it
  follows the same colour code as the digits so that it never beats beside a `--`. Three
  conventions from those machines are worth copying exactly, because they are about not
  misleading the person reading across the room:
  * an invalid reading shows **`--`**, never the last good number and never a sentinel. The
    firmware sends `-1.00`; showing that would read as a measurement.
  * the digits **dim** when the measurement's own SQI is below 0.9 — the same threshold SIGNAL
    STATS uses in the lab — so a number you should not trust does not shout as loudly as one
    you can.
  * the number is large enough to read from where you stand, which is the whole point.
  The rate is labelled **HR3**, not "PR": this is a bench tool with three heart-rate algorithms
  running side by side, and hiding which one produced the number would be the wrong kind of
  faithfulness to the commercial idiom.
- **A statistics panel on the right of each band** — the same table SIGNAL STATS shows in the
  lab, down to its font and its colours: per signal, **mean, SD, min and max** over the last
  second, always the four. 26 signals of the frame are always there, in the order of struct
  AFE4490Data and then AFE4490AnalogState — the same order as SIGNAL STATS in the lab (raw codes,
  ambient-subtracted, PPG, SpO2, SpO2 SQI, R, r reg corr, SpO2 hold reason, PI, HR1-3 and their SQIs, RSQI, then
  V_TIA, I_PD, OT; 2026-10-20). The panel is as tall as its band and **scrolls** to the rows that
  do not fit — in a short band that means the raw codes show and SpO2/HR are a scroll away.
  **A click on any cell boxes it in yellow** (the gold of SIGNAL STATS's highlight in the lab);
  a second click removes the box (2026-10-20). Per board, header and label column included. The
  box is kept by row label on the board's trace, so it survives the 1 s rewrite of the table and a
  board coming back on a new address, and it is **saved per board MAC** in fleet_ppg_viewer.ini
  (group `stats_highlighted`, `<label>=<col>;…`) at every click, like the lab's SIGNAL STATS: a
  board's boxes come back on the next run as soon as its $CFG names its MAC. Every cell always carries a
  2 px border in its own background colour, in place of 2 px of padding, so a box changes colour
  only and the table does not move.
- **PI on the same band, against a Y axis of its own on the right** (2026-12-02, Alex): the PI the
  board publishes (field 13, %), in orange, over the same seconds. A pulse getting weaker shows
  as the orange line going down long before the waveform's shape says so. Its axis is the right
  one and is independent of the waveform's: the wheel or a drag on the plot zooms the waveform
  (and X, for both), the wheel or a drag on the right axis zooms the PI alone.
- **R on the same band too, against a second right axis** (2026-12-03, Alex): the R the board
  publishes (field 12), in green, on an axis of its own to the right of the PI's. PI and R do not
  share a scale (PI 0.2 to 10 %, R 0.4 to 1.2), so one axis for both would flatten one of them.
  The wheel or a drag on the green axis zooms R alone. No R yet (0) is a gap in the line.
- **The WAVEFORM selector: PPG_DISP, or OT IR + OT RED** (2026-12-03, Alex). PPG_DISP is the pulse
  with its level filtered out; what changes when a hand is raised, cooled or pressed is the level
  (how much light crosses the finger), and that was only visible afterwards, in the analysis. The
  second view draws the optical transmission of each LED as the board publishes it (fields 31 and
  32, in ppm), infrared and red **on the same left axis and the same scale** (Alex, the same day,
  after a first version with an axis each): the two levels and the two pulses can be compared by
  eye, in the same ppm. The cost is known and is why it is a selector and not a replacement. The
  pulse is a ripple of PI % on its level, and the axis has to hold both levels: on the six
  fingers of 2026-12-03 the red level was 0.5 to 1.1 of the infrared's, which leaves the pulse
  2 to 10 % of the band's height. And after a step of level the automatic scale opens to hold
  the step until it scrolls off. One choice for every band, in the toolbar, remembered in the
  file (`waveform`). PI and R are drawn in both.
- **A manual zoom is remembered** (2026-12-02, Alex): per board, by MAC, in fleet_ppg_viewer.ini
  (group `zoom`). Five ranges, each saved only while it is manual: the band's X, PPG_DISP's Y (`y`),
  the PI's Y, R's Y, and the OT view's Y (`ot`, in ppm). The waveform's axis holds PPG_DISP in
  one view and the two OT in the other, so it has one range per view and the view that is not on
  screen keeps its own. An axis left on automatic is not in the file and comes back automatic.
  The small `A` at the bottom left of a band puts the ranges on screen back on automatic and
  forgets them; the other view's stays. Choosing another SECONDS ON SCREEN resets every band's
  X, as it always did.
- **The bands can be reordered** (2026-12-02, Alex): two small buttons, up and down, at the right
  end of each band swap it with its neighbour, and the whole row moves — waveform, numbers and
  statistics. With one probe per finger the useful order is the hand's, not the order in which
  the boards happened to boot. The order is **saved by MAC** in fleet_ppg_viewer.ini (`band_order`)
  at every move; a board whose MAC is not in the saved order goes below those that are, in order
  of first appearance, as before.

  It is a read-only `QTextEdit` in a proxy item rather than a drawn label, for three reasons
  that were all learned the hard way. A widget brings a real scrollbar. It clips itself, so
  nothing can end up painted outside the window. And its content has no say in how tall the
  band is — when it did, the bands stopped being equal: the label asked for its document's
  height, the document was truncated to what fit the plot, and the plot's height came from the
  row, so a band one pixel taller fitted one more row, asked for more height, and fitted
  another. Every band row now carries the same stretch factor, and the loop cannot come back.

  The font is SIGNAL STATS's (`monospace` as the lab asks for it) at this panel's own smaller
  size. Note what that means here: Qt resolves that family to a **proportional** face, which is
  invisible in the lab because a `QTableWidget` aligns by cells — so this panel aligns by table
  columns too, never by padding spaces.

  **The averaging window is one second and does NOT follow the redraw.** The window redraws ten
  times a second; a statistic over 100 ms is mostly noise, and SIGNAL STATS averages over its
  own interval (1 s by default). Keeping the two cadences separate is deliberate — how often a
  number is *judged* is not the same question as how often it is *shown*. (The big numbers'
  SQI dimming still reads a single sample; aligning that is an open decision, 2026-09-19.)
"""
import argparse
import faulthandler
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pulsenest.net import UDP_DATA_PORT, banner, script_name  # noqa: E402
from pulsenest.net import AUX_PREFIXES           # noqa: E402  (one rule, one place)
from pulsenest.hub_client import HubClient                    # noqa: E402
import pyqtgraph as pg                                        # noqa: E402
from PyQt5 import QtCore, QtGui, QtWidgets                    # noqa: E402

_fault_log = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "fleet_ppg_viewer_faulthandler.log"), "a")
faulthandler.enable(file=_fault_log, all_threads=True)

from pulsenest.fleet_trace import BoardTrace, MIN_PLOT_W, STATS_ROWS, WINDOW_S, merge_by_mac  # noqa: E402
from pulsenest.fleet_widgets import (make_stats_widget, panel_width, stats_cell_at,  # noqa: E402
                                     stats_columns, stats_width)

REDRAW_MS    = 100
PI_COLOUR    = "#FFA030"     # the PI curve and its axis, on the right
R_COLOUR     = "#5FD38D"     # the R curve and its axis, to the right of the PI's
PPG_COLOUR   = "#44AAFF"     # PPG_DISP, the waveform of the default view
OT_IR_COLOUR = "#C9A0FF"     # OT view: the infrared LED's OT
OT_RED_COLOUR = "#FF6060"    # OT view: the red LED's OT, on the same axis and scale as the infrared's
# What the WAVEFORM selector offers (2026-12-03): the band-passed pulse, or the two OT as they are.
VIEW_PPG, VIEW_OT = "ppg", "ot"
VIEWS = ((VIEW_PPG, "PPG_DISP"), (VIEW_OT, "OT IR + OT RED"))
DRAIN_MS     = 20
# What the SECONDS ON SCREEN selector offers. 5 s shows the shape of each beat; 30-120 s a breath
# hold from start to recovery; 300 s the whole of one. At 50 Hz on screen (fleet_trace.DECIM) 300 s
# is 15 000 points per board, which pyqtgraph redraws at 10 Hz without effort.
WINDOW_CHOICES_S = (5, 10, 15, 30, 60, 120, 300, 600)
MOVE_COL_W = 26          # the column of the up / down buttons
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "fleet_ppg_viewer.ini")


class _StatsClick(QtCore.QObject):
    """Left click on a statistics cell -> Viewer.toggle_stats_cell(ip, row, col). An event filter
    on the panel's viewport: the panel stays read-only (NoTextInteraction), nothing is selected."""

    def __init__(self, viewer, ip, edit):
        super().__init__(edit)
        self.viewer, self.ip, self.edit = viewer, ip, edit

    def eventFilter(self, obj, event):
        if (event.type() == QtCore.QEvent.MouseButtonPress
                and event.button() == QtCore.Qt.LeftButton):
            cell = stats_cell_at(self.edit, event.pos())
            if cell is not None:
                self.viewer.toggle_stats_cell(self.ip, *cell)
                return True
        return False


class Viewer(QtWidgets.QMainWindow):
    """The window: one band per board — waveform, bedside numbers, statistics — with a drain
    timer and a redraw timer. Nothing else: no capture, no control."""

    def __init__(self, hub, window_s):
        super().__init__()
        self.setWindowTitle(f"{script_name(__file__)} — live PPG per board "
                            f"(hub {hub[0]}:{hub[1]}, read-only)")
        self._restore_geometry()
        self.window_s = window_s
        # What every band draws: PPG_DISP, or the two OT (2026-12-03). Remembered in the .ini.
        self.view = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat).value("waveform", VIEW_PPG, type=str)
        if self.view not in dict(VIEWS):
            self.view = VIEW_PPG
        self.ot_curves = {}      # ip -> the red LED's OT curve, in the plot beside the waveform's (OT view)
        # ip -> the manual Y range of the waveform's axis in the view that is NOT on screen (None:
        # automatic). The axis is one; what it holds depends on the view, so each view has its range.
        self._other_y = {}
        self.traces = {}
        self.aux = set()       # IPs classified as auxiliary sources (AUX_PREFIXES): no band
        self.bands = {}          # ip -> (PlotItem, PlotDataItem, LabelItem, LabelItem)
        self.band_rows = {}      # ip -> its layout row, kept apart so drop_band() stays simple
        self.movers = {}         # ip -> the proxy holding its up / down buttons
        self.pi_parts = {}       # ip -> (ViewBox, PlotCurveItem) of the PI overlay
        self.r_parts = {}        # ip -> (ViewBox, PlotCurveItem, AxisItem, follow) of the R overlay
        # The order of the bands, top to bottom, as MAC keys (2026-12-02). Saved at every move.
        self._order = self._load_order()
        self._next_row = 0       # monotonic: see band_for()
        self._panel_w = panel_width()
        self._stats_w = stats_width()
        self._stats_cols = stats_columns()
        self._numbers_room, self._numbers_scale_now = None, 1.0   # see _numbers_scale()
        # Boxed statistics cells, saved per board MAC like the lab saves SIGNAL STATS's (2026-10-20).
        # A band appears on a board's first datagram but its MAC only with its $CFG, so the saved
        # boxes are applied when the MAC becomes known (_apply_saved_boxes), once per MAC.
        self._saved_boxes = self._load_boxes()
        self._boxes_applied = set()
        # Manual zoom ranges, saved per board MAC (2026-12-02). Applied like the boxes, when the
        # MAC becomes known; _zoom_applied names the MAC each band already got its ranges for.
        self._saved_zoom = self._load_zoom()
        self._zoom_applied = {}
        self._zoom_dirty = set()
        self._zoom_timer = QtCore.QTimer(self)
        self._zoom_timer.setSingleShot(True)
        self._zoom_timer.setInterval(500)
        self._zoom_timer.timeout.connect(self._flush_zoom)
        self.client = HubClient(script_name(__file__), hub=hub, control=False, log=print)
        self.client.connect()

        self.layout_widget = pg.GraphicsLayoutWidget()
        self.setCentralWidget(self.layout_widget)
        self._build_toolbar()
        # The WINDOW refuses to be narrower than its two panels plus a usable waveform. This is
        # the lesson from the three empty tables: the panel columns are fixed width, so when the
        # window is narrower than they are, the grid overflows to the right and what does not
        # fit is simply not drawn — no scrollbar, no clue, just an empty panel. Putting the
        # minimum on the window makes that state unreachable instead of detectable. (It is NOT
        # on the layout widget: that was the first attempt, and a QScrollArea around it only
        # moved the table behind a horizontal bar, which is the same invisibility with a handle.)
        self.setMinimumWidth(self._panel_w + self._stats_w + MOVE_COL_W + MIN_PLOT_W + 24)   # + margins
        self._empty = self.layout_widget.addLabel("waiting for a board…", color="#888888",
                                                  size="14pt")

        self.drain_timer = QtCore.QTimer(self)
        self.drain_timer.timeout.connect(self.drain)
        self.drain_timer.start(DRAIN_MS)
        self.redraw_timer = QtCore.QTimer(self)
        self.redraw_timer.timeout.connect(self.redraw)
        self.redraw_timer.start(REDRAW_MS)

    # ── the seconds-on-screen selector (2026-10-17) ───────────────────────────────────────
    def _build_toolbar(self):
        bar = self.addToolBar("view")
        bar.setMovable(False)
        bar.addWidget(QtWidgets.QLabel(" SECONDS ON SCREEN "))
        self.window_combo = QtWidgets.QComboBox()
        choices = sorted(set(WINDOW_CHOICES_S) | {int(round(self.window_s))})
        for v in choices:
            self.window_combo.addItem(f"{v} s", v)
        self.window_combo.setCurrentIndex(choices.index(int(round(self.window_s))))
        self.window_combo.setToolTip(
            "How many seconds of signal each band shows, for every board at once.\n"
            "Shorter shows the shape of each beat; longer, a whole breath hold.\n"
            "Going longer does not bring back what already scrolled off: the band fills\n"
            "in from the right. Remembered in fleet_ppg_viewer.ini.\n\n"
            "Source: Viewer.window_s -> BoardTrace.window_s (trim) and each plot's X range.")
        self.window_combo.currentIndexChanged.connect(
            lambda i: self.set_window_s(self.window_combo.itemData(i)))
        bar.addWidget(self.window_combo)
        bar.addWidget(QtWidgets.QLabel("   WAVEFORM "))
        self.view_combo = QtWidgets.QComboBox()
        for key, text in VIEWS:
            self.view_combo.addItem(text, key)
        self.view_combo.setCurrentIndex(self.view_combo.findData(self.view))
        self.view_combo.setToolTip(
            "What each band draws, for every board at once.\n"
            "PPG_DISP: the infrared pulse, band-passed and inverted by the library. The shape of the pulse.\n"
            "OT IR + OT RED: the optical transmission of each LED as it is, in ppm: pulse and level\n"
            "together, both on one axis and one scale. The level is how much light crosses the finger.\n"
            "PI and R are drawn in both. Each view keeps its own zoom. Remembered in fleet_ppg_viewer.ini.\n\n"
            "Source: Viewer.view -> $M4 field 9 (PPG_DISP), or fields 31 and 32 (OT_LED1 infrared, OT_LED2 red).")
        self.view_combo.currentIndexChanged.connect(lambda i: self.set_view(self.view_combo.itemData(i)))
        bar.addWidget(self.view_combo)

    def set_view(self, view):
        """Change what every band draws. The waveform's axis keeps one manual range per view: the
        one on screen is put aside and the other view's comes back (none: automatic)."""
        if view == self.view or view not in dict(VIEWS):
            return
        self.view = view
        self.view_combo.setCurrentIndex(self.view_combo.findData(view))
        for ip, (plot, *_) in self.bands.items():
            box = plot.getViewBox()
            aside = None if box.autoRangeEnabled()[1] else tuple(box.viewRange()[1])
            back, self._other_y[ip] = self._other_y.get(ip), aside
            if back:
                plot.setYRange(*back, padding=0)
            else:
                plot.enableAutoRange(axis="y", enable=True)
            self._dress_band(ip)
        QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat).setValue("waveform", view)
        self.redraw()

    def _dress_band(self, ip):
        """One band dressed for the view in force: the red curve, the left axis's label, the colours."""
        plot, curve = self.bands[ip][:2]
        red = self.ot_curves[ip]
        left = plot.getAxis("left")
        ot = self.view == VIEW_OT
        red.setVisible(ot)
        if not ot:
            red.setData([], [])             # nothing of it left for the automatic scale to hold
        left.enableAutoSIPrefix(not ot)
        if ot:
            # The label is the legend: each name in its curve's colour.
            left.setLabel(f"<span style='color:{OT_IR_COLOUR};'>OT IR</span> "
                          f"<span style='color:{OT_RED_COLOUR};'>OT RED</span> ppm")
        else:
            left.showLabel(False)
        curve.setPen(pg.mkPen(OT_IR_COLOUR if ot else PPG_COLOUR, width=1))

    def set_window_s(self, seconds):
        """Change the seconds on screen live: every trace trims to it, every band rescales."""
        self.window_s = float(seconds)
        for tr in self.traces.values():
            tr.window_s = self.window_s
        for ip, (plot, *_) in self.bands.items():
            plot.setXRange(-self.window_s, 0, padding=0)
            self._save_zoom(ip)             # a manual X is gone with it

    # ── the statistics panel ──────────────────────────────────────────────────────────────
    # ── settings ──────────────────────────────────────────────────────────────────────────
    def _restore_geometry(self):
        """The saved window, or on a first run a size taken from the screen.

        It used to be a flat 1100x800, which cut the last band off as soon as there were three
        boards — a fixed pixel height cannot know how many bands there will be, nor how tall
        the display is. 88 % of the available height is a starting point; after that the file
        remembers whatever the user chose, which is the only size that is actually right.
        """
        saved = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat).value("geometry")
        if saved is not None and self.restoreGeometry(saved):
            return
        screen = QtWidgets.QApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else None
        if area is None:
            self.resize(1100, 800)
            return
        self.resize(min(1200, int(area.width() * 0.6)), int(area.height() * 0.88))
        self.move(area.left() + 40, area.top() + 20)

    def _save_settings(self):
        s = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
        s.setValue("geometry", self.saveGeometry())
        s.setValue("window_s", self.window_s)
        for ip in list(self.bands):         # a range typed in the context menu emits no signal
            self._save_zoom(ip)

    # ── network ───────────────────────────────────────────────────────────────────────────
    def drain(self):
        """Single-threaded on purpose: no locks, no cross-thread Qt calls. All this does per
        datagram is decimate and append, so it cannot starve the GUI; at ~300 datagrams/s across
        three boards a 20 ms tick sees six of them."""
        now = time.monotonic()
        for _ in range(256):
            item = self.client.recv(0.0)
            if item is None:
                break
            ip, data = item
            if ip in self.aux or (ip not in self.traces and data[:4] in AUX_PREFIXES):
                # $VN1: a phone, not a board. No band for it (the hub's D1, one floor up).
                self.aux.add(ip)
                continue
            tr = self.traces.get(ip)
            if tr is None:
                tr = self.traces[ip] = BoardTrace(ip, now, self.window_s)
            tr.feed(data, now)
            gone = merge_by_mac(self.traces, tr)
            if gone is not None:
                self.drop_band(gone)

    # ── drawing ───────────────────────────────────────────────────────────────────────────
    def drop_band(self, ip):
        band = self.bands.pop(ip, None)
        self.band_rows.pop(ip, None)
        mover = self.movers.pop(ip, None)
        pi_parts = self.pi_parts.pop(ip, None)
        self._zoom_applied.pop(ip, None)
        self._zoom_dirty.discard(ip)
        self._other_y.pop(ip, None)
        self.ot_curves.pop(ip, None)        # the curve itself is in the plot
        if pi_parts is not None:
            self.layout_widget.scene().removeItem(pi_parts[0])
        r_parts = self.r_parts.pop(ip, None)
        if r_parts is not None:
            self.layout_widget.scene().removeItem(r_parts[0])
        if band is not None:
            for item in band[:1] + band[2:] + (mover,):   # the curve is in the plot
                if item is not None:
                    self.layout_widget.removeItem(item)

    def band_for(self, ip):
        if ip in self.bands:
            return self.bands[ip]
        if self._empty is not None:
            self.layout_widget.removeItem(self._empty)
            self._empty = None
        # A counter, not len(self.bands). Dropping a band (a board back on a new DHCP lease,
        # which happens daily here) leaves its row in the layout while shrinking the dict, so
        # len() then names a row that is still occupied and pyqtgraph would place the next
        # board's plot ON TOP of an existing one — GraphicsLayout.removeItem() clears its own
        # rows[r][c] bookkeeping but the grid row stays. An emptied row collapses to no height,
        # so never reusing one costs nothing visually.
        row = self._next_row
        self._next_row += 1
        plot = self.layout_widget.addPlot(row=row, col=0)
        # Explicit minima on every item in the row, so the grid's own minimum is something this
        # window is known to satisfy. Left to their size hints, a PlotItem asks for room enough
        # for its axes and title (350 px and up, and it grows with the title text) and the
        # statistics label for its whole 25-line document — and a QGraphicsGridLayout that
        # cannot meet its minimum does not shrink, it overflows past the edge of the view.
        plot.setMinimumWidth(MIN_PLOT_W)
        plot.setMinimumHeight(60)
        # No preferred height of its own either (2026-12-02): a PlotItem prefers about 190 px, the
        # layout grants preferred heights in order, and with six boards the first five took theirs
        # and the sixth was left with the 60 px minimum, below the edge. At zero the rows share the
        # window by their equal stretch, however many there are.
        plot.setPreferredHeight(0)
        plot.showGrid(x=True, y=True, alpha=0.2)
        plot.setXRange(-self.window_s, 0, padding=0)
        plot.setLabel("bottom", "seconds ago")
        # The red LED's OT, for the OT view (2026-12-03): in the plot itself, so it shares the
        # infrared's axis and scale. Made first, so the infrared is drawn over it.
        ot_red_curve = plot.plot(pen=pg.mkPen(OT_RED_COLOUR, width=1), connect="finite")
        curve = plot.plot(pen=pg.mkPen(PPG_COLOUR, width=1), connect="finite")
        # PI over the same seconds, against the right axis (2026-12-02). A second ViewBox, as in
        # pyqtgraph's MultiplePlotAxes example: X linked to the plot, Y its own. It sits BELOW the
        # layout (z -10) so the plot area's wheel and drag still go to the waveform's view; the
        # right axis is linked to this one, so a wheel or drag on that axis zooms the PI alone.
        pi_view = pg.ViewBox()
        pi_view.setZValue(-10)
        plot.showAxis("right")
        right = plot.getAxis("right")
        right.linkToView(pi_view)
        right.setLabel("PI %", color=PI_COLOUR)
        right.setPen(PI_COLOUR)
        right.setTextPen(PI_COLOUR)
        self.layout_widget.scene().addItem(pi_view)
        pi_view.setXLink(plot)
        pi_curve = pg.PlotCurveItem(pen=pg.mkPen(PI_COLOUR, width=1), connect="finite")
        pi_view.addItem(pi_curve)
        pi_view.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
        main_view = plot.getViewBox()

        # R the same way, on a second right axis (2026-12-03): the PlotItem has one right axis only,
        # so this one is an AxisItem of its own in the next column of the plot's inner grid (row 2 is
        # the row of the view box). PI and R do not share a scale, hence not one axis for both.
        r_view = pg.ViewBox()
        r_view.setZValue(-10)
        r_axis = pg.AxisItem("right")
        plot.layout.addItem(r_axis, 2, 3)
        r_axis.linkToView(r_view)
        r_axis.setLabel("R", color=R_COLOUR)
        r_axis.setPen(R_COLOUR)
        r_axis.setTextPen(R_COLOUR)
        self.layout_widget.scene().addItem(r_view)
        r_view.setXLink(plot)
        r_curve = pg.PlotCurveItem(pen=pg.mkPen(R_COLOUR, width=1), connect="finite")
        r_view.addItem(r_curve)
        r_view.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)

        def follow(_=None, views=(pi_view, r_view), main_view=main_view):
            for v in views:
                v.setGeometry(main_view.sceneBoundingRect())
                v.linkedViewChanged(main_view, v.XAxis)

        main_view.sigResized.connect(follow)
        follow()
        self.pi_parts[ip] = (pi_view, pi_curve)
        self.r_parts[ip] = (r_view, r_curve, r_axis, follow)
        self.ot_curves[ip] = ot_red_curve
        # A manual zoom is saved half a second after the last wheel step or drag (2026-12-02).
        for view in (main_view, pi_view, r_view):
            view.sigRangeChangedManually.connect(lambda *_, ip=ip: self._zoom_touched(ip))
        plot.autoBtn.clicked.connect(lambda *_, ip=ip: self.reset_zoom(ip))
        plot.autoBtn.setToolTip("Back to automatic: every Y axis on screen and the seconds on screen.\n"
                                "The saved zoom of this board is forgotten, except the range of the\n"
                                "WAVEFORM view that is not on screen.\n\n"
                                "Source: Viewer.reset_zoom() -> group zoom of fleet_ppg_viewer.ini.")
        numbers = self.layout_widget.addLabel("", row=row, col=1, justify="right")
        numbers.item.setTextWidth(self._panel_w)
        numbers.setMaximumWidth(self._panel_w)
        numbers.setMinimumWidth(0)
        numbers.setMinimumHeight(0)
        numbers.setPreferredHeight(0)
        stats = QtWidgets.QGraphicsProxyWidget()
        edit = make_stats_widget(self._stats_w)
        # Click a cell: a yellow box on it, click again: gone (2026-10-20, Alex). Per board.
        edit.viewport().installEventFilter(_StatsClick(self, ip, edit))
        edit.viewport().setCursor(QtCore.Qt.PointingHandCursor)
        edit.setToolTip("Click a cell to box it in yellow; click again to remove the box.")
        stats.setWidget(edit)
        stats.setMinimumSize(0, 0)
        # The band's height is the plot's business, not the panel's. Both of these are needed
        # and were measured: with the proxy's PREFERRED height left at the QTextEdit's own size
        # hint (which follows the document, 25 rows of it), three bands came out 497/497/445 --
        # the layout satisfies preferred heights in order and the last row takes the remainder.
        # At zero, every row has the same preferred height (the plot's) and the same stretch,
        # so they are equal: 480/480/480.
        stats.setPreferredHeight(0)
        stats.setMaximumWidth(self._stats_w)
        self.layout_widget.ci.addItem(stats, row=row, col=2)
        # Every band row stretches the same, so no band can grow because of what its panel
        # happens to contain. That loop is what made the bands different heights.
        self.layout_widget.ci.layout.setRowStretchFactor(row, 1)
        # Fixed columns, so the waveform's right edge does not move when a number gains a digit
        # and the statistics stay aligned down the window, band under band.
        self.layout_widget.ci.layout.setColumnFixedWidth(1, self._panel_w)
        self.layout_widget.ci.layout.setColumnFixedWidth(2, self._stats_w)
        self.layout_widget.ci.layout.setColumnStretchFactor(0, 1)
        mover = self._make_mover(ip)
        self.layout_widget.ci.addItem(mover, row=row, col=3)
        self.layout_widget.ci.layout.setColumnFixedWidth(3, MOVE_COL_W)
        self.bands[ip] = (plot, curve, numbers, stats)
        self.band_rows[ip] = row
        self.movers[ip] = mover
        self._dress_band(ip)
        return self.bands[ip]

    # ── the order of the bands (2026-12-02) ───────────────────────────────────────────────
    def _make_mover(self, ip):
        """The up / down buttons of one band, in a proxy like the statistics panel."""
        box = QtWidgets.QWidget()
        box.setObjectName("mover")
        # Explicit colours: the scene is black, and a button left to the platform style (or to a
        # blanket transparent background) is a black square on black -- seen on the first try.
        box.setStyleSheet("QWidget#mover { background: transparent; }"
                          "QToolButton { background: #3a3a3a; color: #e0e0e0; border: 1px solid #777777;"
                          " border-radius: 3px; font-size: 9pt; }"
                          "QToolButton:hover { background: #555555; }"
                          "QToolButton:pressed { background: #777777; }")
        col = QtWidgets.QVBoxLayout(box)
        col.setContentsMargins(1, 0, 1, 0)
        col.setSpacing(2)
        col.addStretch(1)
        for text, step, tip in (("\u25B2", -1, "Move this band up."), ("\u25BC", +1, "Move this band down.")):
            b = QtWidgets.QToolButton()
            b.setText(text)
            b.setFixedSize(MOVE_COL_W - 4, 22)
            b.setToolTip(tip + "\nThe whole row moves: waveform, numbers and statistics.\n"
                         "The order is remembered per board (by MAC) in fleet_ppg_viewer.ini.\n\n"
                         "Source: Viewer.move_band() -> group band_order.")
            b.clicked.connect(lambda _=False, ip=ip, step=step: self.move_band(ip, step))
            col.addWidget(b)
        col.addStretch(1)
        proxy = QtWidgets.QGraphicsProxyWidget()
        proxy.setWidget(box)
        proxy.setMinimumSize(0, 0)
        proxy.setPreferredHeight(0)          # as the statistics panel: no say in the band's height
        proxy.setMaximumWidth(MOVE_COL_W)
        return proxy

    def shown_order(self):
        """The IPs of the bands, top to bottom, as they are laid out now."""
        return sorted(self.band_rows, key=self.band_rows.get)

    def _wanted_order(self):
        """The IPs top to bottom as they should be: the saved order first (boards whose MAC is in
        it), then the rest in order of first appearance."""
        def key(ip):
            tr = self.traces[ip]
            k = self._mac_key(tr.mac) if tr.mac else None
            return (self._order.index(k), 0.0) if k in self._order else (len(self._order), tr.first_seen)
        return sorted((ip for ip in self.band_rows if ip in self.traces), key=key)

    def _apply_order(self):
        """Lay the bands out in the wanted order. The same layout rows are reused, handed out in
        the new order, so no row is ever occupied twice (see band_for())."""
        wanted = self._wanted_order()
        if wanted == self.shown_order() or len(wanted) != len(self.band_rows):
            return
        rows = sorted(self.band_rows.values())
        ci = self.layout_widget.ci
        items = {ip: (self.bands[ip][0], self.bands[ip][2], self.bands[ip][3], self.movers[ip]) for ip in wanted}
        for group in items.values():
            for item in group:
                ci.removeItem(item)
        for ip, row in zip(wanted, rows):
            for col, item in enumerate(items[ip]):
                ci.addItem(item, row=row, col=col)
            self.band_rows[ip] = row

    def move_band(self, ip, step):
        """Swap a band with its neighbour above (step -1) or below (+1) and save the new order.
        Both boards must have named their MAC: the order is kept by MAC, and a board's $CFG
        arrives within a second or two of its first datagram."""
        order = self.shown_order()
        if ip not in order:
            return
        i = order.index(ip)
        j = i + step
        if not 0 <= j < len(order):
            return
        if not (self.traces[order[i]].mac and self.traces[order[j]].mac):
            return
        order[i], order[j] = order[j], order[i]
        shown = [self._mac_key(self.traces[x].mac) for x in order if self.traces[x].mac]
        # Boards that are off today keep their place in the file, after the ones on screen.
        self._order = shown + [k for k in self._order if k not in shown]
        s = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
        s.setValue("band_order", ";".join(self._order))
        self._apply_order()

    @staticmethod
    def _load_order():
        text = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat).value("band_order", "", type=str)
        return [k for k in text.split(";") if k]

    def _numbers_scale(self, tr, now, item):
        """How much the numbers panel must shrink to fit a band (1.0 = bedside size). At full
        size the two readings need about 190 px; a LabelItem will not be shorter than its text,
        so with six boards the layout overflowed and the last band was left below the edge
        (Alex, 2026-12-02). The panel's fonts follow the height a band really has instead.

        Measured, not computed: the height of the text does not scale exactly with the font
        (line spacing, the heart's table), so the scale is lowered until the panel, laid out
        with the label's own font and width, fits. Cached per band height."""
        lay = self.layout_widget.ci.layout
        n = max(1, len(self.traces))
        left, top, right, bottom = lay.getContentsMargins()
        room = int((self.layout_widget.height() - top - bottom - lay.verticalSpacing() * (n - 1)) / n)
        if room == self._numbers_room:
            return self._numbers_scale_now
        doc = QtGui.QTextDocument()
        doc.setDefaultFont(item.font())
        doc.setDocumentMargin(item.document().documentMargin())
        scale = 1.0
        while scale > 0.3:
            doc.setHtml(tr.numbers_html(now, scale))
            doc.setTextWidth(self._panel_w)
            if doc.size().height() <= room:
                break
            scale -= 0.04
        self._numbers_room, self._numbers_scale_now = room, scale
        return scale

    def redraw(self):
        now = time.monotonic()
        scale = None
        for ip, tr in sorted(self.traces.items(), key=lambda kv: kv[1].first_seen):
            tr.trim(now)
            fresh = tr.maybe_snapshot(now)
            plot, curve, numbers, stats = self.band_for(ip)
            fresh = self._apply_saved_boxes(tr) or fresh
            self._apply_saved_zoom(ip, tr)
            plot.setTitle(tr.title(now), color=tr.state_colour(now), size="11pt")
            ago = [t - now for t in tr.t]
            if self.view == VIEW_OT:
                curve.setData(ago, list(tr.ot_ir))
                self.ot_curves[ip].setData(ago, list(tr.ot_red))
            else:
                curve.setData(ago, list(tr.y))
            # The waveform's view can MOVE without changing size (an axis next to it gets wider),
            # and sigResized does not say so: put the overlays over it at every redraw.
            self.r_parts[ip][3]()
            self.pi_parts[ip][1].setData(ago, list(tr.pi))
            self.r_parts[ip][1].setData(ago, list(tr.r))
            if scale is None:
                scale = self._numbers_scale(tr, now, numbers.item)
            numbers.item.setHtml(tr.numbers_html(now, scale))
            # LabelItem raises its own minimum to its text on every resize; put it back, so the
            # text (already scaled to fit) never decides the height of a band.
            numbers.setMinimumHeight(0)
            # Only when the second closed. Rewriting the document ten times a second would cost
            # ten times the work for the same table, and it would fight the user's scrollbar.
            if fresh or stats.widget().document().isEmpty():
                self._render_stats(stats, tr)
        self._apply_order()             # a MAC just learned, or a board back on a new address

    def _render_stats(self, stats, tr):
        bar = stats.widget().verticalScrollBar()
        where = bar.value()
        stats.widget().setHtml(tr.stats_html(*self._stats_cols))
        bar.setValue(where)             # keep the reader where they scrolled to

    def toggle_stats_cell(self, ip, row, col):
        """Box or unbox one statistics cell of one board, and show it now rather than at the
        next 1 s rewrite. Row 0 is the header ('signal', mean, sd, min, max)."""
        tr, band = self.traces.get(ip), self.bands.get(ip)
        if tr is None or band is None or not 0 <= row <= len(STATS_ROWS):
            return
        tr.toggle_highlight("signal" if row == 0 else STATS_ROWS[row - 1][0], col)
        self._render_stats(band[3], tr)
        self._save_boxes(tr)

    # ── boxed cells, persisted per MAC ──
    _BOXES_GROUP = "stats_highlighted"

    @staticmethod
    def _mac_key(mac):
        return mac.replace(":", "").upper()          # an .ini key without separators

    @staticmethod
    def encode_boxes(cells):
        """{(label, col)} -> '<label>=<col>;…', sorted so the file does not churn."""
        return ";".join(f"{label}={col}" for label, col in sorted(cells))

    @staticmethod
    def decode_boxes(text):
        """Inverse of encode_boxes(). Labels no longer in STATS_ROWS (a renamed or removed row)
        and malformed tokens are dropped rather than boxing the wrong cell."""
        labels = {"signal"} | {row[0] for row in STATS_ROWS}
        cells = set()
        for token in (text or "").split(";"):
            label, sep, col = token.rpartition("=")
            if sep and label in labels and col.isdigit() and int(col) <= 4:
                cells.add((label, int(col)))
        return cells

    def _load_boxes(self):
        s = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
        s.beginGroup(self._BOXES_GROUP)
        boxes = {key: self.decode_boxes(s.value(key, "", type=str)) for key in s.childKeys()}
        s.endGroup()
        return boxes

    def _apply_saved_boxes(self, tr):
        """Once per MAC, as soon as it is known: add that board's saved boxes to its trace (a box
        made before the $CFG arrived is kept too) and write the union back. -> True if the panel
        needs repainting."""
        if not tr.mac or tr.mac in self._boxes_applied:
            return False
        self._boxes_applied.add(tr.mac)
        saved = self._saved_boxes.get(self._mac_key(tr.mac), set())
        changed = not saved <= tr.highlighted
        tr.highlighted |= saved
        if tr.highlighted != saved:
            self._save_boxes(tr)
        return changed

    def _save_boxes(self, tr):
        """Write this board's boxes now (an empty set removes its key). Before the MAC is known
        there is nothing to file them under; _apply_saved_boxes() writes them when it is."""
        if not tr.mac:
            return
        key = self._mac_key(tr.mac)
        self._saved_boxes[key] = set(tr.highlighted)
        s = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
        s.beginGroup(self._BOXES_GROUP)
        if tr.highlighted:
            s.setValue(key, self.encode_boxes(tr.highlighted))
        else:
            s.remove(key)
        s.endGroup()

    # ── manual zoom, persisted per MAC (2026-12-02) ──
    _ZOOM_GROUP = "zoom"
    # The band's X, PPG_DISP's Y, the PI's Y, R's Y, and the OT view's Y (ppm, both LEDs).
    _ZOOM_PARTS = ("x", "y", "pi", "r", "ot")

    def _y_keys(self):
        """-> (the zoom part the waveform's axis holds in the view on screen, and in the other)."""
        return ("ot", "y") if self.view == VIEW_OT else ("y", "ot")

    @staticmethod
    def encode_zoom(parts):
        """{'x': (lo, hi), 'y': …, 'pi': …} -> 'x=lo:hi;y=lo:hi;pi=lo:hi', only the parts given."""
        return ";".join(f"{k}={parts[k][0]:.9g}:{parts[k][1]:.9g}" for k in Viewer._ZOOM_PARTS if k in parts)

    @staticmethod
    def decode_zoom(text):
        """Inverse of encode_zoom(). A malformed, non-finite or empty range is dropped: that axis
        simply comes back automatic."""
        parts = {}
        for token in (text or "").split(";"):
            key, sep, val = token.partition("=")
            lo, sep2, hi = val.partition(":")
            if not (sep and sep2 and key in Viewer._ZOOM_PARTS):
                continue
            try:
                lo, hi = float(lo), float(hi)
            except ValueError:
                continue
            if lo < hi and abs(lo) != float("inf") and abs(hi) != float("inf"):
                parts[key] = (lo, hi)
        return parts

    def _load_zoom(self):
        s = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
        s.beginGroup(self._ZOOM_GROUP)
        zoom = {key: self.decode_zoom(s.value(key, "", type=str)) for key in s.childKeys()}
        s.endGroup()
        return zoom

    def manual_zoom(self, ip):
        """The ranges of one band that are manual now. Y is manual when its auto-range is off;
        X never auto-ranges here, so it is manual when it is not the selector's (-window_s, 0).
        The waveform's axis counts twice: what it holds on screen, and the range put aside for the
        other WAVEFORM view."""
        view = self.bands[ip][0].getViewBox()
        pi_view = self.pi_parts[ip][0]
        shown, other = self._y_keys()
        parts = {}
        (x0, x1), y = view.viewRange()
        tol = 1e-3 * max(1.0, self.window_s)
        if not view.autoRangeEnabled()[0] and (abs(x0 + self.window_s) > tol or abs(x1) > tol):
            parts["x"] = (x0, x1)
        if not view.autoRangeEnabled()[1]:
            parts[shown] = tuple(y)
        if self._other_y.get(ip):
            parts[other] = self._other_y[ip]
        if not pi_view.autoRangeEnabled()[1]:
            parts["pi"] = tuple(pi_view.viewRange()[1])
        r_view = self.r_parts[ip][0]
        if not r_view.autoRangeEnabled()[1]:
            parts["r"] = tuple(r_view.viewRange()[1])
        return parts

    def _apply_saved_zoom(self, ip, tr):
        """Once per band, as soon as its board's MAC is known: put back that board's saved ranges.
        An axis the user already zoomed in this band before the $CFG arrived keeps what it has."""
        if not tr.mac or self._zoom_applied.get(ip) == tr.mac:
            return
        self._zoom_applied[ip] = tr.mac
        saved = self._saved_zoom.get(self._mac_key(tr.mac), {})
        now = self.manual_zoom(ip)
        plot, pi_view = self.bands[ip][0], self.pi_parts[ip][0]
        shown, other = self._y_keys()
        if "x" in saved and "x" not in now:
            plot.setXRange(*saved["x"], padding=0)
        if shown in saved and shown not in now:
            plot.setYRange(*saved[shown], padding=0)        # turns the Y auto-range off
        if other in saved and other not in now:
            self._other_y[ip] = saved[other]                # put back when the view changes
        if "pi" in saved and "pi" not in now:
            pi_view.setYRange(*saved["pi"], padding=0)
        if "r" in saved and "r" not in now:
            self.r_parts[ip][0].setYRange(*saved["r"], padding=0)
        if now:
            self._save_zoom(ip)

    def _zoom_touched(self, ip):
        self._zoom_dirty.add(ip)
        self._zoom_timer.start()

    def _flush_zoom(self):
        dirty, self._zoom_dirty = self._zoom_dirty, set()
        for ip in dirty:
            self._save_zoom(ip)

    def _save_zoom(self, ip):
        """Write this board's manual ranges now (none: its key is removed). Not before its saved
        ranges were applied to this band, or a zoom made in that first second would erase them."""
        tr = self.traces.get(ip)
        if tr is None or ip not in self.bands or not tr.mac or self._zoom_applied.get(ip) != tr.mac:
            return
        key, parts = self._mac_key(tr.mac), self.manual_zoom(ip)
        if self._saved_zoom.get(key, {}) == parts:
            return
        self._saved_zoom[key] = parts
        s = QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
        s.beginGroup(self._ZOOM_GROUP)
        if parts:
            s.setValue(key, self.encode_zoom(parts))
        else:
            s.remove(key)
        s.endGroup()

    def reset_zoom(self, ip):
        """The band's `A` button: every range on screen back on automatic, and its saved zoom gone.
        pyqtgraph's own handler has already put the waveform's two axes on auto-range; X goes
        back to the selector's seconds, which is this window's meaning of automatic. The range
        of the WAVEFORM view that is not on screen is not touched: nobody is looking at it."""
        if ip not in self.bands:
            return
        plot, pi_view = self.bands[ip][0], self.pi_parts[ip][0]
        plot.setXRange(-self.window_s, 0, padding=0)
        plot.enableAutoRange(axis="y", enable=True)
        pi_view.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
        self.r_parts[ip][0].enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
        self._save_zoom(ip)

    def closeEvent(self, event):
        self.drain_timer.stop()
        self.redraw_timer.stop()
        self._save_settings()
        self.client.close()
        event.accept()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hub", default="127.0.0.1", metavar="IP[:PORT]")
    ap.add_argument("--window", type=float, default=None, metavar="S",
                    help=f"seconds of signal on screen (default {WINDOW_S:.0f}, or whatever was "
                         f"last used — it is remembered in fleet_ppg_viewer.ini)")
    ap.add_argument("--opengl", action="store_true",
                    help="turn pyqtgraph's OpenGL back on — the suspect in the lab's paint "
                         "crashes, off here by default so this viewer can test it")
    args = ap.parse_args()
    print(banner(__file__, "one live PPG band per board, read-only"))

    host, _, port = args.hub.partition(":")
    hub = (host or "127.0.0.1", int(port) if port else UDP_DATA_PORT)

    # The experiment, and it must run before any plot widget exists. pyqtgraph's own source
    # calls the QPicture replay in AxisItem.paint a place where "sometimes we get a segfault",
    # and the lab runs it with OpenGL on.
    pg.setConfigOptions(antialias=True, useOpenGL=args.opengl)
    print(f"   pyqtgraph useOpenGL={args.opengl}  (faulthandler -> "
          f"tools/fleet_ppg_viewer_faulthandler.log)")

    app = QtWidgets.QApplication(sys.argv)
    # Explicit on the command line wins; otherwise what the last run left in the .ini; otherwise
    # the default. Saved on close either way, so --window is also how you change it for good.
    window_s = args.window
    if window_s is None:
        window_s = float(QtCore.QSettings(SETTINGS_FILE, QtCore.QSettings.IniFormat)
                         .value("window_s", WINDOW_S))
    win = Viewer(hub, window_s)
    win.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
