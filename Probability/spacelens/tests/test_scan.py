from spacelens.core import scan as core


def make(tmp_path):
    (tmp_path / "sub").mkdir()
    for name, data in (("a.txt", b"x" * 100), ("sub/b.txt", b"x" * 100), ("c.py", b"y" * 100), ("e", b"")):
        (tmp_path / name).write_bytes(data)
    return core.scan(str(tmp_path))


def test_sizes_and_detach(tmp_path):
    root = make(tmp_path)
    assert root.size == 300
    sub = next(n for n in root.children if n.name == "sub")
    sub.detach()
    assert root.size == 200


def test_duplicates_compare_content(tmp_path):
    groups = core.duplicates(make(tmp_path))
    assert [sorted(n.name for n in g) for g in groups] == [["a.txt", "b.txt"]]


def test_export(tmp_path):
    root = make(tmp_path)
    target = tmp_path / "out.csv"
    core.export_csv(root, target)
    assert len(target.read_text(encoding="utf-8-sig").splitlines()) == 5


def test_layout_covers_area(tmp_path):
    items = [n for n in make(tmp_path).children if n.size]
    cells = core.layout(items, 0, 0, 100, 50)
    assert round(sum(w * h for _, (_, _, w, h) in cells)) == 5000
