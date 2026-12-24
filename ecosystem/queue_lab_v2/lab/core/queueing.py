"""Event-driven single-line, multi-server queue simulation (no Qt). Times are minutes."""
import random
from collections import deque

from .models import solve


class QueueSim:
    def __init__(self, per_hour, service_minutes, servers, seed=1, cv=1.0, line_limit=0, patience=0.0):
        self.rate, self.service = per_hour / 60, service_minutes
        self.cv, self.limit, self.patience = cv, line_limit, patience
        self.arrivals, self.work, self.moods = (random.Random(f"{k}{seed}") for k in "asp")
        self.time = 0.0
        self.busy = [None] * servers
        self.queue = deque()  # (arrived, gives_up_at)
        self.next_arrival = self.arrivals.expovariate(self.rate)
        self.arrived = self.started = self.longest = self.lost = self.abandoned = 0
        self.total_wait = self.total_stay = self.queue_area = self.busy_area = 0.0

    def duration(self):
        if self.cv == 0:
            return self.service
        shape = 1 / self.cv ** 2
        return self.work.gammavariate(shape, self.service / shape)

    def _elapse(self, until):
        span = until - self.time
        self.queue_area += len(self.queue) * span
        self.busy_area += sum(f is not None for f in self.busy) * span
        self.time = until

    def advance(self, until):
        never = float("inf")
        while True:
            finish, index = min(((f, i) for i, f in enumerate(self.busy) if f is not None),
                                default=(never, None))
            quit_at = min((q[1] for q in self.queue), default=never) if self.patience else never
            moment = min(self.next_arrival, finish, quit_at)
            if moment > until:
                break
            self._elapse(moment)
            if moment == quit_at:
                self.queue.remove(min(self.queue, key=lambda q: q[1]))
                self.abandoned += 1
            elif moment == self.next_arrival:
                self.arrived += 1
                self.next_arrival += self.arrivals.expovariate(self.rate)
                if self.limit and len(self.queue) >= self.limit and None not in self.busy:
                    self.lost += 1
                else:
                    limit = moment + self.moods.expovariate(1 / self.patience) if self.patience else never
                    self.queue.append((moment, limit))
            else:
                self.busy[index] = None
            for i, current in enumerate(self.busy):
                if current is None and self.queue:
                    wait = moment - self.queue.popleft()[0]
                    length = self.duration()
                    self.busy[i] = moment + length
                    self.started += 1
                    self.total_wait += wait
                    self.total_stay += wait + length
            self.longest = max(self.longest, len(self.queue))
        self._elapse(until)

    def stats(self):
        served, time, arrived = self.started or 1, self.time or 1, self.arrived or 1
        return {"wait": self.total_wait / served, "stay": self.total_stay / served,
                "length": self.queue_area / time, "load": self.busy_area / time / len(self.busy),
                "blocked": self.lost / arrived, "abandoned": self.abandoned / arrived}
