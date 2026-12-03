"""Calculator definitions: fields, parsing, and result building. No Qt imports.

Every user-facing string is a (English, Persian) pair. Percent fields are typed in percent and
reach compute() as fractions.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from . import finance as fin
from .finance import FinanceError

Pair = tuple[str, str]

# Parsing ------------------------------------------------------------------------------------

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize(text: str) -> str:
    """Latin digits, ASCII minus and decimal point; strips percent signs."""
    t = text.translate(_DIGITS)
    for src, dst in (("٫", "."), ("−", "-"), ("–", "-"), ("٪", ""), ("%", ""), ("،", ",")):
        t = t.replace(src, dst)
    return t.strip()


def parse_number(text: str) -> float:
    t = normalize(text).replace("٬", "").replace(",", "").replace(" ", "")
    return float(t)


def parse_series(text: str) -> list[float]:
    parts = [p for p in re.split(r"[,;\s]+", normalize(text)) if p]
    return [float(p) for p in parts]


def parse_brackets(text: str) -> list[tuple[float, float]]:
    """'0:10, 50000:20' -> [(0, 0.10), (50000, 0.20)]."""
    out = []
    for item in re.split(r"[,;\n]+", normalize(text)):
        item = item.strip()
        if not item:
            continue
        low, rate = item.split(":")
        out.append((float(low.replace(" ", "")), float(rate) / 100))
    return out


# Specs --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Field:
    key: str
    en: str
    fa: str
    default: str = ""
    kind: str = "number"  # number | int | percent | series | brackets | choice
    choices: tuple[tuple[str, str, str], ...] = ()  # (value, English, Persian)
    optional: bool = False  # empty input means zero (or no brackets)


@dataclass
class Metric:
    en: str
    fa: str
    value: str
    tone: str = ""  # "" | "good" | "bad"


@dataclass
class Result:
    metrics: list[Metric]
    headers: list[Pair] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    note: Pair | None = None


@dataclass(frozen=True)
class Calculator:
    key: str
    en: str
    fa: str
    fields: tuple[Field, ...]
    compute: Callable[[dict], Result]


def parse_values(fields: tuple[Field, ...], raw: dict[str, str]) -> dict:
    """Convert raw text into typed values. Raises FinanceError naming the offending field."""
    values: dict = {}
    for f in fields:
        text = raw.get(f.key, "").strip()
        if f.kind == "choice":
            values[f.key] = text or f.choices[0][0]
            continue
        if not text:
            if f.optional:
                values[f.key] = [] if f.kind in ("brackets", "series") else 0.0
                continue
            raise FinanceError(f"{f.en}: value is required", f"{f.fa}: مقدار را وارد کنید")
        try:
            if f.kind == "series":
                values[f.key] = parse_series(text)
            elif f.kind == "brackets":
                values[f.key] = parse_brackets(text)
            else:
                number = parse_number(text)
                if f.kind == "int":
                    if number != int(number):
                        raise ValueError
                    number = int(number)
                elif f.kind == "percent":
                    number /= 100
                values[f.key] = number
        except (ValueError, OverflowError):
            hint_en = {"int": "enter a whole number", "series": "enter numbers separated by commas",
                       "brackets": "use from:rate pairs, for example 0:10, 50000:20"}.get(f.kind, "enter a number")
            hint_fa = {"int": "یک عدد صحیح وارد کنید", "series": "اعداد را با کاما جدا کنید",
                       "brackets": "از قالب از:نرخ استفاده کنید، مثلا 0:10, 50000:20"}.get(f.kind, "یک عدد وارد کنید")
            raise FinanceError(f"{f.en}: {hint_en}", f"{f.fa}: {hint_fa}") from None
    return values


# Formatting ---------------------------------------------------------------------------------

def money(x: float) -> str:
    return f"{x:,.2f}"


def num(x: float) -> str:
    return f"{x:,.2f}"


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:,.2f}%"


def years_text(x: float | None) -> str:
    return "Not reached" if x is None else f"{x:.2f}"


def tone(x: float) -> str:
    return "good" if x > 0 else "bad" if x < 0 else ""


def _flows_rows(flows: list[float], rate: float) -> list[list[str]]:
    return [[str(t), money(cf), f"{1 / (1 + rate) ** t:.4f}", money(cf / (1 + rate) ** t)]
            for t, cf in enumerate(flows)]


# Compute functions --------------------------------------------------------------------------

def _revenue(v: dict) -> Result:
    rows = fin.revenue_schedule(v["units"], v["price"], v["volume_growth"], v["price_growth"],
                                v["other"], v["years"])
    total = sum(r[4] for r in rows)
    return Result(
        metrics=[Metric("Total revenue", "کل درآمد", money(total)),
                 Metric("Average per year", "میانگین سالانه", money(total / len(rows))),
                 Metric(f"Year {len(rows)} revenue", f"درآمد سال {len(rows)}", money(rows[-1][4]))],
        headers=[("Year", "سال"), ("Units", "تعداد"), ("Unit price", "قیمت واحد"), ("Sales", "فروش"),
                 ("Total revenue", "کل درآمد")],
        rows=[[str(r[0]), num(r[1]), money(r[2]), money(r[3]), money(r[4])] for r in rows])


def _costs(v: dict) -> Result:
    rows = fin.cost_schedule(v["units"], v["variable_cost"], v["fixed_costs"], v["volume_growth"],
                             v["inflation"], v["years"])
    total = sum(r[4] for r in rows)
    variable = sum(r[2] for r in rows)
    return Result(
        metrics=[Metric("Total costs", "کل هزینه‌ها", money(total)),
                 Metric("Average per year", "میانگین سالانه", money(total / len(rows))),
                 Metric("Variable costs", "هزینه‌های متغیر", money(variable)),
                 Metric("Fixed costs", "هزینه‌های ثابت", money(total - variable))],
        headers=[("Year", "سال"), ("Units", "تعداد"), ("Variable", "متغیر"), ("Fixed", "ثابت"),
                 ("Total", "جمع")],
        rows=[[str(r[0]), num(r[1]), money(r[2]), money(r[3]), money(r[4])] for r in rows])


def _profit_loss(v: dict) -> Result:
    r = fin.profit_loss(v["revenue"], v["cogs"], v["opex"], v["depreciation"], v["interest"], v["tax_rate"])
    rev = v["revenue"]

    def line(en: str, fa: str, amount: float) -> list[str]:
        share = f"{amount / rev * 100:,.2f}%" if rev else "n/a"
        return [f"{en} · {fa}", money(amount), share]

    rows = [line("Revenue", "درآمد", rev), line("Cost of goods sold", "بهای تمام‌شده", -v["cogs"]),
            line("Gross profit", "سود ناخالص", r["gross_profit"]),
            line("Operating expenses", "هزینه‌های عملیاتی", -v["opex"]),
            line("EBITDA", "سود قبل از بهره، مالیات و استهلاک", r["ebitda"]),
            line("Depreciation", "استهلاک", -v["depreciation"]),
            line("EBIT", "سود عملیاتی", r["ebit"]),
            line("Interest", "بهره", -v["interest"]),
            line("Profit before tax", "سود قبل از مالیات", r["ebt"]),
            line("Tax", "مالیات", -r["tax"]),
            line("Net profit (loss)", "سود (زیان) خالص", r["net"])]
    return Result(
        metrics=[Metric("Net profit (loss)", "سود (زیان) خالص", money(r["net"]), tone(r["net"])),
                 Metric("Gross profit", "سود ناخالص", money(r["gross_profit"]), tone(r["gross_profit"])),
                 Metric("EBIT", "سود عملیاتی", money(r["ebit"]), tone(r["ebit"])),
                 Metric("Net margin", "حاشیه سود خالص", pct(r["net_margin"]), tone(r["net"]))],
        headers=[("Item", "شرح"), ("Amount", "مبلغ"), ("% of revenue", "درصد از درآمد")],
        rows=rows,
        note=("Tax is zero when profit before tax is not positive.",
              "اگر سود قبل از مالیات مثبت نباشد، مالیات صفر در نظر گرفته می‌شود."))


def _investment(v: dict) -> Result:
    r = fin.total_investment(v["land"], v["equipment"], v["other_fixed"], v["pre_operating"],
                             v["working_capital"], v["contingency"])
    total = r["total"]

    def share(x: float) -> str:
        return f"{x / total * 100:,.2f}%" if total else "n/a"

    parts = [("Land and buildings", "زمین و ساختمان", v["land"]),
             ("Machinery and equipment", "ماشین‌آلات و تجهیزات", v["equipment"]),
             ("Other fixed assets", "سایر دارایی‌های ثابت", v["other_fixed"]),
             ("Pre-operating costs", "هزینه‌های قبل از بهره‌برداری", r["pre_operating"]),
             ("Contingency", "ذخیره پیش‌بینی‌نشده", r["contingency"]),
             ("Working capital", "سرمایه در گردش", r["working_capital"])]
    return Result(
        metrics=[Metric("Total investment", "کل سرمایه‌گذاری", money(total)),
                 Metric("Fixed capital", "سرمایه ثابت", money(r["fixed_capital"])),
                 Metric("Working capital", "سرمایه در گردش", money(r["working_capital"])),
                 Metric("Contingency", "ذخیره پیش‌بینی‌نشده", money(r["contingency"]))],
        headers=[("Component", "جزء"), ("Amount", "مبلغ"), ("Share", "سهم")],
        rows=[[f"{en} · {fa}", money(a), share(a)] for en, fa, a in parts])


def _depreciation(v: dict) -> Result:
    rows = fin.depreciation_schedule(v["cost"], v["salvage"], v["life"], v["method"])
    return Result(
        metrics=[Metric("Depreciable base", "مبلغ قابل استهلاک", money(v["cost"] - v["salvage"])),
                 Metric("First-year depreciation", "استهلاک سال اول", money(rows[0][1])),
                 Metric("Final book value", "ارزش دفتری پایان دوره", money(rows[-1][3]))],
        headers=[("Year", "سال"), ("Depreciation", "استهلاک"), ("Accumulated", "استهلاک انباشته"),
                 ("Book value", "ارزش دفتری")],
        rows=[[str(r[0]), money(r[1]), money(r[2]), money(r[3])] for r in rows])


def _cash_flow(v: dict) -> Result:
    rows = fin.cash_flow_schedule(v["initial"], v["revenue"], v["costs"], v["depreciation"], v["tax_rate"],
                                  v["years"], v["revenue_growth"], v["cost_growth"], v["salvage"])
    operating = [r[5] for r in rows[1:]]
    final = rows[-1][6]
    return Result(
        metrics=[Metric("Net cash after outlay", "خالص نقدی پس از سرمایه", money(final),
                        tone(final)),
                 Metric("Average cash flow / year", "میانگین جریان نقدی سالانه", money(sum(operating) / len(operating))),
                 Metric("Year 1 cash flow", "جریان نقدی سال اول", money(operating[0]), tone(operating[0]))],
        headers=[("Year", "سال"), ("Revenue", "درآمد"), ("Cash costs", "هزینه نقدی"),
                 ("Depreciation", "استهلاک"), ("Tax", "مالیات"), ("Net cash flow", "جریان نقدی خالص"),
                 ("Cumulative", "انباشته")],
        rows=[[str(r[0])] + [money(x) for x in r[1:]] for r in rows],
        note=("Net cash flow = EBIT - tax + depreciation (+ salvage in the last year).",
              "جریان نقدی خالص = سود عملیاتی - مالیات + استهلاک (به‌علاوه ارزش اسقاط در سال آخر)."))


def _npv(v: dict) -> Result:
    value = fin.npv(v["rate"], v["flows"])
    verdict = (("NPV is positive: the project adds value.", "ارزش فعلی خالص مثبت است: طرح ارزش‌آفرین است.")
               if value > 0 else
               ("NPV is not positive: the project does not earn the required return.",
                "ارزش فعلی خالص مثبت نیست: طرح به بازده مورد انتظار نمی‌رسد."))
    return Result(
        metrics=[Metric("NPV", "ارزش فعلی خالص", money(value), tone(value)),
                 Metric("Sum of cash flows", "مجموع جریان‌های نقدی", money(sum(v["flows"])), tone(sum(v["flows"])))],
        headers=[("Year", "سال"), ("Cash flow", "جریان نقدی"), ("Discount factor", "ضریب تنزیل"),
                 ("Present value", "ارزش فعلی")],
        rows=_flows_rows(v["flows"], v["rate"]), note=verdict)


def _irr(v: dict) -> Result:
    flows = v["flows"]
    r = fin.irr(flows)
    if r is None:
        raise FinanceError("IRR not found: cash flows need a negative and a positive value with a root above -90%",
                           "نرخ بازده داخلی یافت نشد: جریان‌ها باید هم منفی و هم مثبت باشند")
    hurdle = v["hurdle"]
    verdict = (("IRR is above the required return: acceptable.", "نرخ بازده داخلی از بازده مورد انتظار بیشتر است: قابل قبول.")
               if r > hurdle else
               ("IRR is below the required return: not acceptable.", "نرخ بازده داخلی از بازده مورد انتظار کمتر است: قابل قبول نیست."))
    rates = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30]
    return Result(
        metrics=[Metric("IRR", "نرخ بازده داخلی", pct(r), tone(r - hurdle)),
                 Metric("Required return", "بازده مورد انتظار", pct(hurdle)),
                 Metric("Periods", "تعداد دوره‌ها", str(len(flows) - 1))],
        headers=[("Discount rate", "نرخ تنزیل"), ("NPV", "ارزش فعلی خالص")],
        rows=[[pct(x), money(fin.npv(x, flows))] for x in rates], note=verdict)


def _payback(v: dict) -> Result:
    flows, rate = v["flows"], v["rate"]
    simple = fin.payback_period(flows)
    discounted = fin.payback_period(flows, rate)
    rows, cum, cum_d = [], 0.0, 0.0
    for t, cf in enumerate(flows):
        d = cf / (1 + rate) ** t
        cum += cf
        cum_d += d
        rows.append([str(t), money(cf), money(cum), money(d), money(cum_d)])
    return Result(
        metrics=[Metric("Simple payback (yrs)", "بازگشت ساده (سال)", years_text(simple),
                        "" if simple is None else "good"),
                 Metric("Discounted payback (yrs)", "بازگشت تنزیل‌شده (سال)", years_text(discounted),
                        "" if discounted is None else "good")],
        headers=[("Year", "سال"), ("Cash flow", "جریان نقدی"), ("Cumulative", "انباشته"),
                 ("Discounted", "تنزیل‌شده"), ("Cum. discounted", "انباشته تنزیل‌شده")],
        rows=rows)


def _break_even(v: dict) -> Result:
    r = fin.break_even(v["fixed_costs"], v["price"], v["variable_cost"], v["target_profit"], v["expected_units"])
    metrics = [Metric("Break-even units", "تعداد سربه‌سر", num(r["units"])),
               Metric("Break-even revenue", "درآمد سربه‌سر", money(r["revenue"])),
               Metric("Contribution per unit", "حاشیه مشارکت هر واحد", money(r["contribution"])),
               Metric("Contribution ratio", "نسبت حاشیه مشارکت", pct(r["contribution_ratio"]))]
    if r["margin_of_safety"] is not None:
        metrics.append(Metric("Margin of safety", "حاشیه ایمنی", pct(r["margin_of_safety_ratio"]),
                              tone(r["margin_of_safety"])))
    rows = []
    for k in (0.0, 0.5, 1.0, 1.5, 2.0):
        u = r["units"] * k
        revenue = u * v["price"]
        total_cost = v["fixed_costs"] + u * v["variable_cost"]
        rows.append([f"{k * 100:.0f}%", num(u), money(revenue), money(total_cost), money(revenue - total_cost)])
    return Result(
        metrics=metrics,
        headers=[("Of break-even", "از سربه‌سر"), ("Units", "تعداد"), ("Revenue", "درآمد"),
                 ("Total cost", "هزینه کل"), ("Profit", "سود")],
        rows=rows,
        note=("Break-even units = (fixed costs + target profit) / contribution per unit.",
              "تعداد سربه‌سر = (هزینه ثابت + سود هدف) / حاشیه مشارکت هر واحد."))


def _loan(v: dict) -> Result:
    rows, s = fin.loan_schedule(v["principal"], v["rate"], v["years"], v["per_year"], v["method"])
    first = Metric("Payment (first period)", "قسط (دوره اول)", money(s["first_payment"]))
    metrics = [first, Metric("Total interest", "کل بهره", money(s["total_interest"])),
               Metric("Total paid", "کل پرداختی", money(s["total_paid"])),
               Metric("Number of payments", "تعداد اقساط", str(int(s["periods"])))]
    return Result(
        metrics=metrics,
        headers=[("No.", "ردیف"), ("Payment", "قسط"), ("Interest", "بهره"), ("Principal", "اصل"),
                 ("Balance", "مانده")],
        rows=[[str(r[0])] + [money(x) for x in r[1:]] for r in rows])


def _tax(v: dict) -> Result:
    r = fin.tax_summary(v["income"], v["deductions"], v["allowance"], v["rate"], v["brackets"], v["credits"])
    rows = [[f"{low:,.0f} - {'above' if high is None else format(high, ',.0f')}", pct(rate), money(amount), money(t)]
            for low, high, rate, amount, t in r["rows"]]
    return Result(
        metrics=[Metric("Taxable income", "درآمد مشمول مالیات", money(r["taxable"])),
                 Metric("Tax payable", "مالیات قابل پرداخت", money(r["payable"])),
                 Metric("Effective rate", "نرخ مؤثر", pct(r["effective_rate"])),
                 Metric("After-tax income", "درآمد پس از مالیات", money(r["after_tax"]))],
        headers=[("Bracket", "پله"), ("Rate", "نرخ"), ("Amount taxed", "مبلغ مشمول"), ("Tax", "مالیات")]
        if rows else [],
        rows=rows,
        note=("Progressive brackets are used when filled in; otherwise the flat rate applies.",
              "اگر پله‌ها وارد شوند مالیات تصاعدی محاسبه می‌شود، در غیر این صورت نرخ ثابت اعمال می‌شود."))


def _roi(v: dict) -> Result:
    r = fin.roi(v["cost"], v["extra"], v["final_value"], v["years"])
    return Result(
        metrics=[Metric("ROI", "بازده سرمایه‌گذاری", pct(r["roi"]), tone(r["gain"])),
                 Metric("Net gain", "سود خالص", money(r["gain"]), tone(r["gain"])),
                 Metric("Annualized ROI", "بازده سالانه", pct(r["annualized"]), tone(r["annualized"] or 0)),
                 Metric("Total invested", "کل سرمایه به‌کاررفته", money(r["invested"]))],
        note=("ROI = (final value - total invested) / total invested. Annualized needs years above zero.",
              "بازده = (ارزش نهایی - کل سرمایه) / کل سرمایه. بازده سالانه به تعداد سال بیشتر از صفر نیاز دارد."))


_SENS_LABELS = {"revenue": ("Revenue", "درآمد"), "costs": ("Costs", "هزینه‌ها"),
                "investment": ("Investment", "سرمایه‌گذاری"), "rate": ("Discount rate", "نرخ تنزیل")}


def _sensitivity(v: dict) -> Result:
    deltas, table = fin.sensitivity(v["investment"], v["revenue"], v["costs"], v["tax_rate"], v["years"],
                                    v["rate"], v["step"])
    base = table["revenue"][2]
    swings = {k: max(vals) - min(vals) for k, vals in table.items()}
    top = max(swings, key=swings.get)
    en, fa = _SENS_LABELS[top]
    headers = [("Variable", "متغیر")] + [(f"{d * 100:+.0f}%", "") if d else ("Base", "پایه") for d in deltas]
    rows = [[f"{_SENS_LABELS[k][0]} · {_SENS_LABELS[k][1]}"] + [money(x) for x in vals] for k, vals in table.items()]
    return Result(
        metrics=[Metric("Base NPV", "ارزش فعلی خالص پایه", money(base), tone(base)),
                 Metric("Most sensitive", "حساس‌ترین متغیر", en),
                 Metric("Its NPV swing", "دامنه تغییر آن", money(swings[top]))],
        headers=headers, rows=rows,
        note=(f"NPV after changing one variable at a time, relative to its base value. Most sensitive: {en}.",
              f"ارزش فعلی خالص پس از تغییر نسبی هر متغیر به‌تنهایی. حساس‌ترین متغیر: {fa}."))


# Registry -----------------------------------------------------------------------------------

def _F(key, en, fa, default="", kind="number", optional=False, choices=()):
    return Field(key, en, fa, default, kind, tuple(choices), optional)


_FLOWS = "-1000, 300, 400, 500, 600"

CALCULATORS: tuple[Calculator, ...] = (
    Calculator("revenue", "Revenue", "درآمد", (
        _F("units", "Units sold per year", "تعداد فروش در سال", "1000"),
        _F("price", "Unit price", "قیمت هر واحد", "50"),
        _F("volume_growth", "Volume growth per year (%)", "رشد سالانه فروش (درصد)", "5", "percent"),
        _F("price_growth", "Price growth per year (%)", "رشد سالانه قیمت (درصد)", "3", "percent"),
        _F("other", "Other income per year", "سایر درآمدها در سال", "0", optional=True),
        _F("years", "Years", "تعداد سال", "5", "int")), _revenue),
    Calculator("costs", "Costs", "هزینه‌ها", (
        _F("units", "Units produced per year", "تعداد تولید در سال", "1000"),
        _F("variable_cost", "Variable cost per unit", "هزینه متغیر هر واحد", "30"),
        _F("fixed_costs", "Fixed costs per year", "هزینه ثابت در سال", "10000"),
        _F("volume_growth", "Volume growth per year (%)", "رشد سالانه تولید (درصد)", "5", "percent"),
        _F("inflation", "Cost inflation per year (%)", "تورم سالانه هزینه‌ها (درصد)", "4", "percent"),
        _F("years", "Years", "تعداد سال", "5", "int")), _costs),
    Calculator("pnl", "Profit & Loss", "سود و زیان", (
        _F("revenue", "Revenue", "درآمد", "100000"),
        _F("cogs", "Cost of goods sold", "بهای تمام‌شده کالای فروش‌رفته", "55000"),
        _F("opex", "Operating expenses", "هزینه‌های عملیاتی", "20000"),
        _F("depreciation", "Depreciation", "استهلاک", "5000", optional=True),
        _F("interest", "Interest expense", "هزینه بهره", "2000", optional=True),
        _F("tax_rate", "Tax rate (%)", "نرخ مالیات (درصد)", "20", "percent")), _profit_loss),
    Calculator("investment", "Total Investment", "کل سرمایه‌گذاری", (
        _F("land", "Land and buildings", "زمین و ساختمان", "200000", optional=True),
        _F("equipment", "Machinery and equipment", "ماشین‌آلات و تجهیزات", "150000", optional=True),
        _F("other_fixed", "Other fixed assets", "سایر دارایی‌های ثابت", "20000", optional=True),
        _F("pre_operating", "Pre-operating costs", "هزینه‌های قبل از بهره‌برداری", "15000", optional=True),
        _F("working_capital", "Working capital", "سرمایه در گردش", "50000", optional=True),
        _F("contingency", "Contingency (%)", "ذخیره پیش‌بینی‌نشده (درصد)", "5", "percent")), _investment),
    Calculator("depreciation", "Depreciation", "استهلاک", (
        _F("cost", "Asset cost", "بهای دارایی", "100000"),
        _F("salvage", "Salvage value", "ارزش اسقاط", "10000", optional=True),
        _F("life", "Useful life (years)", "عمر مفید (سال)", "5", "int"),
        _F("method", "Method", "روش", kind="choice", choices=(
            ("straight_line", "Straight-line", "خط مستقیم"),
            ("double_declining", "Double-declining balance", "نزولی مضاعف"),
            ("sum_of_years", "Sum-of-years-digits", "مجموع سنوات")))), _depreciation),
    Calculator("cashflow", "Cash Flow", "جریان نقدی", (
        _F("initial", "Initial investment", "سرمایه‌گذاری اولیه", "100000"),
        _F("revenue", "Revenue in year 1", "درآمد سال اول", "60000"),
        _F("costs", "Cash costs in year 1", "هزینه نقدی سال اول", "25000"),
        _F("depreciation", "Depreciation per year", "استهلاک سالانه", "18000", optional=True),
        _F("tax_rate", "Tax rate (%)", "نرخ مالیات (درصد)", "20", "percent"),
        _F("years", "Years", "تعداد سال", "5", "int"),
        _F("revenue_growth", "Revenue growth (%)", "رشد درآمد (درصد)", "5", "percent"),
        _F("cost_growth", "Cost growth (%)", "رشد هزینه (درصد)", "3", "percent"),
        _F("salvage", "Salvage value at the end", "ارزش اسقاط در پایان", "10000", optional=True)), _cash_flow),
    Calculator("npv", "NPV", "ارزش فعلی خالص", (
        _F("rate", "Discount rate (%)", "نرخ تنزیل (درصد)", "10", "percent"),
        _F("flows", "Cash flows, year 0 first", "جریان‌های نقدی، از سال صفر", _FLOWS, "series")), _npv),
    Calculator("irr", "IRR", "نرخ بازده داخلی", (
        _F("flows", "Cash flows, year 0 first", "جریان‌های نقدی، از سال صفر", _FLOWS, "series"),
        _F("hurdle", "Required return (%)", "بازده مورد انتظار (درصد)", "10", "percent")), _irr),
    Calculator("payback", "Payback Period", "دوره بازگشت سرمایه", (
        _F("flows", "Cash flows, year 0 first", "جریان‌های نقدی، از سال صفر", _FLOWS, "series"),
        _F("rate", "Discount rate (%)", "نرخ تنزیل (درصد)", "10", "percent")), _payback),
    Calculator("breakeven", "Break-Even Point", "نقطه سربه‌سر", (
        _F("fixed_costs", "Fixed costs", "هزینه‌های ثابت", "20000"),
        _F("price", "Price per unit", "قیمت هر واحد", "50"),
        _F("variable_cost", "Variable cost per unit", "هزینه متغیر هر واحد", "30"),
        _F("target_profit", "Target profit (optional)", "سود هدف (اختیاری)", "0", optional=True),
        _F("expected_units", "Expected units (optional)", "فروش مورد انتظار (اختیاری)", "1500", optional=True)),
        _break_even),
    Calculator("loan", "Loan & Interest", "وام و بهره", (
        _F("principal", "Loan amount", "مبلغ وام", "100000"),
        _F("rate", "Annual interest rate (%)", "نرخ بهره سالانه (درصد)", "12", "percent"),
        _F("years", "Term (years)", "مدت (سال)", "5"),
        _F("per_year", "Payments per year", "تعداد اقساط در سال", "12", "int"),
        _F("method", "Repayment", "روش بازپرداخت", kind="choice", choices=(
            ("annuity", "Equal payments", "اقساط مساوی"),
            ("equal_principal", "Equal principal", "اصل مساوی")))), _loan),
    Calculator("tax", "Tax", "مالیات", (
        _F("income", "Income", "درآمد", "120000"),
        _F("deductions", "Deductible expenses", "هزینه‌های قابل قبول", "20000", optional=True),
        _F("allowance", "Exemption / allowance", "معافیت", "0", optional=True),
        _F("rate", "Flat tax rate (%)", "نرخ مالیات ثابت (درصد)", "20", "percent"),
        _F("brackets", "Brackets from:rate (optional)", "پله‌ها از:نرخ (اختیاری)", "", "brackets", optional=True),
        _F("credits", "Tax credits", "اعتبار مالیاتی", "0", optional=True)), _tax),
    Calculator("roi", "ROI", "بازده سرمایه‌گذاری", (
        _F("cost", "Investment cost", "مبلغ سرمایه‌گذاری", "50000"),
        _F("extra", "Additional costs", "هزینه‌های جانبی", "2000", optional=True),
        _F("final_value", "Final value / total return", "ارزش نهایی / کل بازگشت", "70000"),
        _F("years", "Holding period (years, optional)", "مدت نگهداری (سال، اختیاری)", "3", optional=True)), _roi),
    Calculator("sensitivity", "Sensitivity Analysis", "تحلیل حساسیت", (
        _F("investment", "Initial investment", "سرمایه‌گذاری اولیه", "100000"),
        _F("revenue", "Annual revenue", "درآمد سالانه", "60000"),
        _F("costs", "Annual cash costs", "هزینه نقدی سالانه", "25000"),
        _F("tax_rate", "Tax rate (%)", "نرخ مالیات (درصد)", "20", "percent"),
        _F("years", "Years", "تعداد سال", "5", "int"),
        _F("rate", "Discount rate (%)", "نرخ تنزیل (درصد)", "10", "percent"),
        _F("step", "Change step (%)", "گام تغییر (درصد)", "10", "percent")), _sensitivity),
)

BY_KEY = {c.key: c for c in CALCULATORS}


def run(calc: Calculator, raw: dict[str, str]) -> Result:
    """Parse raw field text and compute. Raises FinanceError on bad input."""
    return calc.compute(parse_values(calc.fields, raw))
