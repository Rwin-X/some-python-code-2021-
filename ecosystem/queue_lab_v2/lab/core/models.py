"""Analytic queue calculators. Rates are per hour, times are minutes."""
from math import exp


def erlang_c(offered, servers):
    blocking = 1.0
    for k in range(1, servers + 1):
        blocking = offered * blocking / (k + offered * blocking)
    return blocking / (1 - offered / servers * (1 - blocking))


def solve(per_hour, service, servers, cv=1.0, line_limit=0):
    """M/M/c, M/G/c approximation, or exact M/M/c/K. None means unstable."""
    rate = per_hour / 60
    offered = rate * service
    if line_limit:
        terms = [1.0]
        for n in range(1, servers + line_limit + 1):
            terms.append(terms[-1] * offered / min(n, servers))
            if terms[-1] > 1e100:
                terms = [t / 1e100 for t in terms]
        total = sum(terms)
        p = [t / total for t in terms]
        admitted = rate * (1 - p[-1])
        length = sum((n - servers) * p[n] for n in range(servers + 1, len(p)))
        wait = length / admitted
        return {"wait": wait, "stay": wait + service, "length": length, "load": admitted * service / servers,
                "blocked": p[-1], "must_wait": sum(p[servers:-1]) / (1 - p[-1]), "model": "M/M/c/K (exact)"}
    load = offered / servers
    if load >= 1:
        return None
    waiting = erlang_c(offered, servers)
    wait = waiting / (servers / service - rate) * (1 + cv ** 2) / 2  # Allen-Cunneen
    exact = cv == 1 or servers == 1
    name = "M/M/c" if cv == 1 else "M/G/1" if servers == 1 else "M/G/c"
    return {"wait": wait, "stay": wait + service, "length": rate * wait, "load": load, "blocked": 0.0,
            "must_wait": waiting, "model": f"{name} ({'exact' if exact else 'approximation'})"}


def wait_longer_than(per_hour, service, servers, minutes):
    """Probability of waiting more than the given time (M/M/c only)."""
    rate = per_hour / 60
    return erlang_c(rate * service, servers) * exp(-(servers / service - rate) * minutes)


def steps(per_hour, service, servers, cv):
    """Worked solution, one line per step."""
    mu, offered = 60 / service, per_hour * service / 60
    load = offered / servers
    lines = [f"Service rate     mu  = 60 / {service:g} = {mu:.3f} per hour",
             f"Offered load     a   = lambda / mu = {per_hour:g} / {mu:.3f} = {offered:.3f} Erlang",
             f"Utilization      rho = a / c = {offered:.3f} / {servers} = {load:.3f}"]
    if load >= 1:
        return [*lines, f"rho >= 1: unstable. At least {int(offered) + 1} staff are needed."]
    waiting = erlang_c(offered, servers)
    wq = waiting / (servers * mu - per_hour) * (1 + cv ** 2) / 2
    return [*lines,
            f"Chance of waiting  C(c, a) = {waiting:.4f}   (Erlang C)",
            f"Wait in line     Wq  = C / (c*mu - lambda) * (1 + CV^2) / 2 = {wq * 60:.3f} min",
            f"Time in system   W   = Wq + 1/mu = {wq * 60 + service:.3f} min",
            f"Line length      Lq  = lambda * Wq = {per_hour * wq:.3f}   (Little's law)",
            f"In system        L   = lambda * W = {per_hour * (wq + 1 / mu):.3f}"]


def little(length, rate, time):
    """Solve L = rate * time for the single value left at zero."""
    if [length, rate, time].count(0) != 1:
        raise ValueError("Leave exactly one value at zero")
    if not length:
        return "L", rate * time
    if not rate:
        return "rate", length / time
    return "W", length / rate


def minimum_staff(per_hour, service, target, cv=1.0):
    servers = int(per_hour * service / 60) + 1
    while solve(per_hour, service, servers, cv)["wait"] > target:
        servers += 1
    return servers


def cost_table(per_hour, service, cv, staff_cost, wait_cost):
    """Hourly cost of staff plus customers' waiting, for nine staffing levels."""
    first = int(per_hour * service / 60) + 1
    rows = []
    for c in range(first, first + 9):
        result = solve(per_hour, service, c, cv)
        rows.append((c, result["wait"], c * staff_cost + result["length"] * wait_cost))
    return rows


def schedule(hourly, service, target, cv=1.0):
    return [(hour, rate, minimum_staff(rate, service, target, cv) if rate else 0)
            for hour, rate in enumerate(hourly, 1)]
