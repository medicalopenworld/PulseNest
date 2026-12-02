"""Offscreen checks for tools/pulsenest_session.py -- the launcher a non-expert opens.

Part 1 drives the Qt-free model (Fleet, cots_in, the command lines) with synthetic datagrams and
a temporary configs folder. Part 2 builds the real window offscreen against a fake hub client and
a fake process spawner, presses the buttons the way a person does and reads the table back: what
is on the air, which cot matches which board, which phone was heard, and that START runs exactly
the runbook's command line as a detached process and never twice for the same cot.
    python test_pulsenest/pulsenest_session_test.py
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo root
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tools.pulsenest_session as S          # noqa: E402
from PyQt5 import QtCore, QtWidgets          # noqa: E402

ok = []


def check(msg, cond, detail=""):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + msg + (f"  [{detail}]" if detail and not cond else ""))


print(f"== {os.path.basename(__file__)} ==  session launcher, offscreen")

CFG_A = b"$CFG,sr=500,board=incunest_V18,mac=10:51:DB:50:88:50,fw=0.22,lib=0.104,build=385ae27,libsha=82444cd,elfsha=cd1ccf587e65b403*00\r\n"
CFG_B = b"$CFG,sr=500,board=incunest_V18,mac=10:51:DB:50:87:A4,fw=0.22,lib=0.104,build=385ae27,libsha=82444cd,elfsha=cd1ccf587e65b403*00\r\n"
CFG_C_OLD = b"$CFG,sr=500,board=incunest_V18,mac=10:51:DB:50:82:5C,fw=0.21,lib=0.103,build=f73b10c,libsha=b97b945,elfsha=5cac9204719dba20*00\r\n"
M4 = b"$M4,1,0,1,2,3,4,5,6*00\r\n" * 5
VN = b"$VN1,12,97.0,0.91,2026-09-22 00:21:26.261,1758500486261,1,J6plusACM*5A\r\n"

# ── Part 1: the model ──────────────────────────────────────────────────────────────────────
fl = S.Fleet()
t0 = 100.0
fl.feed("192.168.137.8", CFG_A, t0)
fl.feed("192.168.137.24", CFG_B, t0)
fl.feed("192.168.137.9", VN, t0)
for i in range(50):
    fl.feed("192.168.137.8", M4, t0 + i * 0.02)
fl.tick(t0 + 1.0)
check("two boards identified by MAC", set(fl.by_mac()) == {"10:51:DB:50:88:50", "10:51:DB:50:87:A4"}, str(set(fl.by_mac())))
check("a phone is a phone, not a board", "192.168.137.9" not in fl.boards and fl.phone_heard("J6plusACM"))
check("datagram rate per board", abs(fl.boards["192.168.137.8"].rate - 50) < 1, str(fl.boards["192.168.137.8"].rate))
agree, text = fl.firmware_agreement()
check("same image on every board -> OK", agree and "fw 0.22" in text and "cd1ccf587e65b403" in text, text)
fl.feed("192.168.137.228", CFG_C_OLD, t0)
agree, text = fl.firmware_agreement()
check("one board on another image -> CHECK, naming it", not agree and "82:5C" in text and "0.21" in text, text)
check("suffix 8850 matches one board", fl.match_board("8850") == ("ok", "10:51:DB:50:88:50"), str(fl.match_board("8850")))
check("suffix 1234 is not on the air", fl.match_board("1234") == ("none", ""))
check("suffix 50 (ends 88:50 AND ... no: 87:A4 no) -> ok; suffix 'DB:50:8' style ambiguous via 8",
      fl.match_board("50")[0] == "ok" and fl.match_board("A4")[0] == "ok")
fl.feed("192.168.137.30", b"$CFG,mac=AA:BB:CC:DD:88:50,fw=0.22,elfsha=cd1ccf587e65b403*00\r\n", t0)
check("two boards ending in 8850 -> AMBIGUOUS, both named",
      fl.match_board("8850")[0] == "ambiguous" and "AA:BB:CC:DD:88:50" in fl.match_board("8850")[1])
check("blank board field", fl.match_board("") == ("blank", ""))
# a new DHCP lease: same MAC, newer address wins, and the old address row is gone (2026-10-16)
fl.feed("192.168.137.77", CFG_A, t0 + 5)
check("same MAC on a new address is one board, the freshest address",
      fl.by_mac()["10:51:DB:50:88:50"].ip == "192.168.137.77")
check("and the old address row is dropped: no SILENT ghost of a board that is on the air",
      "192.168.137.8" not in fl.boards and len([b for b in fl.boards.values() if b.mac == "10:51:DB:50:88:50"]) == 1
      and "192.168.137.24" in fl.boards,            # another board's row is untouched
      str(sorted(fl.boards)))
check("silent after LOST_S", fl.boards["192.168.137.24"].silent(t0 + S.LOST_S + 1) and not fl.boards["192.168.137.24"].silent(t0 + 1))
check("seen text: live / SILENT amber / SILENT red past PHONE_STALE_S",
      S.seen_text(1.0) == ("live", S.GREEN) and S.seen_text(12.0) == ("SILENT 12 s", S.AMBER)
      and S.seen_text(S.PHONE_STALE_S + 5) == ("SILENT 65 s", S.RED))
for i in range(10):
    fl.feed("192.168.137.9", VN, t0 + 5 + i * 0.5)
fl.tick(t0 + 10.0)
check("a phone has a frame rate and an age of its own", abs(fl.phones["J6plusACM"].rate - 1.1) < 0.3
      and fl.phones["J6plusACM"].age(t0 + 20) > 10, str(fl.phones["J6plusACM"].rate))
fl.feed("192.168.137.9", VN, t0 + 11, epoch_ms=1758500486261 + 1234)
check("last frame kept raw, offset = arrival - emission", fl.phones["J6plusACM"].last_frame == VN.decode().strip()
      and fl.phones["J6plusACM"].last_offset_ms == 1234, str(fl.phones["J6plusACM"].last_offset_ms))
fl.feed("192.168.137.9", b"$VN1,13,97.0,0.91,1758500487000,J6plusACM*5A\r\n", t0 + 12, epoch_ms=1758500487500)
check("one-stamp (old) shape: frame kept, offset blank", fl.phones["J6plusACM"].last_frame.startswith("$VN1,13,")
      and fl.phones["J6plusACM"].last_offset_ms is None)

tmp = tempfile.mkdtemp()
open(os.path.join(tmp, "subj01.toml"), "w", encoding="utf-8").write(
    'location = "HOSP01"\noperator = "AC"\nboard = "8850"\n[subject]\nid = "SUBJ01"\n[ref]\nvideonest = "J6plusACM"\n')
open(os.path.join(tmp, "subj02.toml"), "w", encoding="utf-8").write(
    'location = "HOSP01"\noperator = "AC"\nboard = "1234"\n[subject]\nid = "SUBJ02"\n[ref]\nvideonest = "Pixel8aACM"\n')
open(os.path.join(tmp, "broken.toml"), "w", encoding="utf-8").write('location = "HOSP01\nboard = \n')
open(os.path.join(tmp, S.EXAMPLE_NAME), "w", encoding="utf-8").write('location = "HOSP01"\nboard = "8850"\n[subject]\nid = "SUBJ67"\n')
cots = S.cots_in(tmp)
check("every .toml listed, example last", [c.name for c in cots] == ["broken.toml", "subj01.toml", "subj02.toml", S.EXAMPLE_NAME], str([c.name for c in cots]))
c1 = next(c for c in cots if c.name == "subj01.toml")
cb = next(c for c in cots if c.name == "broken.toml")
check("fields read through the recorder's own loader", c1.field("board") == "8850" and c1.field("ref_videonest") == "J6plusACM" and c1.field("subject") == "SUBJ01")
check("a broken file shows its error instead of vanishing", cb.cfg is None and "TOMLDecodeError" in cb.error, cb.error)
check("empty folder -> no cots, no exception", S.cots_in(os.path.join(tmp, "nope")) == [])

hub = ("127.0.0.1", S.UDP_DATA_PORT)
cmd = S.cot_command(c1, hub)
check("START is the runbook's command line: pythonw recorder_gui --config <file>, no --hub by default",
      cmd[1] == S.RECORDER_GUI and cmd[2:4] == ["--config", c1.path] and len(cmd) == 4
      and os.path.basename(cmd[0]).lower().startswith("python"), str(cmd))
cmd2 = S.cot_command(c1, ("192.168.1.5", 5005))
check("a non-default hub is passed on", cmd2[-2:] == ["--hub", "192.168.1.5:5005"])
check("fleet monitor runs under console python (never pythonw)",
      not os.path.basename(S.monitor_command(hub)[0]).lower().startswith("pythonw") and S.monitor_command(hub)[1] == S.FLEET_MONITOR)
check("viewer command", S.viewer_command(hub)[1] == S.PPG_VIEWER)
text, colour = S.disk_line(3)
check("disk line says GB free and hours for 3 boards", "GB free" in text and "for 3 board" in text, text)
# the sessions folder (2026-10-16): --out only when it is not the default; the disk measured there
check("the default sessions folder adds no --out: the runbook's command line",
      S.cot_command(c1, hub, S.SESSIONS_DIR) == cmd and S.out_args(S.SESSIONS_DIR) == [])
check("another sessions folder is handed to the recorder as --out",
      S.cot_command(c1, hub, tmp)[-2:] == ["--out", tmp])
check("the disk is measured at the folder or its nearest existing ancestor",
      S.nearest_dir(os.path.join(tmp, "not", "yet")) == os.path.abspath(tmp)
      and "GB free" in S.disk_line(1, os.path.join(tmp, "not", "yet"))[0])

# ── Part 2: the window ─────────────────────────────────────────────────────────────────────
S.SETTINGS_FILE = os.path.join(tmp, "session_test.ini")


class FakeClient:
    def __init__(self):
        self.queue = []
        self.closed = False

    def recv(self, _):
        return self.queue.pop(0) if self.queue else None

    def close(self):
        self.closed = True


class FakeProc:
    def __init__(self, cmd, console):
        self.cmd, self.console, self.pid, self.rc = cmd, console, 4242, None

    def poll(self):
        return self.rc


spawned = []


def fake_spawn(cmd, console=False):
    p = FakeProc(cmd, console)
    spawned.append(p)
    return p


S.spawn = fake_spawn

# The network, faked before any window exists: what addresses the laptop "has", what the hotspot
# script "answers", and what the operator "says" to the question (2026-10-16).
_ips = {"value": ["192.168.50.88"]}            # the home router: in3wifi down
_hotspot = {"rc": 0, "text": "hotspot : On", "calls": []}
_answers = {"value": QtWidgets.QMessageBox.No, "asked": []}
S.laptop_ips = lambda: list(_ips["value"])


def fake_run_hotspot(action):
    _hotspot["calls"].append(action)
    return _hotspot["rc"], _hotspot["text"]


S.run_hotspot = fake_run_hotspot
QtWidgets.QMessageBox.question = staticmethod(lambda parent, title, text, *a, **k:
                                              (_answers["asked"].append((title, text)), _answers["value"])[1])

check("network_line: up is green, no offer",
      S.network_line(True, 0, "win32") == (f"in3wifi up: this laptop is {S.HOTSPOT_IP}", S.GREEN, False))
check("network_line: down with sources on the air is amber and NOT offered (they would move)",
      S.network_line(False, 2, "win32")[1:] == (S.AMBER, False) and "would move" in S.network_line(False, 2, "win32")[0])
check("network_line: down and nothing on the air is red and offered",
      S.network_line(False, 0, "win32") == ("in3wifi DOWN and nothing on the air", S.RED, True))
check("network_line: not Windows -> blank", S.network_line(False, 0, "linux") == ("", S.GREY, False))
check("the hotspot command is the script in Windows PowerShell, bypassing the execution policy",
      S.hotspot_command("on")[:1] == ["powershell"] and "-ExecutionPolicy" in S.hotspot_command("on")
      and S.hotspot_command("on")[-2:] == [S.HOTSPOT_SCRIPT, "on"] and S.HOTSPOT_SCRIPT.endswith("hotspot.ps1"))
check("the offer says what changes, what does not, and that nothing is installed or needs internet",
      all(s in S.hotspot_offer_text() for s in ("What changes", "What does not", "No internet", "No administrator",
                                                 "Nothing is installed", "boards and the phones will join")))
check("the adapter text guides through hdwwiz and says the launcher will not install devices",
      "will not install devices" in S.adapter_missing_text() and "KM-TEST" in S.adapter_missing_text()
      and "hdwwiz" in " ".join(S.hdwwiz_command()) and "RunAs" in " ".join(S.hdwwiz_command()))

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
client = FakeClient()
w = S.Launcher(tmp, hub, client)
w.show()
app.processEvents()
check("window builds: one row per cot", w.table.rowCount() == 4, str(w.table.rowCount()))
w.refresh()
app.processEvents()
check("in3wifi down, nothing on the air: NETWORK in red with the TURN ON button, and the question asked once by itself",
      w.net.text().startswith("in3wifi DOWN and nothing") and S.RED in w.net.styleSheet()
      and w.btn_net.isVisibleTo(w) and len(_answers["asked"]) == 1 and "in3wifi is down" in _answers["asked"][0][0]
      and _hotspot["calls"] == [], f"{w.net.text()!r} asked={len(_answers['asked'])} calls={_hotspot['calls']}")
w.refresh()
check("No means no: nothing run, and the question is not asked again by itself",
      _hotspot["calls"] == [] and len(_answers["asked"]) == 1)
_answers["value"] = QtWidgets.QMessageBox.Yes
w.btn_net.click()
w._hotspot_thread.join(5)
app.processEvents()
check("Yes from the button runs the script's 'on' in a worker thread, and says the hotspot is on",
      _hotspot["calls"] == ["on"] and "is on" in w.net.text() and S.GREEN in w.net.styleSheet(), w.net.text())
_ips["value"] = ["192.168.50.88", S.HOTSPOT_IP]
w.refresh()
check("the address arrives: NETWORK green, the button gone",
      w.net.text().startswith("in3wifi up") and S.GREEN in w.net.styleSheet() and not w.btn_net.isVisibleTo(w))
_ips["value"] = ["192.168.50.88"]
_hotspot.update(rc=2, text="No adapter")
w._net_checked = 0.0
w.refresh()
_spawned_before = len(spawned)
w.btn_net.click()                 # answered Yes: tries 'on', the script says no adapter
w._hotspot_thread.join(5)
app.processEvents()               # the result; the adapter question (Yes) opens hdwwiz
check("no adapter: said in red, the guide asked, hdwwiz opened elevated on Yes, the button back",
      "no loopback adapter" in w.net.text() and len(_answers["asked"]) == 4 and "loopback adapter missing" in _answers["asked"][-1][0]
      and len(spawned) == _spawned_before + 1 and "hdwwiz" in " ".join(spawned[-1].cmd) and w.btn_net.isVisibleTo(w),
      f"{w.net.text()!r} asked={len(_answers['asked'])} spawned={len(spawned) - _spawned_before}")
_hotspot.update(rc=1, text="could not start: Failed")
_answers["value"] = QtWidgets.QMessageBox.Yes
w.btn_net.click(); w._hotspot_thread.join(5); app.processEvents()
w.refresh()                       # the next tick keeps the failure on the line, not the plain DOWN
check("a failed start is said with the script's last line, kept across ticks, the button back",
      w.net.text() == "could not turn in3wifi on: could not start: Failed" and w.btn_net.isVisibleTo(w), w.net.text())
_hotspot.update(rc=0, text="hotspot : On")
_answers["value"] = QtWidgets.QMessageBox.No
spawned.pop()                     # the hdwwiz process: the cot checks below count spawns from zero
r1 = [c.name for c in w.cots].index("subj01.toml")
r2 = [c.name for c in w.cots].index("subj02.toml")
check("no board yet: 'not on the air' in amber", w.table.item(r1, 3).text() == "not on the air")
check("phone not heard yet", "NOT heard" in w.table.item(r1, 4).text())

client.queue += [("192.168.137.8", CFG_A), ("192.168.137.8", M4), ("192.168.137.9", VN)]
w.drain()
w.refresh()
app.processEvents()
check("a board on the air by another network: NETWORK amber, no offer",
      w.net.text().startswith("in3wifi DOWN; 2 source(s)") and S.AMBER in w.net.styleSheet() and not w.btn_net.isVisibleTo(w),
      w.net.text())
check("boards table shows the board with its MAC and elfsha",
      w.boards.rowCount() == 1 and w.boards.item(0, 1).text() == "10:51:DB:50:88:50" and w.boards.item(0, 5).text() == "cd1ccf587e65b403")
check("cot 1 matched to its MAC", w.table.item(r1, 3).text() == "10:51:DB:50:88:50")
check("cot 1's phone heard, with its age", w.table.item(r1, 4).text().startswith("J6plusACM heard 0 s ago"), w.table.item(r1, 4).text())
check("cot 2 still not on the air, its phone not heard", w.table.item(r2, 3).text() == "not on the air" and "NOT heard" in w.table.item(r2, 4).text())
check("firmware line OK for one board", w.firmware.text().startswith("OK"))
check("phones table lists the phone with its IP", w.phones.rowCount() == 1 and w.phones.item(0, 0).text() == "J6plusACM"
      and w.phones.item(0, 1).text() == "192.168.137.9" and w.phones.item(0, 3).text() == "live")
check("phones table shows the raw last frame and an offset", w.phones.item(0, 5).text() == VN.decode().strip()
      and w.phones.item(0, 4).text().lstrip("-").isdigit(), w.phones.item(0, 4).text())


def colour(item):
    return item.foreground().color().name().upper()


# a board switched off: its cot row must say so, not stay green (Alex, 2026-10-14)
w.fleet.boards["192.168.137.8"].last_seen -= 12
w.refresh()
check("board silent 12 s: boards table says SILENT in amber, dgrams/s 0",
      w.boards.item(0, 7).text() == "SILENT 12 s" and colour(w.boards.item(0, 7)) == S.AMBER and w.boards.item(0, 6).text() == "0")
check("cot row: MAC + SILENT in amber, not green",
      w.table.item(r1, 3).text() == "10:51:DB:50:88:50  SILENT 12 s" and colour(w.table.item(r1, 3)) == S.AMBER)
w.fleet.boards["192.168.137.8"].last_seen -= 100
w.refresh()
check("board silent 112 s: red", colour(w.table.item(r1, 3)) == S.RED and colour(w.boards.item(0, 7)) == S.RED)
w.fleet.phones["J6plusACM"].last_seen -= 20
w.refresh()
check("phone 20 s old: 'heard 20 s ago' in amber", w.table.item(r1, 4).text() == "J6plusACM heard 20 s ago" and colour(w.table.item(r1, 4)) == S.AMBER
      and w.phones.item(0, 3).text() == "SILENT 20 s")
w.fleet.phones["J6plusACM"].last_seen -= 60
w.refresh()
check("phone 80 s old: red", colour(w.table.item(r1, 4)) == S.RED and colour(w.phones.item(0, 3)) == S.RED)
w.fleet.boards["192.168.137.8"].last_seen = time.monotonic()
w.fleet.phones["J6plusACM"].last_seen = time.monotonic()
w.refresh()
check("back on the air: green again", colour(w.table.item(r1, 3)) == S.GREEN and colour(w.table.item(r1, 4)) == S.GREEN)

# the files are watched: a new or edited .toml shows up without a button
open(os.path.join(tmp, "subj03.toml"), "w", encoding="utf-8").write('location = "HOSP01"\nboard = "87A4"\n[subject]\nid = "SUBJ03"\n')
w.refresh()
check("a new .toml appears by itself (no RELOAD button)", w.table.rowCount() == 5 and not hasattr(w, "btn_reload")
      and any(c.name == "subj03.toml" for c in w.cots))
time.sleep(0.05)
open(os.path.join(tmp, "subj03.toml"), "w", encoding="utf-8").write('location = "HOSP01"\nboard = "87A4"\n[subject]\nid = "SUBJ33"\n')
os.utime(os.path.join(tmp, "subj03.toml"))
w.refresh()
r3 = [c.name for c in w.cots].index("subj03.toml")
check("an edited .toml is re-read by itself", w.table.item(r3, 1).text() == "SUBJ33", w.table.item(r3, 1).text())
os.remove(os.path.join(tmp, "subj03.toml"))
w.refresh()
check("a removed .toml disappears", w.table.rowCount() == 4)
r1 = [c.name for c in w.cots].index("subj01.toml")
r2 = [c.name for c in w.cots].index("subj02.toml")
check("three tables in a splitter, every column sized to its contents",
      w.splitter.count() == 3 and all(t.horizontalHeader().sectionResizeMode(0) == QtWidgets.QHeaderView.ResizeToContents
                                      for t in (w.boards, w.phones, w.table)))
rb = [c.name for c in w.cots].index("broken.toml")
check("broken file: error in the row, START disabled",
      "TOMLDecodeError" in w.table.item(rb, 1).text() and not w.table.cellWidget(rb, 6).isEnabled())

w.table.cellWidget(r1, 6).click()
app.processEvents()
check("START spawns the recorder GUI for that cot, detached (not console)",
      len(spawned) == 1 and spawned[0].cmd == S.cot_command(w.cots[r1], hub) and spawned[0].console is False)
check("row shows running, START disabled",
      w.table.item(r1, 5).text().startswith("running") and not w.table.cellWidget(r1, 6).isEnabled()
      and w.table.cellWidget(r1, 6).text() == "RUNNING")
w.table.cellWidget(r1, 6).click()
w.start_cot(w.cots[r1])
check("a running cot cannot be started twice", len(spawned) == 1)
# START ALL COTS is gone (Alex, 2026-10-15: one click could open sessions nobody wanted); the
# second cot is started from its own row, like the first
w.start_cot(w.cots[r2])
app.processEvents()
check("no START ALL: cots start one at a time from their rows",
      not hasattr(w, "btn_all") and not hasattr(w, "start_all")
      and len(spawned) == 2 and spawned[1].cmd[3] == w.cots[r2].path)
spawned[0].rc = 0
w.refresh()
check("a cot that ended says so in words and can be started again",
      w.table.item(r1, 5).text() == "ended" and w.table.cellWidget(r1, 6).isEnabled())
check("return codes read as words: cancelled, refused to start, crashed",
      S.ended_text(1)[0] == "cancelled" and S.ended_text(2)[0].startswith("refused to start")
      and S.ended_text(3221225477)[0].startswith("crashed"))
# ── a tick per file, START SELECTED and STOP SELECTED (Alex, 2026-12-02) ──
re_ = [c.name for c in w.cots].index(S.EXAMPLE_NAME)
checkable = lambda r: w.table.item(r, 0).data(QtCore.Qt.CheckStateRole) is not None    # a box is drawn
check("every file that reads carries a tick, unticked at first; the template and a broken file carry none",
      checkable(r1) and checkable(r2) and not checkable(re_) and not checkable(rb)
      and w.table.item(r1, 0).checkState() == QtCore.Qt.Unchecked and w.selected == set()
      and not w.btn_start_sel.isEnabled() and not w.btn_stop_sel.isEnabled(),
      str((checkable(r1), checkable(r2), checkable(re_), checkable(rb), w.selected, w.btn_start_sel.isEnabled(), w.btn_stop_sel.isEnabled())))
w.table.item(r1, 0).setCheckState(QtCore.Qt.Checked)
w.table.item(r2, 0).setCheckState(QtCore.Qt.Checked)
app.processEvents()
w.refresh()                       # the row is rewritten every second: the tick must survive it
check("a tick is kept across the table's refresh, and the buttons count what they would do",
      w.selected == {w.cots[r1].path, w.cots[r2].path} and w.table.item(r1, 0).checkState() == QtCore.Qt.Checked
      and w.btn_start_sel.text() == "START SELECTED (1)" and w.btn_stop_sel.text() == "STOP SELECTED (1)",
      f"{w.btn_start_sel.text()} | {w.btn_stop_sel.text()}")
_n = len(spawned)
w.btn_start_sel.click()
app.processEvents()
check("START SELECTED starts the ticked file that is not running, and only it",
      len(spawned) == _n + 1 and spawned[-1].cmd == S.cot_command(w.cots[r1], hub)
      and "--stop-file" in spawned[-1].cmd and not os.path.exists(w.cots[r1].stop_file)
      and w.cots[r1].stop_file != w.cots[r2].stop_file and not w.btn_start_sel.isEnabled()
      and w.btn_stop_sel.text() == "STOP SELECTED (2)", str(spawned[-1].cmd))
_answers["value"] = QtWidgets.QMessageBox.No
_asked = len(_answers["asked"])
w.btn_stop_sel.click()
check("STOP SELECTED asks once, and No touches nothing",
      len(_answers["asked"]) == _asked + 1 and not os.path.exists(w.cots[r1].stop_file)
      and not os.path.exists(w.cots[r2].stop_file))
w.table.item(r2, 0).setCheckState(QtCore.Qt.Unchecked)
app.processEvents()
_answers["value"] = QtWidgets.QMessageBox.Yes
w.btn_stop_sel.click()
check("on Yes the ticked running session gets its stop file; the unticked one is left alone",
      os.path.exists(w.cots[r1].stop_file) and not os.path.exists(w.cots[r2].stop_file))
os.remove(w.cots[r1].stop_file)
_sel = spawned[-1]
_sel.rc = 0                       # its recorder saw the file and closed
w.refresh()
check("and once it has closed the row says ended and it can be started again",
      w.table.item(r1, 5).text() == "ended" and w.btn_start_sel.text() == "START SELECTED (1)"
      and not w.btn_stop_sel.isEnabled())
# one start every START_GAP_MS: a session folder is named to the second (Alex, 2026-12-02)
spawned[1].rc = 0                 # the other session ends too: two ticked files to start
w.table.item(r2, 0).setCheckState(QtCore.Qt.Checked)
app.processEvents()
_n = len(spawned)
w.btn_start_sel.click()
check("START SELECTED starts the first ticked file at once and keeps the rest waiting, saying so",
      len(spawned) == _n + 1 and spawned[-1].cmd[3] == w.cots[min(r1, r2)].path and w._start_timer.isActive()
      and w._start_timer.interval() == S.START_GAP_MS >= 2000 and not w.btn_start_sel.isEnabled()
      and "1 to go" in w.btn_start_sel.text(), w.btn_start_sel.text())
w.start_selected()
check("a second click while it waits starts nothing", len(spawned) == _n + 1)
w._start_next()                   # what the timer does when the gap has passed
check("after the gap the next one starts, and the timer stops when none is left",
      len(spawned) == _n + 2 and spawned[-1].cmd[3] == w.cots[max(r1, r2)].path and not w._start_timer.isActive()
      and w.btn_start_sel.text() == "START SELECTED", w.btn_start_sel.text())
spawned[-2].rc = 0
w._start_queue = [w.cots[min(r1, r2)].path]
w.selected.discard(w.cots[min(r1, r2)].path)
w._start_next()
check("a file unticked while it waited is skipped", len(spawned) == _n + 2 and w._start_queue == [])
_gone = {id(p) for p in (spawned[-2], _sel, spawned[1])}
_answers["value"] = QtWidgets.QMessageBox.No
check("the two buttons carry tooltips", bool(w.btn_start_sel.toolTip() and w.btn_stop_sel.toolTip()))
w.reload_configs()
check("RELOAD keeps the process handle of a running cot", w.cots[r2].running and w.table.item(r2, 5).text().startswith("running"))
w.btn_monitor.click()
app.processEvents()
check("FLEET MONITOR spawns with a console of its own", spawned[-1].console is True and spawned[-1].cmd[1] == S.FLEET_MONITOR
      and not w.btn_monitor.isEnabled())
w.btn_viewer.click()
app.processEvents()
check("PPG VIEWER spawns detached", spawned[-1].console is False and spawned[-1].cmd[1] == S.PPG_VIEWER)
w.btn_lab.click()
app.processEvents()
check("PULSENEST LAB spawns the lab detached, no --hub (the lab has no such flag), one copy at a time",
      spawned[-1].console is False and spawned[-1].cmd == [S.windowed_python(), S.LAB_SCRIPT]
      and S.LAB_SCRIPT.endswith("pulsenest_lab.py") and not w.btn_lab.isEnabled())
check("extra status line", "monitor: running" in w.extra_status.text() and "viewer: running" in w.extra_status.text()
      and "lab: running" in w.extra_status.text())
w.close()
app.processEvents()
check("closing the launcher closes its hub client and leaves the processes alone",
      client.closed and all(p.rc is None for p in spawned[1:] if id(p) not in _gone))
check("geometry saved", os.path.exists(S.SETTINGS_FILE))

# CHANGE FOLDER (Alex, 2026-10-15): another folder, remembered; tooltips on every header and button
other = tempfile.mkdtemp()
with open(os.path.join(other, "ward2.toml"), "w", encoding="utf-8") as f:
    f.write('location = "HOSP01"\noperator = "AC"\nboard = "7560"\n[subject]\nid = "SUBJ09"\n')
w2 = S.Launcher(tmp, hub, FakeClient())
w2.set_configs_dir(other)
app.processEvents()
check("CHANGE FOLDER: the table lists the new folder, the title names it, and it is remembered",
      w2.table.rowCount() == 1 and w2.cots[0].name == "ward2.toml"
      and other in w2.files_link.text() and 'href="open"' in w2.files_link.text()
      and "once, at START" in w2.files_link.text() and not hasattr(w2, "btn_folder")
      and S.saved_configs_dir() == os.path.abspath(other))
headers = [t.horizontalHeaderItem(c).toolTip() for t in (w2.boards, w2.phones, w2.table)
           for c in range(t.columnCount())]
buttons = [b.toolTip() for b in (w2.btn_lab, w2.btn_monitor, w2.btn_viewer, w2.btn_change, w2.files_link,
                                  w2.table.cellWidget(0, 6), w2.table.cellWidget(0, 7))]
check("every column header and every button carries a tooltip, and so do the clock, disk and status line",
      all(headers) and all(buttons) and w2.clock.toolTip() and w2.disk.toolTip() and w2.extra_status.toolTip()
      and w2.net.toolTip() and w2.btn_net.toolTip(),
      f"headers {sum(1 for h in headers if not h)} empty, buttons {sum(1 for b in buttons if not b)} empty")
w2.close()
os.remove(os.path.join(other, "ward2.toml")); os.rmdir(other)
check("a remembered folder that no longer exists falls back to the default",
      S.saved_configs_dir() == S.DEFAULT_CONFIGS)

# ── the sessions folder, chosen in the launcher (Alex, 2026-10-16) ───────────────────────────
w3 = S.Launcher(tmp, hub, FakeClient())
check("by default: 'sessions in captures/sessions' as a link, no note, START without --out",
      "sessions in" in w3.sessions_link.text() and 'href="open"' in w3.sessions_link.text()
      and os.path.join("captures", "sessions") in w3.sessions_link.text()
      and w3.sessions_dir == os.path.abspath(S.SESSIONS_DIR) and S.saved_sessions_dir() == (S.SESSIONS_DIR, ""),
      w3.sessions_link.text())
ssd = os.path.join(tempfile.mkdtemp(), "ssd", "pulsenest")      # does not exist yet: created
check("CHANGE FOLDER: a writable folder is taken, created if need be, shown, remembered, and measured",
      w3.set_sessions_dir(ssd) and w3.sessions_dir == os.path.abspath(ssd) and os.path.isdir(ssd)
      and ssd in w3.sessions_link.text() and S.saved_sessions_dir() == (os.path.abspath(ssd), "")
      and w3.disk.text().startswith(S.disk_line(1, ssd)[0][:12]),
      f"{w3.sessions_dir} | {w3.sessions_link.text()}")
_c = [c for c in w3.cots if c.name == "subj01.toml"][0]
_before = len(spawned)
w3.start_cot(_c)
check("START from here hands the chosen folder to the recorder as --out",
      len(spawned) == _before + 1 and spawned[-1].cmd[-2:] == ["--out", os.path.abspath(ssd)], str(spawned[-1].cmd))
spawned[-1].rc = 0
_warned = []
QtWidgets.QMessageBox.warning = staticmethod(lambda parent, title, text, *a, **k: _warned.append(text))
_blocker = os.path.join(tmp, "a_file_not_a_folder")
open(_blocker, "w").close()
check("an unwritable choice is refused and said; the folder stays",
      w3.set_sessions_dir(os.path.join(_blocker, "inside")) is False and w3.sessions_dir == os.path.abspath(ssd)
      and len(_warned) == 1 and "unchanged" in _warned[0], str(_warned))
buttons3 = [w3.sessions_link.toolTip(), w3.btn_sessions.toolTip()]
check("the sessions line and its button carry tooltips", all(buttons3))
w3.close()
shutil.rmtree(os.path.dirname(os.path.dirname(ssd)))
_d, _note = S.saved_sessions_dir()
check("a remembered sessions folder that is gone (the SSD unplugged): the default, with a note",
      _d == S.SESSIONS_DIR and "not there" in _note and ssd in _note, _note)
w4 = S.Launcher(tmp, hub, FakeClient(), _d, _note)
check("and the launcher starts on the default saying so in amber",
      w4.sessions_dir == os.path.abspath(S.SESSIONS_DIR) and "not there" in w4.sessions_link.text()
      and S.AMBER in w4.sessions_link.text(), w4.sessions_link.text())
w4.close()

n = len(ok)
print(f"\n{sum(ok)}/{n} checks passed -- " + ("OK" if all(ok) else "FAILURES"))
sys.exit(0 if all(ok) else 1)
