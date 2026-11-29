# MatrixLab

A matrix workbench in PyQt6: editable matrices, 30+ operations, a live dashboard,
exact step-by-step Gauss-Jordan, and a 2D transformation viewer.

    pip install -r requirements.txt
    python -m matrixlab

## Layout

    matrixlab/core/   pure Python/NumPy logic, no Qt (ops, exact steps, analysis, transform)
    matrixlab/ui/     pyqt6-desktop-scaffold-v2 kit (tier M) plus app views
    tests/            core tests (plain pytest) and UI tests (pytest-qt, offscreen)

Run tests: `QT_QPA_PLATFORM=offscreen python -m pytest -q`

## Notes

- Operations run in a worker thread and can be cancelled; exact steps run in a worker process.
- Cells accept fractions (`1/3`), decimals and scientific notation. Editor limit: 100x100.
- Exact steps are limited to 12x12 (fraction growth).

## License

PyQt6 is GPLv3 or commercial. If you distribute this project, license it GPL-3.0,
or port it to PySide6 (LGPL).
