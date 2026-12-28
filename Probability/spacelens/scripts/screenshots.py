"""Render README screenshots from generated demo data."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PyQt6.QtWidgets import QApplication

from spacelens.core import scan as core
from spacelens.ui import theme
from spacelens.ui.main_window import PAGES, MainWindow
from spacelens.ui.widgets import SidebarNav

FILES = {"Videos/holiday.mp4": 420, "Videos/lecture.mkv": 310, "Videos/clip.mov": 95,
         "Photos/raw.psd": 180, "Photos/trip.jpg": 24, "Backup/trip.jpg": 24,
         "Music/album.flac": 140, "Downloads/linux.iso": 380, "Downloads/setup.exe": 90,
         "Backup/setup.exe": 90, "Projects/data.json": 45, "Documents/thesis.pdf": 32}

app = QApplication([])
theme.apply_theme(app)
with tempfile.TemporaryDirectory() as tmp:
    demo = Path(tmp) / "Demo"
    for name, megabytes in FILES.items():
        path = demo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as handle:
            handle.truncate(megabytes * 1024 * 1024)
    window = MainWindow()
    window.resize(1100, 720)
    window.show()
    window.loaded(core.scan(str(demo)))
    window.groups = core.duplicates(window.root)
    window.update_views()
    window.waste.set_value(core.human(sum(g[0].size * (len(g) - 1) for g in window.groups)))
    nav = window.findChild(SidebarNav)
    for key in PAGES:
        nav.set_current(key)
        app.processEvents()
        window.grab().save(str(ROOT / "docs" / "screenshots" / f"{key}.png"))
