import random
from collections import Counter

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout

from ..core.world import City
from .frameless import FramelessWindow
from .map_view import ACTIVITIES, PLACES, MapView, Sparkline

SPEEDS = {"Slow": 1, "Normal": 4, "Fast": 15}


def legend(colors):
    return "&nbsp;&nbsp; ".join(f'<span style="color:{c}">&#9632;</span> {n}' for n, c in colors.items())


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("Tiny City")
        self.resize(1180, 760)
        self.map = MapView()
        self.map.picked.connect(self.refresh)
        self.play = QPushButton("Pause")
        self.play.clicked.connect(self.toggle)
        self.speed, self.population = QComboBox(), QSpinBox()
        self.speed.addItems(list(SPEEDS))
        self.speed.setCurrentText("Normal")
        self.population.setRange(20, 350)
        self.population.setValue(150)
        traffic, create = QCheckBox("Traffic"), QPushButton("New city")
        traffic.toggled.connect(self.set_traffic)
        create.clicked.connect(self.new_city)
        self.clock = QLabel()
        self.clock.setObjectName("heading")

        self.body_layout.setContentsMargins(14, 10, 14, 12)
        self.body_layout.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(12)
        bar.addWidget(self.play)
        bar.addWidget(self.speed)
        bar.addWidget(self.clock)
        bar.addStretch()
        bar.addWidget(traffic)
        bar.addWidget(QLabel("Residents"))
        bar.addWidget(self.population)
        bar.addWidget(create)

        self.stats, self.info, self.chart = QLabel(), QLabel(), Sparkline()
        self.info.setWordWrap(True)
        side = QVBoxLayout()
        side.addWidget(self.stats)
        side.addWidget(QLabel("People on the road, last 24 hours"))
        side.addWidget(self.chart)
        self.services = QLabel()
        side.addWidget(self.services)
        side.addWidget(self.info)
        side.addStretch()
        for widget in (self.stats, self.chart, self.services, self.info):
            widget.setFixedWidth(270)
        side.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(self.map, 1)
        row.addLayout(side)

        self.body_layout.addLayout(bar)
        self.body_layout.addLayout(row, 1)
        self.body_layout.addWidget(QLabel(f"Buildings: {legend(PLACES)}<br>People: {legend(ACTIVITIES)}"))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.new_city()
        self.timer.start(100)

    def new_city(self):
        self.map.city = City(self.population.value(), random.randrange(1_000_000))
        self.map.person = self.map.place = None
        for _ in range(7 * 60):  # open the city at seven in the morning
            self.map.city.step()
        self.refresh()

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
        else:
            self.timer.start(100)
        self.play.setText("Pause" if self.timer.isActive() else "Play")

    def set_traffic(self, on):
        self.map.traffic = on
        self.map.update()

    def tick(self):
        for _ in range(SPEEDS[self.speed.currentText()]):
            self.map.city.step()
        self.refresh()

    def refresh(self, *_):
        city = self.map.city
        self.clock.setText(city.clock())
        counts = Counter(p.activity for p in city.people)
        self.stats.setText("<br>".join(f"{name}:  {counts[name]}" for name in ACTIVITIES))
        self.chart.values = city.history
        self.chart.update()
        self.info.setText(self.describe())
        self.services.setText(self.service_table())
        self.map.update()

    def service_table(self):
        city = self.map.city
        rows = []
        for kind in ("Hospital", "Cafe", "Shop"):
            cells = [c for c, k in city.places.items() if k == kind]
            served = sum(city.served[c] for c in cells)
            wait = sum(city.waited[c] for c in cells) / served if served else 0
            rows.append(f"<tr><td>{kind}</td><td>{sum(len(city.queues[c]) for c in cells)}</td>"
                        f"<td>{served}</td><td>{wait:.1f}</td>"
                        f"<td>{sum(city.gave_up[c] for c in cells)}</td></tr>")
        return ("<b>Queues today</b><table width='100%' cellpadding='2'><tr><td></td><td>Waiting</td>"
                f"<td>Served</td><td>Avg min</td><td>Left</td></tr>{''.join(rows)}</table>"
                f"Road delay: {city.delay} person-minutes<br>Closed roads: {len(city.closed)}"
                " (right-click a road)")

    def describe(self):
        city, p, place = self.map.city, self.map.person, self.map.place
        if p:
            plan = "<br>".join(f"{t // 60:02d}:{t % 60:02d}  {activity}" for t, (_, activity) in p.plan)
            work = city.places[p.work] if p.work else "None"
            return (f"<h3>{p.name}</h3>Age {p.age}, {p.job}<br>Workplace: {work}<br>"
                    f"Now: {p.activity}<br><br><b>Today</b><br>{plan}")
        if place:
            inside = [q for q in city.people if q.pos == place and not q.path]
            names = "<br>".join(f"{q.name}, {q.job}" for q in inside[:14])
            if place in city.queues:
                names = f"Counters: {city.counters(place)}, waiting: {len(city.queues[place])}<br><br>{names}"
            return f"<h3>{city.places[place]}</h3>{len(inside)} inside<br><br>{names}"
        return "Click a person or a building."
