import csv
import hashlib
import os
from dataclasses import dataclass, field

TYPES = {
    "Video": "mp4 mkv avi mov webm",
    "Audio": "mp3 wav flac ogg m4a",
    "Images": "jpg jpeg png gif webp bmp svg psd",
    "Documents": "pdf doc docx ppt pptx xls xlsx txt md",
    "Archives": "zip rar 7z tar gz iso",
    "Code": "py js ts c cpp h java html css json",
    "Programs": "exe msi dll so bin apk deb",
}
EXT = {e: kind for kind, exts in TYPES.items() for e in exts.split()}


@dataclass(eq=False)
class Node:
    name: str
    path: str
    is_dir: bool = False
    size: int = 0
    parent: "Node | None" = None
    children: list = field(default_factory=list)

    @property
    def kind(self):
        if self.is_dir:
            return "Folder"
        return EXT.get(self.name.rsplit(".", 1)[-1].lower(), "Other")

    def files(self):
        stack = [self]
        while stack:
            node = stack.pop()
            if node.is_dir:
                stack.extend(node.children)
            else:
                yield node

    def detach(self):
        parent = self.parent
        parent.children.remove(self)
        while parent:
            parent.size -= self.size
            parent = parent.parent


def human(size):
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def scan(path, tick=lambda count: None):
    root = Node(os.path.basename(path) or path, path, True)
    stack, order, count = [root], [root], 0
    while stack:
        node = stack.pop()
        try:
            with os.scandir(node.path) as entries:
                for entry in entries:
                    if entry.is_symlink() or getattr(entry, "is_junction", bool)():
                        continue
                    try:
                        is_dir = entry.is_dir()
                        size = 0 if is_dir else entry.stat().st_size
                    except OSError:
                        continue
                    child = Node(entry.name, entry.path, is_dir, size, node)
                    node.children.append(child)
                    if is_dir:
                        stack.append(child)
                        order.append(child)
                    count += 1
                    if count % 500 == 0:
                        tick(count)
        except OSError:
            continue
    for node in reversed(order):
        node.size = sum(c.size for c in node.children)
        node.children.sort(key=lambda c: c.size, reverse=True)
    return root


def _digest(path, limit=None):
    h = hashlib.blake2b()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
            if limit:
                break
    return h.digest()


def duplicates(root, tick=lambda: None):
    groups = [list(root.files())]
    for key in (lambda n: n.size, lambda n: _digest(n.path, 1), lambda n: _digest(n.path)):
        narrowed = []
        for group in groups:
            buckets = {}
            for node in group:
                tick()
                if not node.size:
                    continue
                try:
                    buckets.setdefault(key(node), []).append(node)
                except OSError:
                    pass
            narrowed += [b for b in buckets.values() if len(b) > 1]
        groups = narrowed
    return sorted(groups, key=lambda g: g[0].size * (len(g) - 1), reverse=True)


def export_csv(root, target):
    with open(target, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["path", "type", "bytes"])
        for node in sorted(root.files(), key=lambda n: n.size, reverse=True):
            writer.writerow([node.path, node.kind, node.size])


def layout(items, x, y, w, h):
    """Balanced binary treemap: returns [(node, (x, y, w, h))]."""
    if not items:
        return []
    if len(items) == 1:
        return [(items[0], (x, y, w, h))]
    total, run, cut = sum(i.size for i in items), 0, 0
    while cut < len(items) - 1 and run < total / 2:
        run += items[cut].size
        cut += 1
    r = run / total
    if w >= h:
        return layout(items[:cut], x, y, w * r, h) + layout(items[cut:], x + w * r, y, w * (1 - r), h)
    return layout(items[:cut], x, y, w, h * r) + layout(items[cut:], x, y + h * r, w, h * (1 - r))
