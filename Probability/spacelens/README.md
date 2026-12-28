
# SpaceLens

A dark, minimal desktop disk space analyzer built with Python and PyQt6. See what fills a folder, find duplicates and clean up safely.

![Treemap view](docs/screenshots/map.png)

## Features

- Interactive treemap with drill-down navigation
- 300 largest files with name filter
- Size breakdown by file type
- Duplicate finder based on file content (size, then partial hash, then full BLAKE2b)
- Move to trash with confirmation, open file location, CSV export
- Background scanning with cancel; symlinks are skipped

## Screenshots

| Largest files | File types |
|---|---|
| ![Largest](docs/screenshots/largest.png) | ![Types](docs/screenshots/types.png) |

![Duplicates](docs/screenshots/duplicates.png)

## Install and run

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install .
spacelens                      # or: python run.py
```

## Development

```bash
pip install -e . pytest pytest-qt
QT_QPA_PLATFORM=offscreen python -m pytest
python scripts/screenshots.py  # regenerate the images above
```

`spacelens/core` is plain Python with no Qt imports; `spacelens/ui` holds the interface.

## Notes

- Sizes are logical file sizes, not allocated disk blocks.
- Hard links are reported as duplicates, although removing one frees no space.
- Review duplicates before deleting: identical content does not mean a file is unneeded.

## License

[GPL-3.0](LICENSE)
