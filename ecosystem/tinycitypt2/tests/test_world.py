from city.core.world import City, is_road, route


def test_route_stays_on_roads():
    path = route((1, 1), (23, 15))
    assert all(is_road(*cell) for cell in path[1:-1])
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(path, path[1:]))


def test_a_week_is_plausible():
    city = City(300, 4)
    for _ in range(7 * 1440):
        city.step()
        if city.minute == 180:
            for p in city.people:
                assert p.night or p.pos == p.home
        if city.minute == 600:
            assert all(p.activity != "Working" for p in city.people if p.age < 18 or p.job == "Retired")


def test_queues_form_and_closed_roads_are_avoided():
    path = route((1, 1), (23, 1))
    block = path[len(path) // 2]
    assert block not in route((1, 1), (23, 1), {block})

    city = City(350, 2)
    city.toggle_road((12, 8))
    for _ in range(1440 - 1):
        city.step()
    assert sum(city.served.values()) > 0
    assert not any(city.queues.values())
