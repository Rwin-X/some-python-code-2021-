# Finance Toolkit | ابزار مالی

A minimal dark desktop calculator for project finance, built with PyQt6.
Every label is English with its Persian translation beside it. Results update live as you type.

![Revenue calculator](docs/screenshots/01-revenue.png)

## Calculators

| # | English | فارسی |
|---|---------|-------|
| 1 | Revenue | درآمد |
| 2 | Costs | هزینه‌ها |
| 3 | Profit & Loss | سود و زیان |
| 4 | Total Investment | کل سرمایه‌گذاری |
| 5 | Depreciation (straight-line, double-declining, sum-of-years) | استهلاک |
| 6 | Cash Flow | جریان نقدی |
| 7 | NPV | ارزش فعلی خالص |
| 8 | IRR | نرخ بازده داخلی |
| 9 | Payback Period (simple and discounted) | دوره بازگشت سرمایه |
| 10 | Break-Even Point | نقطه سربه‌سر |
| 11 | Loan & Interest (equal payments or equal principal) | وام و بهره |
| 12 | Tax (flat or progressive brackets) | مالیات |
| 13 | ROI | بازده سرمایه‌گذاری |
| 14 | Sensitivity Analysis | تحلیل حساسیت |

## Run

Python 3.10 or newer.

```bash
git clone <your-repo-url> finance-toolkit
cd finance-toolkit
pip install -r requirements.txt
python run.py
```

Other ways to start it:

```bash
python -m pip install -e .   # then run:  fintool
PYTHONPATH=src python -m fintool
```

## Using it

- Percent fields are typed as percent: `10` means 10%.
- Cash-flow lists are comma separated, year 0 first: `-1000, 300, 400, 500, 600`.
- Persian digits and separators are accepted: `۲۰٬۰۰۰`.
- Tax brackets use `from:rate` pairs: `0:10, 50000:20` (rate applies from that income upward).
- Invalid input shows a bilingual message instead of a result.

## Model assumptions

- Tax is zero when profit before tax is not positive. Losses are not carried forward.
- Cash Flow: net cash flow = EBIT - tax + depreciation. Salvage value is added untaxed in the last year.
- Double-declining depreciation is forced to land on salvage value in the final year.
- IRR scans from -90% upward for the first sign change, then bisects. It returns nothing when no root exists.
- Sensitivity uses a simple project model (straight-line depreciation of the investment, tax on positive EBIT).
  Each variable changes on its own, relative to its base value.

## Project layout

```
run.py                     start without installing
pyproject.toml
src/fintool/
  __main__.py              entry point (python -m fintool)
  core/finance.py          pure financial math, no Qt
  core/calculators.py      field specs, parsing, bilingual results, no Qt
  ui/                      theme, frameless window, widgets, generic calculator view
tests/
  test_core.py             math and parsing
  test_ui.py               offscreen UI behaviour
docs/screenshots/
```

Adding a calculator means adding a function to `core/finance.py` and one `Calculator(...)` entry in
`core/calculators.py`. The UI builds its form and result view from that entry.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

Tests run headless (offscreen Qt platform). Two tests in `tests/test_kit.py` are skipped because they cover
optional UI-kit modules this app does not use.

## More screenshots

| | |
|---|---|
| ![P&L](docs/screenshots/02-pnl.png) | ![Cash flow](docs/screenshots/03-cashflow.png) |
| ![NPV](docs/screenshots/04-npv.png) | ![IRR](docs/screenshots/05-irr.png) |
| ![Loan](docs/screenshots/06-loan.png) | ![Sensitivity](docs/screenshots/07-sensitivity.png) |

Input validation:

![Input error](docs/screenshots/08-input-error.png)

## License

No license file is included yet. PyQt6 is GPLv3 or commercial, so a public repository using it should
choose a GPL-3.0-compatible license (or switch to PySide6, which is LGPL). Add a `LICENSE` file before publishing.

## فارسی

ابزاری مینیمال و رومیزی برای محاسبات مالی پروژه. تمام برچسب‌ها انگلیسی‌اند و ترجمه‌ی فارسی کنارشان آمده است.
اجرا: `pip install -r requirements.txt` و سپس `python run.py`.
درصدها به‌صورت درصد وارد می‌شوند (۱۰ یعنی ۱۰٪) و ارقام فارسی هم پذیرفته می‌شوند.
