from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                             QPlainTextEdit, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from ..core.models import cost_table, little, schedule, solve, steps, wait_longer_than
from ..core.queueing import QueueSim
from .frameless import FramelessWindow
from .queue_view import Chart, QueueView

PRESETS = {"Bank": (40, 4.0, 3), "Hospital": (12, 18.0, 5), "Restaurant": (60, 2.5, 3)}
SPEEDS = {"Slow": 0.1, "Normal": 0.5, "Fast": 3.0}
ROWS = (("Average wait (min)", "wait"), ("Time in system (min)", "stay"), ("Line length", "length"),
        ("Staff utilization", "load"), ("Turned away", "blocked"), ("Gave up", "abandoned"))


def spin(value, low, high, decimal=False):
    box = QDoubleSpinBox() if decimal else QSpinBox()
    box.setRange(low, high)
    box.setValue(value)
    return box


def table(head, rows):
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in [head, *rows])
    return f"<table width='100%' cellpadding='4'>{body}</table>"


def show(key, result):
    if result is None:
        return "unbounded"
    value = result.get(key)
    if value is None:
        return "-"
    return f"{value:.1%}" if key in ("load", "blocked", "abandoned") else f"{value:.2f}"


def line(*items):
    layout = QHBoxLayout()
    layout.setSpacing(10)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(QLabel(item) if isinstance(item, str) else item)
    return layout


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("Queue Lab")
        self.resize(1180, 760)
        self.sim, self.checked = None, None
        self.preset, self.speed = QComboBox(), QComboBox()
        self.preset.addItems(list(PRESETS))
        self.speed.addItems(list(SPEEDS))
        self.speed.setCurrentText("Normal")
        self.rate, self.servers = spin(40, 1, 600), spin(3, 1, 40)
        self.service, self.target = spin(4, 0.5, 120, True), spin(5, 0.5, 120, True)
        self.cv, self.limit = spin(1, 0, 3, True), spin(0, 0, 200)
        self.patience = spin(0, 0, 240, True)
        self.cv.setSingleStep(0.25)
        self.play = QPushButton("Pause")
        verify, report = QPushButton("Run 100,000 customers"), QPushButton("Export report")

        tabs = QTabWidget()
        tabs.addTab(self.live_tab(), "Live")
        tabs.addTab(self.calculator_tab(), "Calculator")
        tabs.addTab(self.planner_tab(), "Planner")

        self.clock = QLabel()
        self.body_layout.setContentsMargins(14, 10, 14, 14)
        self.body_layout.setSpacing(10)
        self.body_layout.addLayout(line(self.preset, "Arrivals per hour", self.rate, "Service min",
                                        self.service, "Staff", self.servers, "Target wait", self.target, None))
        self.body_layout.addLayout(line("Service variability (CV)", self.cv, "Line limit (0 = none)", self.limit,
                                        "Patience min (0 = none)", self.patience, None, report))
        self.body_layout.addLayout(line(self.play, self.speed, self.clock, None, verify))
        self.body_layout.addWidget(tabs, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.play.clicked.connect(self.toggle)
        verify.clicked.connect(self.verify)
        report.clicked.connect(self.export)
        self.preset.currentTextChanged.connect(self.load_preset)
        for widget in (self.rate, self.service, self.servers, self.target, self.cv, self.limit, self.patience):
            widget.valueChanged.connect(self.restart)
        self.load_preset("Bank")
        self.timer.start(50)

    def live_tab(self):
        page = QWidget()
        row = QHBoxLayout(page)
        self.view, self.chart, self.table = QueueView(), Chart(), QLabel()
        side = QVBoxLayout()
        for widget in (self.table, QLabel("Line length over time"), self.chart):
            side.addWidget(widget)
        side.addStretch()
        self.table.setFixedWidth(380)
        self.chart.setFixedWidth(380)
        row.addWidget(self.view, 1)
        row.addLayout(side)
        return page

    def calculator_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.summary, self.worked = QLabel(), QPlainTextEdit()
        self.worked.setReadOnly(True)
        self.little_boxes = [spin(0, 0, 100000, True) for _ in range(3)]
        self.little_result = QLabel("Enter two values, leave one at zero")
        for box in self.little_boxes:
            box.valueChanged.connect(self.solve_little)
        layout.addWidget(self.summary)
        layout.addWidget(QLabel("Worked solution (unlimited line, nobody leaves)"))
        layout.addWidget(self.worked, 1)
        length, rate, time = self.little_boxes
        layout.addLayout(line("Little's law  L", length, "= rate", rate, "x  W (same time unit as rate)", time, self.little_result, None))
        return page

    def planner_tab(self):
        page = QWidget()
        layout = QHBoxLayout(page)
        self.staff_cost, self.wait_cost = spin(20, 0, 100000, True), spin(15, 0, 100000, True)
        self.hourly = QLineEdit("20, 30, 45, 60, 55, 40, 30, 20")
        self.costs, self.shifts = QLabel(), QLabel()
        for widget in (self.staff_cost, self.wait_cost):
            widget.valueChanged.connect(self.plan)
        self.hourly.textChanged.connect(self.plan)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.addLayout(line("Staff cost per hour", self.staff_cost, "Waiting cost per hour", self.wait_cost))
        left.addWidget(self.costs)
        left.addStretch()
        right.addWidget(QLabel("Arrivals for each hour of the day, separated by commas"))
        right.addWidget(self.hourly)
        right.addWidget(self.shifts)
        right.addStretch()
        layout.addLayout(left, 1)
        layout.addLayout(right, 1)
        return page

    def base(self):
        return self.rate.value(), self.service.value(), self.servers.value()

    def extras(self):
        return {"cv": self.cv.value(), "line_limit": self.limit.value(), "patience": self.patience.value()}

    def ideal(self):
        if self.patience.value():
            return {"model": "no closed form with impatient customers: use the simulation"}
        return solve(*self.base(), self.cv.value(), self.limit.value())

    def load_preset(self, name):
        for widget, value in zip((self.rate, self.service, self.servers), PRESETS[name]):
            widget.blockSignals(True)
            widget.setValue(value)
            widget.blockSignals(False)
        self.restart()

    def restart(self, *_):
        self.sim, self.checked = QueueSim(*self.base(), **self.extras()), None
        self.view.sim, self.view.target = self.sim, self.target.value()
        self.chart.values = []
        ideal = self.ideal()
        if ideal is None:
            text = "<b>Unstable:</b> the line grows without limit. Add staff."
        else:
            text = f"<b>Model:</b> {ideal['model']}"
            if self.limit.value() and self.cv.value() != 1:
                text += " - assumes CV = 1"
            if "wait" in ideal:
                text += table(["Measure", "Value"], [[n, show(k, ideal)] for n, k in ROWS[:5]]
                              + [["Chance of waiting", f"{ideal['must_wait']:.1%}"]])
                if ideal["model"] == "M/M/c (exact)":
                    tail = wait_longer_than(*self.base(), self.target.value())
                    text += f"Chance of waiting over {self.target.value():g} min: <b>{tail:.1%}</b>"
        self.summary.setText(text)
        self.worked.setPlainText("\n".join(steps(*self.base(), self.cv.value())))
        self.plan()
        self.refresh()

    def plan(self, *_):
        rows = cost_table(self.rate.value(), self.service.value(), self.cv.value(),
                          self.staff_cost.value(), self.wait_cost.value())
        best = min(rows, key=lambda r: r[2])[0]
        self.costs.setText(f"Cheapest staffing: <b>{best}</b>" + table(
            ["Staff", "Wait (min)", "Total cost per hour"],
            [[f"<b>{c}</b>" if c == best else c, f"{w:.2f}", f"{cost:,.1f}"] for c, w, cost in rows]))
        try:
            hourly = [float(x) for x in self.hourly.text().split(",") if x.strip()]
            if not hourly or len(hourly) > 24 or not all(0 <= x <= 600 for x in hourly):
                raise ValueError
        except ValueError:
            self.shifts.setText("Enter 1 to 24 numbers between 0 and 600.")
            return
        plan = schedule(hourly, self.service.value(), self.target.value(), self.cv.value())
        total, flat = sum(r[2] for r in plan), max(r[2] for r in plan) * len(plan)
        self.shifts.setText(f"Staff-hours: <b>{total}</b> (fixed peak staffing: {flat})"
                            + table(["Hour", "Arrivals", "Staff needed"], [[h, f"{r:g}", n] for h, r, n in plan]))

    def solve_little(self, *_):
        try:
            name, value = little(*[b.value() for b in self.little_boxes])
            self.little_result.setText(f"{name} = {value:.3f}")
        except ValueError as error:
            self.little_result.setText(str(error))

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
        else:
            self.timer.start(50)
        self.play.setText("Pause" if self.timer.isActive() else "Play")

    def tick(self):
        self.sim.advance(self.sim.time + SPEEDS[self.speed.currentText()])
        self.chart.values = [*self.chart.values, len(self.sim.queue)][-240:]
        self.refresh()

    def verify(self):
        long_run = QueueSim(*self.base(), **self.extras())
        long_run.advance(100_000 / long_run.rate)
        self.checked = long_run.stats()
        self.refresh()

    def results(self):
        columns = [("Live", self.sim.stats()), ("Theory", self.ideal())]
        if self.checked:
            columns.append(("Long run", self.checked))
        return (["Measure", *[n for n, _ in columns]],
                [[name, *[show(key, r) for _, r in columns]] for name, key in ROWS])

    def refresh(self):
        self.table.setText(table(*self.results()))
        minutes = int(self.sim.time)
        self.clock.setText(f"{minutes // 60:02d}:{minutes % 60:02d}   served {self.sim.started}"
                           f"   lost {self.sim.lost}   gave up {self.sim.abandoned}")
        self.view.update()
        self.chart.update()

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export report", "queue_report.html", "HTML (*.html)")
        if not path:
            return
        if not self.checked:
            self.verify()
        inputs = (f"Arrivals {self.rate.value()}/h, service {self.service.value():g} min, "
                  f"staff {self.servers.value()}, {self.extras()}")
        worked = self.worked.toPlainText().replace(">", "&gt;")
        html = (f"<meta charset='utf-8'><h1>Queue report</h1><p>{inputs}</p>{table(*self.results())}"
                f"<h2>Worked solution</h2><pre>{worked}</pre><h2>Cost</h2>{self.costs.text()}"
                f"<h2>Hourly staffing</h2>{self.shifts.text()}")
        try:
            Path(path).write_text(html, encoding="utf-8")
        except OSError as error:
            self.clock.setText(f"Export failed: {error}")
