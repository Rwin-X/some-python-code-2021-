from __future__ import annotations

import json
from pathlib import Path

from .generators import cell, write_csv


def export(path: str, data: dict, report: str) -> str:
    target = Path(path)
    suffix = target.suffix.lower()
    if suffix == ".json":
        rows = [{k: None if cell(x) == "" else x.item() if hasattr(x, "item") else x
                 for k, x in zip(data, row)} for row in zip(*data.values())]
        target.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    elif suffix == ".md":
        table = ["| " + " | ".join(data) + " |", "|" + "---|" * len(data)]
        table += ["| " + " | ".join(map(cell, row)) + " |" for row in zip(*data.values())]
        exercise = report.splitlines()[0]
        target.write_text("\n".join(["# Exercise sheet", "", exercise, "", *table, "", "## Answer key", "",
                                     "```", report, "```", ""]), encoding="utf-8")
    else:
        write_csv(str(target), data)
    return target.name
