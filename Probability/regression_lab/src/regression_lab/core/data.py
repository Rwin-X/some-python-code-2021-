"""Delimited text parsing. Invalid or missing cells become NaN."""
import csv
import numpy as np

MAX_ROWS = 100_000


def _number(cell):
    try:
        value = float(cell.strip())
    except ValueError:
        return np.nan
    return value if np.isfinite(value) else np.nan


def parse(text):
    lines = [ln for ln in text.lstrip("\ufeff").splitlines() if ln.strip()]
    if not lines:
        raise ValueError("No data.")
    if len(lines) > MAX_ROWS + 1:
        raise ValueError(f"Too many rows (limit {MAX_ROWS}).")
    delim = next((d for d in ("\t", ";", ",") if d in lines[0]), None)
    rows = list(csv.reader(lines, delimiter=delim)) if delim else [ln.split() for ln in lines]
    header = any(np.isnan(_number(c)) for c in rows[0])
    names = [c.strip() for c in rows[0]] if header else [f"x{i + 1}" for i in range(len(rows[0]))]
    if len(set(names)) != len(names):
        raise ValueError("Column names must be unique.")
    body = rows[1:] if header else rows
    for i, row in enumerate(body, 1):
        if len(row) != len(names):
            raise ValueError(f"Data row {i} has {len(row)} fields, expected {len(names)}.")
    if not body:
        raise ValueError("No data rows.")
    return names, np.array([[_number(c) for c in row] for row in body])
