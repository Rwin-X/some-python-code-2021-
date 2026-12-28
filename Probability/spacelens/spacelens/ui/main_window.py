import os
import sys

from PyQt6.QtCore import QFile, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QHBoxLayout, QHeaderView,
                             QLabel, QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget)

from ..core import scan as core
from . import theme, workers
from .dialogs import confirm
from .frameless import FramelessWindow
from .icons import IconButton
from .treemap import TreeMap
from .widgets import ElidedLabel, ProgressLine, SearchField, SidebarNav, StatTile, Toast

PAGES = ["map", "largest", "types", "duplicates"]


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().hide()
    table.setShowGrid(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    return table


def fill(table, rows):
    table.setRowCount(len(rows))
    for r, (node, *cells) in enumerate(rows):
        for c, text in enumerate(cells):
            item = QTableWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, node)
            table.setItem(r, c, item)


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("SpaceLens")
        self.resize(1100, 720)
        self.root = self.current = self.selected = self.task = None
        self.groups = []

        page = QWidget()
        outer = QHBoxLayout(page)
        nav = SidebarNav()
        for key, icon in zip(PAGES, ("folder", "file", "dot", "copy")):
            nav.add_item(key, icon, key.title())
        outer.addWidget(nav)
        main = QVBoxLayout()
        outer.addLayout(main, 1)

        top = QHBoxLayout()
        self.open_btn = QPushButton("Choose folder")
        self.open_btn.setObjectName("primary")
        self.open_btn.clicked.connect(self.choose)
        self.search = SearchField("Filter files by name")
        self.search.textChanged.connect(self.refresh_largest)
        top.addWidget(self.open_btn)
        top.addWidget(self.search, 1)
        for name, tip, slot in (("chevron_left", "Up one level", self.go_up), ("stop", "Cancel", self.cancel),
                                ("refresh", "Rescan", self.rescan), ("eye", "Open location", self.reveal),
                                ("download", "Export CSV", self.export), ("trash", "Move to trash", self.trash)):
            button = IconButton(name, tooltip=tip)
            button.clicked.connect(slot)
            top.addWidget(button)
        main.addLayout(top)

        stats = QHBoxLayout()
        self.total = StatTile("Total size", "-")
        self.count = StatTile("Files", "-")
        self.waste = StatTile("Duplicate waste", "-")
        for tile in (self.total, self.count, self.waste):
            stats.addWidget(tile)
        main.addLayout(stats)
        self.progress = ProgressLine()
        main.addWidget(self.progress)
        self.path = ElidedLabel("Choose a folder to begin")
        main.addWidget(self.path)

        self.stack = QStackedWidget()
        self.map = TreeMap()
        self.map.opened.connect(self.open_node)
        self.map.picked.connect(self.pick)
        self.largest = make_table(["Path", "Type", "Size"])
        self.types = make_table(["Type", "Files", "Size", "Share"])
        dup = QWidget()
        box = QVBoxLayout(dup)
        box.setContentsMargins(0, 0, 0, 0)
        find = QPushButton("Find duplicates")
        find.clicked.connect(self.find_duplicates)
        self.dups = make_table(["Path", "Group", "Size"])
        box.addWidget(find)
        box.addWidget(self.dups)
        for widget in (self.map, self.largest, self.types, dup):
            self.stack.addWidget(widget)
        for table in (self.largest, self.dups):
            table.itemSelectionChanged.connect(self.pick_row)
        main.addWidget(self.stack, 1)
        self.selection = QLabel("Nothing selected")
        self.selection.setObjectName("secondary")
        main.addWidget(self.selection)

        self.set_content(page)
        nav.changed.connect(self.switch)
        nav.set_current("map")

    def switch(self, key):
        self.stack.setCurrentIndex(PAGES.index(key))
        self.pick(None)

    def toast(self, text, kind="info"):
        Toast.show_message(self, str(text), kind=kind)

    def busy(self):
        return self.task is not None

    def start(self, job, done):
        self.progress.set_indeterminate(True)
        self.task = workers.run_task(job, on_result=done, on_error=self.failed,
                                     on_done=self.finished, owner=self)

    def finished(self, *_):
        self.task = None
        self.progress.set_indeterminate(False)
        self.progress.set_value(0)
        if self.current:
            self.path.setText(self.current.path)

    def failed(self, error):
        self.toast(error, "error")

    def cancel(self):
        if self.task:
            self.task.cancel()

    def choose(self):
        if not self.busy() and (path := QFileDialog.getExistingDirectory(self, "Choose folder")):
            self.load(path)

    def rescan(self):
        if self.root and not self.busy():
            self.load(self.root.path)

    def load(self, path):
        self.path.setText(f"Scanning {path}")
        self.start(lambda ctx: core.scan(path, lambda n: ctx.check()), self.loaded)

    def loaded(self, root):
        self.root = self.current = root
        self.groups = []
        self.waste.set_value("-")
        self.update_views()

    def update_views(self):
        files = list(self.root.files())
        self.total.set_value(core.human(self.root.size))
        self.count.set_value(f"{len(files):,}")
        self.open_node(self.current)
        self.refresh_largest()
        sums = {}
        for node in files:
            n, size = sums.get(node.kind, (0, 0))
            sums[node.kind] = (n + 1, size + node.size)
        fill(self.types, [(None, kind, f"{n:,}", core.human(s), f"{s / (self.root.size or 1):.1%}")
                          for kind, (n, s) in sorted(sums.items(), key=lambda kv: -kv[1][1])])
        fill(self.dups, [(node, node.path, f"#{i}", core.human(node.size))
                         for i, group in enumerate(self.groups[:100], 1) for node in group])
        self.pick(None)

    def refresh_largest(self, *_):
        if not self.root:
            return
        query = self.search.text().lower()
        found = [n for n in self.root.files() if query in n.name.lower()]
        found.sort(key=lambda n: n.size, reverse=True)
        fill(self.largest, [(n, n.path, n.kind, core.human(n.size)) for n in found[:300]])

    def open_node(self, node):
        self.current = node
        self.path.setText(node.path)
        self.map.show_node(node)

    def go_up(self):
        if self.current and self.current.parent:
            self.open_node(self.current.parent)

    def pick(self, node):
        self.selected = node
        self.selection.setText(f"{node.name}  |  {core.human(node.size)}" if node else "Nothing selected")

    def pick_row(self):
        items = self.sender().selectedItems()
        self.pick(items[0].data(Qt.ItemDataRole.UserRole) if items else None)

    def reveal(self):
        if self.selected:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.selected.path)))

    def trash(self):
        node = self.selected
        if not node or self.busy():
            return
        if not confirm(self, "Move to trash", node.path, ok="Move", danger=True):
            return
        if not QFile(node.path).moveToTrash():
            self.toast("Could not move to trash", "error")
            return
        node.detach()
        walk = self.current
        while walk and walk is not node:
            walk = walk.parent
        if walk is node:
            self.current = node.parent
        self.groups = []
        self.waste.set_value("-")
        self.update_views()

    def export(self):
        if not self.root or self.busy():
            return
        target, _ = QFileDialog.getSaveFileName(self, "Export CSV", "spacelens.csv", "CSV (*.csv)")
        if target:
            root = self.root
            self.start(lambda ctx: core.export_csv(root, target), self.exported)

    def exported(self, *_):
        self.toast("CSV saved")

    def find_duplicates(self):
        if self.root and not self.busy():
            root = self.root
            self.start(lambda ctx: core.duplicates(root, ctx.check), self.found)

    def found(self, groups):
        self.groups = groups
        self.update_views()
        self.waste.set_value(core.human(sum(g[0].size * (len(g) - 1) for g in groups)))
        self.toast(f"Duplicate groups found: {len(groups)}")


def main():
    app = QApplication(sys.argv)
    theme.apply_theme(app)
    workers.install(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
