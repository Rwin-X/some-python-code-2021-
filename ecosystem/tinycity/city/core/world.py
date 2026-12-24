"""Small city model: map, households, daily plans and movement (no Qt)."""
import random
from collections import deque

W, H = 25, 17
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
LANDMARKS = {"Hospital": 1, "School": 1, "University": 1, "Office": 4, "Shop": 4, "Cafe": 3, "Park": 3}
FIRST = "Arash Sara Kian Negar Liam Emma Noah Mia Omid Tara Lucas Nora Reza Lina Adam Julia Sam Hana".split()
LAST = "Karimi Carter Rahimi Hayes Moradi Turner Ahmadi Fischer Walker Jafari Reed Novak Sadeghi Brooks".split()
JOBS = {"Office worker": ("Office", 40), "Teacher": ("School", 10), "Nurse": ("Hospital", 8),
        "Doctor": ("Hospital", 5), "Shop assistant": ("Shop", 17), "Barista": ("Cafe", 8)}


def is_road(x, y):
    return x % 4 == 0 or y % 4 == 0


def door(cell):
    x, y = cell
    if x % 4 != 2:
        return (x - 1 if x % 4 == 1 else x + 1, y)
    return (x, y - 1 if y % 4 == 1 else y + 1)


def route(start, end):
    """Shortest walk between two buildings along the roads."""
    a, b = door(start), door(end)
    came, queue = {a: None}, deque([a])
    while b not in came:
        x, y = queue.popleft()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in came and 0 <= n[0] < W and 0 <= n[1] < H and is_road(*n):
                came[n] = (x, y)
                queue.append(n)
    path = [end]
    while b is not None:
        path.append(b)
        b = came[b]
    return [start, *reversed(path)]


class Person:
    def __init__(self, pid, name, age, job, home, work, night=False):
        self.id, self.name, self.age, self.job = pid, name, age, job
        self.home, self.work, self.night = home, work, night
        self.cell = work if night else home
        self.activity = "Working" if night else "Sleeping"
        self.pos, self.path, self.plan, self.next_activity = self.cell, [], [], ""


class City:
    def __init__(self, population=150, seed=1):
        self.r = random.Random(seed)
        plots = [(x, y) for x in range(W) for y in range(H)
                 if not is_road(x, y) and not (x % 4 == 2 and y % 4 == 2)]
        self.r.shuffle(plots)
        self.places = {}
        for kind, count in LANDMARKS.items():
            for _ in range(count):
                self.places[plots.pop()] = kind
        self.people = []
        while len(self.people) < population and plots:
            self.add_household(plots.pop(), population - len(self.people))
        self.day, self.minute, self.history = 0, 0, []
        self.make_plans()

    def find(self, kind, near=None):
        cells = [c for c, k in self.places.items() if k == kind]
        if near:
            return min(cells, key=lambda c: abs(c[0] - near[0]) + abs(c[1] - near[1]))
        return self.r.choice(cells)

    def add_household(self, home, room):
        r = self.r
        self.places[home] = "Home"
        last = r.choice(LAST)
        kind = r.choices(["family", "single", "retired", "students"], [50, 25, 13, 12])[0]
        if kind == "family":
            parent = r.randint(30, 52)
            ages = [parent, parent + r.randint(-2, 3)]
            ages += [r.randint(7, min(17, parent - 23)) if parent >= 30 else 7 for _ in range(r.randint(1, 2))]
        elif kind == "single":
            ages = [r.randint(23, 64)]
        elif kind == "retired":
            age = r.randint(67, 82)
            ages = [age, age + r.randint(-2, 3)]
        else:
            ages = [r.randint(18, 23), r.randint(18, 23)]
        names = r.sample(FIRST, len(ages))
        for name, age in zip(names[:room], ages):
            night = False
            if age < 18:
                job, work = "Pupil", self.find("School")
            elif kind == "students":
                job, work = "Student", self.find("University")
            elif age >= 65:
                job, work = "Retired", None
            else:
                allowed = [j for j in JOBS if j != "Doctor" or age >= 28]
                job = r.choices(allowed, [JOBS[j][1] for j in allowed])[0]
                place = JOBS[job][0]
                work = self.find(place)
                night = job == "Nurse" and r.random() < 0.4
            self.people.append(Person(len(self.people), f"{name} {last}", age, job, home, work, night))

    def make_plans(self):
        weekend = self.day % 7 >= 5
        for p in self.people:
            r = self.r
            plan = {}

            def go(time, cell, activity):
                plan[time] = (cell, activity)

            off = weekend and p.job in ("Office worker", "Teacher", "Pupil", "Student")
            if p.job in ("Nurse", "Doctor", "Shop assistant", "Barista"):
                off = (self.day + p.id) % 7 >= 5
            if p.night:
                go(7 * 60 + 5, p.home, "Sleeping")
                if not off:
                    go(18 * 60 + 30, p.work, "Working")
            elif p.work and not off:
                start, end = {"Pupil": (450, 840), "Teacher": (430, 900), "Barista": (400, 960),
                              "Shop assistant": (525, 1080)}.get(p.job, (495, 1020))
                start += r.randint(-20, 15)
                go(start, p.work, "Studying" if p.job in ("Pupil", "Student") else "Working")
                end += r.randint(0, 30)
                if p.job in ("Office worker", "Student") and r.random() < 0.35:
                    go(720 + r.randint(0, 20), self.find("Cafe", p.work), "Lunch")
                    go(785, p.work, "Working" if p.job == "Office worker" else "Studying")
                if p.age >= 18 and end <= 1080 and r.random() < 0.4:
                    kind = r.choice(["Shop", "Cafe", "Park"])
                    go(end, self.find(kind, p.home), "Leisure")
                    end += r.randint(50, 90)
                go(end, p.home, "At home")
            elif r.random() < 0.65:
                leave = r.randint(600, 960)
                go(leave, self.find(r.choice(["Park", "Shop", "Cafe"]), p.home), "Leisure")
                go(leave + r.randint(45, 120), p.home, "At home")
            if not p.night:
                go(r.randint(1300, 1410), p.home, "Sleeping")
                go(r.randint(360, 405), p.home, "At home")
            p.plan = sorted(plan.items())

    def step(self):
        """Advance the city by one minute."""
        self.minute += 1
        if self.minute == 1440:
            self.day, self.minute = self.day + 1, 0
            self.make_plans()
        for p in self.people:
            for time, (cell, activity) in p.plan:
                if time == self.minute:
                    if cell != p.cell:
                        p.path = route(p.cell, cell)[1:]
                        p.cell, p.next_activity, p.activity = cell, activity, "Commuting"
                    elif p.path:
                        p.next_activity = activity
                    else:
                        p.activity = activity
            if p.path:
                p.pos = p.path.pop(0)
                if not p.path:
                    p.activity = p.next_activity
        if self.minute % 10 == 0:
            self.history = [*self.history, sum(p.activity == "Commuting" for p in self.people)][-144:]

    def clock(self):
        return f"Day {self.day + 1}  {DAYS[self.day % 7]}  {self.minute // 60:02d}:{self.minute % 60:02d}"
