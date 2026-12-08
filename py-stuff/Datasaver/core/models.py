"""Record model and persistent store. No Qt imports."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

FIELDS = ("title", "category", "content", "created_at")
DEFAULT_CATEGORY = "Uncategorized"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class Record:
    title: str
    category: str = DEFAULT_CATEGORY
    content: str = ""
    created_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, str]:
        return {name: getattr(self, name) for name in FIELDS}

    @classmethod
    def from_mapping(cls, data: dict) -> "Record | None":
        """Build a record from loosely keyed data (CSV row, XML node, ...).

        Keys are matched case-insensitively and missing fields get defaults.
        Returns None for rows that have neither a title nor content.
        """
        row = {str(k).strip().lower(): v for k, v in data.items() if k is not None}

        def text(key: str) -> str:
            value = row.get(key)
            return "" if value is None else str(value)

        title = text("title").strip()
        content = text("content")
        if not title and not content.strip():
            return None
        return cls(
            title=title or "Untitled",
            category=text("category").strip() or DEFAULT_CATEGORY,
            content=content,
            created_at=text("created_at").strip() or _now(),
        )


def group_by_category(records: list[Record]) -> list[tuple[str, list[Record]]]:
    """Group records by category (case-insensitive), sorted by name.

    The display name of a group is the spelling seen first.
    """
    groups: dict[str, tuple[str, list[Record]]] = {}
    for rec in records:
        key = rec.category.casefold()
        if key not in groups:
            groups[key] = (rec.category, [])
        groups[key][1].append(rec)
    return sorted(groups.values(), key=lambda item: item[0].casefold())


def category_counts(records: list[Record]) -> list[tuple[str, int]]:
    return [(name, len(items)) for name, items in group_by_category(records)]


def default_store_path() -> Path:
    base = os.environ.get("DATA_SAVER_HOME")
    root = Path(base) if base else Path.home() / ".data_saver"
    return root / "store.json"


class Store:
    """Autosave file holding the working set of records (JSON)."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else default_store_path()
        self.records: list[Record] = []

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            items = raw["records"] if isinstance(raw, dict) else raw
            loaded = [Record.from_mapping(item) for item in items]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            # Keep the unreadable file for manual recovery and start empty.
            try:
                self.path.replace(self.path.with_suffix(".corrupt"))
            except OSError:
                pass
            return
        self.records[:] = [r for r in loaded if r is not None]

    def save(self) -> None:
        """Atomic write: temp file in the same directory, then replace."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"version": 1, "records": [r.to_dict() for r in self.records]},
            ensure_ascii=False,
            indent=2,
        )
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
