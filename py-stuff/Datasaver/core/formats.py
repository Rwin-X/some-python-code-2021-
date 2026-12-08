"""Format registry. Every writer/reader takes a Path and a list of Records.

To add a format: write a writer (and optionally a reader), then add one
Format(...) entry to FORMATS. The UI picks it up automatically.
"""
from __future__ import annotations

import csv
import html
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from contextlib import closing
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Callable, Iterable, Optional

from .models import FIELDS, Record, group_by_category

Writer = Callable[[Path, list[Record]], None]
Reader = Callable[[Path], list[Record]]

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


@dataclass(frozen=True)
class Format:
    key: str
    label: str
    extensions: tuple[str, ...]
    writer: Writer
    reader: Optional[Reader] = None

    @property
    def primary(self) -> str:
        return self.extensions[0]

    @property
    def filter(self) -> str:
        """File dialog filter entry."""
        patterns = " ".join("*" + ext for ext in self.extensions)
        return f"{self.label} ({patterns})"


def _build(items: Iterable) -> list[Record]:
    records = (Record.from_mapping(i) for i in items if isinstance(i, dict))
    return [r for r in records if r is not None]


def _strip_control(text: str) -> str:
    """XML and XLSX cannot represent most C0 control characters."""
    return _CONTROL_CHARS.sub("", text)


# --- JSON ---------------------------------------------------------------

def write_json(path: Path, records: list[Record]) -> None:
    payload = {"version": 1, "records": [r.to_dict() for r in records]}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path: Path) -> list[Record]:
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    items = raw.get("records") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError("Unrecognized JSON structure: expected a list or a 'records' list.")
    return _build(items)


# --- CSV / TSV ----------------------------------------------------------

def write_delimited(delimiter: str, path: Path, records: list[Record]) -> None:
    # utf-8-sig so Excel detects the encoding (matters for non-Latin text).
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=delimiter)
        writer.writerow(FIELDS)
        for rec in records:
            writer.writerow([getattr(rec, name) for name in FIELDS])


def read_delimited(delimiter: str, path: Path) -> list[Record]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return _build(csv.DictReader(fh, delimiter=delimiter))


# --- XLSX (optional dependency: openpyxl) -------------------------------

def _openpyxl():
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("XLSX support requires openpyxl: pip install openpyxl") from exc
    return openpyxl


def write_xlsx(path: Path, records: list[Record]) -> None:
    openpyxl = _openpyxl()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Records"
    ws.append(list(FIELDS))
    for row, rec in enumerate(records, start=2):
        for col, name in enumerate(FIELDS, start=1):
            cell = ws.cell(row=row, column=col, value=_strip_control(getattr(rec, name)))
            if cell.data_type == "f":  # keep text starting with "=" as text
                cell.data_type = "s"
    wb.save(path)


def read_xlsx(path: Path) -> list[Record]:
    openpyxl = _openpyxl()
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = wb.active.iter_rows(values_only=True)
        header = next(rows, None)
        if not header:
            return []
        names = ["" if h is None else str(h) for h in header]
        return _build(dict(zip(names, row)) for row in rows)
    finally:
        wb.close()


# --- XML ----------------------------------------------------------------

def write_xml(path: Path, records: list[Record]) -> None:
    root = ET.Element("records")
    for rec in records:
        node = ET.SubElement(root, "record")
        for name in FIELDS:
            ET.SubElement(node, name).text = _strip_control(getattr(rec, name))
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(path, encoding="utf-8", xml_declaration=True)


def read_xml(path: Path) -> list[Record]:
    root = ET.parse(path).getroot()
    return _build({child.tag: child.text or "" for child in node} for node in root.iter("record"))


# --- SQLite -------------------------------------------------------------

_CREATE_SQL = (
    "CREATE TABLE records ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "title TEXT NOT NULL, category TEXT NOT NULL, "
    "content TEXT NOT NULL, created_at TEXT NOT NULL)"
)


