import csv, random, time
from collections import Counter
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, QProcess, QSortFilterProxyModel, Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QHeaderView, QLabel,
                             QLineEdit, QPushButton, QStackedWidget, QTableView,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..core import firewall as fw
from . import theme
from .dialogs import confirm
from .frameless import FramelessWindow
from .widgets import ProgressLine, SearchField, SidebarNav, SparkLine, StatTile, Toast, Toggle
from .workers import run_task

COLORS = {"ALLOW": theme.OK, "DROP": theme.DANGER, "SENSITIVE": theme.WARN,
          "SCAN": theme.ALERT, "FLOOD": theme.ALERT}


class LogModel(QAbstractTableModel):
    HEAD = ["Time", "Level", "Source", "Destination", "Protocol", "Port"]

    def __init__(self):
        super().__init__()
        self.rows = []

    def rowCount(self, parent=None):
        return len(self.rows)

    def columnCount(self, parent=None):
        return len(self.HEAD)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.HEAD[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        row = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return row[index.column()]
        if role == Qt.ItemDataRole.ForegroundRole and index.column() == 1:
            return QColor(COLORS[row[1]])
        return None

    def add(self, row):
        self.beginInsertRows(self.index(-1, -1), 0, 0)
        self.rows.insert(0, row)
        self.endInsertRows()
        if len(self.rows) > 2000:
            self.beginRemoveRows(self.index(-1, -1), 2000, len(self.rows) - 1)
            del self.rows[2000:]
            self.endRemoveRows()


def button(text, slot, role=""):
    b = QPushButton(text)
    b.setObjectName(role)
    b.clicked.connect(slot)
    return b


def table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.verticalHeader().hide()
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    return t


def fill(t, rows):
    t.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            t.setItem(i, j, QTableWidgetItem(value))


def page(*items):
    w = QWidget()
    box = QVBoxLayout(w)
    for item in items:
        if isinstance(item, QHBoxLayout):
            box.addLayout(item)
        else:
            box.addWidget(item, 1 if isinstance(item, (QTableView, QLabel)) else 0)
    return w


def row(*widgets):
    box = QHBoxLayout()
    for w in widgets:
        box.addWidget(w)
    return box


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("NetWard" + ("" if fw.LIVE else " - Demo mode"))
        self.resize(1000, 640)
        self.rules, self.analyzer, self.sources = fw.load(), fw.Analyzer(), Counter()
        self.counts, self.tick_drops = Counter(), 0
        nav, self.stack = SidebarNav(), QStackedWidget()
        for key, icon, builder in (("Dashboard", "shield", self._dashboard),
                                   ("Rules", "settings", self._rules),
                                   ("Devices", "search", self._devices),
                                   ("Logs", "file", self._logs)):
            nav.add_item(key, icon, key)
            self.stack.addWidget(builder())
        self.keys = ["Dashboard", "Rules", "Devices", "Logs"]
        nav.changed.connect(self._show)
        nav.set_current("Dashboard")
        self.body_layout.addLayout(row(nav, self.stack))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self.rollback = QTimer(self)
        self.rollback.setSingleShot(True)
        self.rollback.timeout.connect(self._expire)
        self._refresh_rules()
        if fw.LIVE:
            self.proc = QProcess(self)
            self.proc.readyReadStandardOutput.connect(self._read)
            self.proc.start("journalctl", ["-kf", "-n", "100", "-o", "short-iso"])

    def _show(self, key):
        self.stack.setCurrentIndex(self.keys.index(key))

    def _dashboard(self):
        self.tiles = {k: StatTile(k, "0") for k in ("Allowed", "Dropped", "Alerts", "Devices")}
        self.deny, self.spark = Toggle(False), SparkLine(60)
        self.top = QLabel("No blocked sources yet")
        self.top.setAlignment(Qt.AlignmentFlag.AlignTop)
        controls = row(QLabel("Deny inbound by default"), self.deny)
        controls.addStretch()
        controls.addWidget(button("Disable firewall", self._disable, "danger"))
        controls.addWidget(button("Apply rules", self._apply, "primary"))
        return page(row(*self.tiles.values()), controls, self.spark, self.top)

    def _rules(self):
        self.action, self.direction, self.proto = QComboBox(), QComboBox(), QComboBox()
        self.action.addItems(["drop", "accept"])
        self.direction.addItems(["in", "out", "forward"])
        self.proto.addItems(["any", "tcp", "udp"])
        self.ip, self.port = QLineEdit(), QLineEdit()
        self.ip.setPlaceholderText("IP or CIDR (empty = any)")
        self.port.setPlaceholderText("Port")
        self.rule_table = table(["Action", "Direction", "Address", "Protocol", "Port"])
        return page(row(self.action, self.direction, self.ip, self.proto, self.port,
                        button("Add", self._add, "primary")),
                    self.rule_table,
                    row(button("Remove selected", self._remove, "danger")))

    def _devices(self):
        self.progress = ProgressLine()
        self.device_table = table(["IP", "MAC", "Name", "State"])
        return page(row(button("Scan network", self._scan, "primary"),
                        button("Block selected", self._block, "danger")),
                    self.progress, self.device_table)

    def _logs(self):
        self.model = LogModel()
        proxy = QSortFilterProxyModel(self)
        proxy.setSourceModel(self.model)
        proxy.setFilterKeyColumn(-1)
        proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        search = SearchField("Filter by IP, port or level")
        search.textChanged.connect(proxy.setFilterFixedString)
        view = QTableView()
        view.setModel(proxy)
        view.verticalHeader().hide()
        view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return page(row(search, button("Export CSV", self._export)), view)

    def _notify(self, text, kind="info"):
        Toast.show_message(self, text, kind=kind)

    def _refresh_rules(self):
        fill(self.rule_table, [(r.action, r.direction, r.ip or "any", r.proto, r.port or "any")
                               for r in self.rules])

    def _changed(self):
        fw.save(self.rules)
        self._refresh_rules()
        self._notify("Saved. Press Apply rules to activate.")

    def _add(self):
        try:
            rule = fw.Rule(self.action.currentText(), self.direction.currentText(),
                           self.ip.text().strip(), self.proto.currentText(), self.port.text().strip())
        except ValueError as error:
            self._notify(str(error), "error")
            return
        self.rules.append(rule)
        self._changed()

    def _remove(self):
        picked = {i.row() for i in self.rule_table.selectedIndexes()}
        if picked:
            self.rules = [r for n, r in enumerate(self.rules) if n not in picked]
            self._changed()

    def _apply(self):
        try:
            fw.apply(self.rules, self.deny.isChecked())
        except (RuntimeError, OSError) as error:
            self._notify(str(error), "error")
            return
        self.rollback.start(20000)
        keep = confirm(self, "Keep these rules?",
                       "The firewall is disabled in 20 seconds unless you confirm.", ok="Keep")
        self.rollback.stop()
        if keep:
            self._notify("Rules active" if fw.LIVE else "Demo mode: nothing was changed")
        else:
            self._disable()

    def _expire(self):
        dialog = QApplication.activeModalWidget()
        if dialog:
            dialog.reject()

    def _disable(self):
        try:
            fw.disable()
            self._notify("NetWard rules removed")
        except (RuntimeError, OSError) as error:
            self._notify(str(error), "error")

    def _scan(self):
        self.progress.set_indeterminate(True)
        run_task(fw.scan, on_result=self._scanned, on_error=self._scan_failed, owner=self)

    def _scanned(self, devices):
        self.progress.set_indeterminate(False)
        fill(self.device_table, devices)
        self.tiles["Devices"].set_value(str(len(devices)))

    def _scan_failed(self, error):
        self.progress.set_indeterminate(False)
        self._notify(f"Scan failed: {error}", "error")

    def _block(self):
        item = self.device_table.item(self.device_table.currentRow(), 0)
        if not item or item.text() in fw.local_ips():
            self._notify("Select a device other than this computer", "error")
            return
        self.rules[:0] = [fw.Rule("drop", d, item.text()) for d in ("in", "out", "forward")]
        self._changed()

    def _read(self):
        while self.proc.canReadLine():
            self._ingest(bytes(self.proc.readLine()).decode(errors="replace"))

    def _ingest(self, line):
        entry = self.analyzer.parse(line)
        if not entry:
            return
        level, source = entry[1], entry[2]
        self.model.add(entry)
        if level == "ALLOW":
            self.counts["Allowed"] += 1
        else:
            self.counts["Dropped"] += 1
            self.counts["Alerts"] += level != "DROP"
            self.sources[source] += 1
            self.tick_drops += 1

    def _tick(self):
        if not fw.LIVE:
            self._ingest(f"{time.strftime('%H:%M:%S')} NW {random.choice(['DROP', 'ALLOW'])} "
                         f"SRC=192.168.1.{random.randint(2, 9)} DST=192.168.1.10 PROTO=TCP "
                         f"DPT={random.choice([22, 80, 443, 445])}")
        for name in ("Allowed", "Dropped", "Alerts"):
            self.tiles[name].set_value(str(self.counts[name]))
        self.spark.push(self.tick_drops)
        self.tick_drops = 0
        if self.sources:
            self.top.setText("Top blocked sources\n\n" + "\n".join(
                f"{ip}    {n}" for ip, n in self.sources.most_common(5)))

    def _export(self):
        target = Path.home() / f"netward-log-{int(time.time())}.csv"
        with target.open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(LogModel.HEAD)
            writer.writerows(self.model.rows)
        self._notify(f"Saved to {target}")
