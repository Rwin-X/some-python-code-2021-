import pytest

from statforge.core.analysis import answer_key
from statforge.core.export import export

from statforge.core.generators import CATALOG, STYLES, generate, summarize, write_csv


@pytest.mark.parametrize("kind", CATALOG)
@pytest.mark.parametrize("style", STYLES)
def test_every_combination(kind, style, tmp_path):
    spec = CATALOG[kind]
    data = generate(kind, 100, [d for _, d in spec.params], style)
    assert {len(c) for c in data.values()} == {100}
    assert summarize(data[spec.measures[0]])["n"] > 0
    write_csv(tmp_path / "d.csv", data)


@pytest.mark.parametrize("kind", CATALOG)
@pytest.mark.parametrize("style", STYLES)
def test_answer_key_and_exports(kind, style, tmp_path):
    params = [d for _, d in CATALOG[kind].params]
    data = generate(kind, 100, params, style)
    report = answer_key(kind, data, params)
    assert "95% CI" in report and "Solution not available" not in report
    for name in ("d.json", "d.md", "d.csv"):
        export(str(tmp_path / name), data, report)