def write_sqlite(path: Path, records: list[Record]) -> None:
    # Replaces only the "records" table; fails on files that are not databases.
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("DROP TABLE IF EXISTS records")
        conn.execute(_CREATE_SQL)
        conn.executemany(
            "INSERT INTO records (title, category, content, created_at) VALUES (?, ?, ?, ?)",
            [tuple(getattr(rec, name) for name in FIELDS) for rec in records],
        )
        conn.commit()


def read_sqlite(path: Path) -> list[Record]:
    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT title, category, content, created_at FROM records ORDER BY id")
        return _build(dict(row) for row in rows)


# --- Markdown / HTML (write only) ---------------------------------------

def _md(text: str) -> str:
    return text.replace("|", "\\|").replace("\r\n", "\n").replace("\n", "<br>")


def write_markdown(path: Path, records: list[Record]) -> None:
    lines = ["# Data export", ""]
    for name, items in group_by_category(records):
        lines += [f"## {_md(name)} ({len(items)})", "", "| Title | Content | Created |", "| --- | --- | --- |"]
        lines += [f"| {_md(r.title)} | {_md(r.content)} | {_md(r.created_at)} |" for r in items]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


_HTML_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="color-scheme" content="light dark">
<title>Data export</title>
<style>
body { font-family: system-ui, sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
table { border-collapse: collapse; width: 100%; margin-bottom: 2rem; }
th, td { border: 1px solid #8884; padding: .4rem .6rem; text-align: start; vertical-align: top; }
th { background: #8882; }
</style>
</head>
<body>
<h1>Data export</h1>
"""


def _h(text: str) -> str:
    return html.escape(text).replace("\r\n", "\n").replace("\n", "<br>")


def write_html(path: Path, records: list[Record]) -> None:
    parts = [_HTML_HEAD]
    for name, items in group_by_category(records):
        parts.append(f"<h2>{_h(name)} ({len(items)})</h2>\n<table>\n")
        parts.append("<tr><th>Title</th><th>Content</th><th>Created</th></tr>\n")
        for r in items:
            # dir="auto" lets right-to-left text (e.g. Persian) render correctly.
            parts.append(
                f'<tr><td dir="auto">{_h(r.title)}</td><td dir="auto">{_h(r.content)}</td>'
                f"<td>{_h(r.created_at)}</td></tr>\n"
            )
        parts.append("</table>\n")
    parts.append("</body>\n</html>\n")
    path.write_text("".join(parts), encoding="utf-8")


# --- Registry -----------------------------------------------------------

FORMATS: tuple[Format, ...] = (
    Format("json", "JSON", (".json",), write_json, read_json),
    Format("csv", "CSV", (".csv",), partial(write_delimited, ","), partial(read_delimited, ",")),
    Format("tsv", "TSV", (".tsv",), partial(write_delimited, "\t"), partial(read_delimited, "\t")),
    Format("xlsx", "Excel", (".xlsx",), write_xlsx, read_xlsx),
    Format("xml", "XML", (".xml",), write_xml, read_xml),
    Format("sqlite", "SQLite", (".sqlite", ".db", ".sqlite3"), write_sqlite, read_sqlite),
    Format("markdown", "Markdown", (".md",), write_markdown),
    Format("html", "HTML", (".html", ".htm"), write_html),
)


def format_for_path(path: str | Path) -> Optional[Format]:
    suffix = Path(path).suffix.lower()
    for fmt in FORMATS:
        if suffix in fmt.extensions:
            return fmt
    return None


def export_records(path: str | Path, records: list[Record], fmt: Format) -> int:
    fmt.writer(Path(path), list(records))
    return len(records)


def import_records(path: str | Path) -> list[Record]:
    fmt = format_for_path(path)
    if fmt is None or fmt.reader is None:
        raise ValueError(f"Unsupported file type for import: '{Path(path).suffix or path}'")
    return fmt.reader(Path(path))
