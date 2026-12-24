from lab.core.models import little, minimum_staff, schedule, solve
from lab.core.queueing import QueueSim


def long_run(*args, **kwargs):
    sim = QueueSim(*args, seed=3, **kwargs)
    sim.advance(200_000 / sim.rate)
    return sim.stats()


def test_known_values():
    assert abs(solve(30, 1, 1)["wait"] - 1.0) < 1e-9
    assert abs(solve(30, 1, 1, cv=0)["wait"] - 0.5) < 1e-9
    assert solve(60, 1, 1) is None
    assert little(0, 4, 2) == ("L", 8)


def test_simulation_agrees_with_theory():
    for args, extra in (((40, 4, 3), {}), ((30, 1, 1), {"cv": 0}), ((60, 4, 3), {"line_limit": 5})):
        ideal, got = solve(*args, **extra), long_run(*args, **extra)
        assert abs(got["wait"] - ideal["wait"]) / ideal["wait"] < 0.08
        assert abs(got["blocked"] - ideal["blocked"]) < 0.02


def test_impatience_and_schedule():
    assert long_run(60, 4, 3, patience=5)["abandoned"] > 0
    assert [r[2] for r in schedule([0, 40], 4, 5)] == [0, minimum_staff(40, 4, 5)]
